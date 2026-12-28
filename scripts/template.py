"""Inspect a template without running it. Fill single-paragraph plain-text fields on a new copy."""

import argparse
from collections import Counter
import io
import json
from pathlib import Path, PurePosixPath
import posixpath
import re
from xml.dom import minidom
from xml.parsers.expat import ExpatError
from zipfile import BadZipFile, ZipFile

MAX = 64 * 1024 * 1024
NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
KEY = r"[A-Za-z][A-Za-z0-9_]{0,48}"
MARK = re.compile(r"{{rw:(" + KEY + r")}}")
SLOT = re.compile(r"\\slot\{(" + KEY + r")\}\{[^{}\n]*\}|" + MARK.pattern)
MAIN = re.compile(r"\\documentclass\s*(?:\[[^]]*\]\s*)?\{([^}]+)\}")
ESC = {c: "\\" + c for c in "&%$#_{}"}
ESC.update({"\\": r"\textbackslash{}", "~": r"\textasciitilde{}", "^": r"\textasciicircum{}"})


def checked_zip(z):
    files = z.infolist()
    if len(files) > 2048 or sum(f.file_size for f in files) > MAX * 2:
        raise ValueError("Archive too large for the template helper.")
    seen = set()
    for f in files:
        name = f.filename.replace("\\", "/")
        if (
            f.flag_bits & 1
            or name.startswith("/")
            or ":" in name
            or ".." in PurePosixPath(name).parts
            or name.casefold() in seen
            or (f.external_attr >> 16) & 0o170000 == 0o120000
        ):
            raise ValueError("Ambiguous, linked, unsafe or encrypted member in archive.")
        seen.add(name.casefold())


def read_part(z, name, limit=8 * 1024 * 1024):
    if z.getinfo(name).file_size > limit:
        raise ValueError("Oversized template member: " + name)
    return z.read(name)


def xml(data):
    if re.search(rb"<!DOCTYPE|<!ENTITY", data.replace(b"\0", b""), re.I):
        raise ValueError("Custom XML entities are not supported.")
    return minidom.parseString(data)


def elems(node, tag):
    return node.getElementsByTagNameNS(NS, tag)


def attr(node, key):
    return node.getAttributeNS(NS, key)


def first_val(p, tag):
    nodes = elems(p, tag)
    return attr(nodes[0], "val") if nodes else ""


def content(t):
    return "".join(n.data for n in t.childNodes if n.nodeType == n.TEXT_NODE)


def textnode(t, v):
    if len(t.childNodes) != 1 or t.firstChild.nodeType != t.TEXT_NODE:
        raise ValueError("A complex Word run needs a direct edit.")
    lines = v.split("\n")
    t.firstChild.data = lines[0]
    for line in lines[1:]:
        t.parentNode.insertBefore(t.ownerDocument.createElementNS(NS, "w:br"), t.nextSibling)
        nxt = t.cloneNode(True)
        nxt.firstChild.data = line
        t.parentNode.insertBefore(nxt, t.nextSibling.nextSibling)
        t = nxt


def validate_samples(examples, hits):
    bad = [name for name in examples.values() if hits[name] != 1]
    if bad:
        raise ValueError("No unique sample text for: " + ", ".join(bad))


def docx(z, values, examples):
    if "word/document.xml" not in z.namelist() or any(
        n.lower().endswith("vbaproject.bin") for n in z.namelist()
    ):
        raise ValueError("Expected a macro-free Word .docx with a main document.")
    doc = xml(read_part(z, "word/document.xml", 16 * 1024 * 1024))
    style_names = {}
    if "word/styles.xml" in z.namelist():
        styles = xml(read_part(z, "word/styles.xml"))
        style_names = {attr(s, "styleId"): first_val(s, "name") for s in elems(styles, "style")}
    fields, heads, formats = [], [], []
    hits = Counter()
    for pos, p in enumerate(elems(doc, "p"), 1):
        style = first_val(p, "pStyle")
        style = style_names.get(style, style)
        if style and style not in formats:
            formats.append(style)
        texts = elems(p, "t")
        body = "".join(content(t) for t in texts)
        # A mapping is made on the original content, before any author text is inserted.
        for t in texts:
            if content(t) in examples:
                hits[examples[content(t)]] += 1
                textnode(t, "{{rw:" + examples[content(t)] + "}}")
        if body and (
            re.search(r"^heading|^title|^标题|^章标题", style, re.I) or elems(p, "outlineLvl")
        ):
            heads.append({"paragraph": pos, "style": style, "text": body[:160]})
        # The built-in Word templates use one text run within each rw_ bookmark.
        # Only replace a complete bracketed prompt, never a previous author's text.
        nodes = [n for n in p.childNodes if n.nodeType == n.ELEMENT_NODE]
        for a, b, c in zip(nodes, nodes[1:], nodes[2:]):
            if [a.localName, b.localName, c.localName] != ["bookmarkStart", "r", "bookmarkEnd"]:
                continue
            key = attr(a, "name").removeprefix("rw_")
            ts = elems(b, "t")
            if (
                not attr(a, "name").startswith("rw_")
                or attr(a, "id") != attr(c, "id")
                or len(ts) != 1
                or not re.fullmatch(r"\[[^\[\]]+\]", content(ts[0]))
            ):
                continue
            fields.append(key)
            if key in values:
                textnode(ts[0], values[key])
        for t in texts:
            s = content(t)
            fields.extend(MARK.findall(s))
            if values and MARK.search(s):
                textnode(t, MARK.sub(lambda m: values.get(m[1], m[0]), s))
    validate_samples(examples, hits)
    report = {
        "format": "docx",
        "headings": heads,
        "used_styles": formats,
        "fields": fields,
        "section_count": len(elems(doc, "sectPr")),
        "table_count": len(elems(doc, "tbl")),
    }
    if not values:
        return report, None
    buf = io.BytesIO()
    with ZipFile(buf, "w") as out:
        for f in z.infolist():
            part = doc.toxml(encoding="utf-8") if f.filename == "word/document.xml" else z.read(f)
            out.writestr(f, part)
    return report, buf.getvalue()


def tex(data, values, examples=None):
    s = data.decode("utf-8-sig")
    out_encoding = "utf-8-sig" if data.startswith(b"\xef\xbb\xbf") else "utf-8"

    def code(line):
        return re.split(r"(?<!\\)%", line, maxsplit=1)[0]

    if examples:
        hits = Counter()

        def tag(m):
            key = examples.get(m[1])
            if key:
                hits[key] += 1
            return "{{rw:" + key + "}}" if key else m[0]

        lines = []
        for line in s.splitlines(keepends=True):
            front = code(line)
            stripped = front.strip()
            if stripped in examples:
                hits[examples[stripped]] += 1
                marked = front.replace(stripped, "{{rw:" + examples[stripped] + "}}", 1)
            else:
                marked = re.sub(r"(?<=\{)([^{}\r\n]+)(?=\})", tag, front)
            lines.append(marked + line[len(front) :])
        validate_samples(examples, hits)
        s = "".join(lines)
    active = "\n".join(code(line) for line in s.splitlines())
    fields = [m[1] or m[2] for m in SLOT.finditer(active)]
    info = {
        "format": "tex",
        "classes": MAIN.findall(active),
        "headings": re.findall(r"\\(?:sub)*section\*?\s*(?:\[[^\]]+\])?\{([^{}]+)\}", active),
        "includes": re.findall(
            r"\\(?:input|include|bibliography|addbibresource)\s*\{([^}]+)\}", active
        ),
        "fields": fields,
    }
    if not values:
        return info, None

    def replace(m):
        key = m[1] or m[2]
        if key not in values:
            return m[0]

        def escape(line):
            if key != "references":
                return "".join(ESC.get(c, c) for c in line)
            # Allow breaks inside long identifiers without changing visible text or adding dependencies.
            text = []
            for token in re.split(r"(https?://\S+)", line):
                url = token.startswith(("https://", "http://"))
                for n, c in enumerate(token, 1):
                    text.append(ESC.get(c, c))
                    if url and n < len(token) and (c in "./_?=-&" or n % 16 == 0):
                        text.append(r"\allowbreak{}")
            return "".join(text)

        return r"\par ".join(escape(line) for line in values[key].split("\n"))

    result = []
    for line in s.splitlines(keepends=True):
        front = code(line)
        result.append(SLOT.sub(replace, front) + line[len(front) :])
    return info, "".join(result).encode(out_encoding)


def package(z):
    candidates, parts = {}, {}
    resources, unreadable = [], []
    names = set(z.namelist())
    for name in z.namelist():
        suffix = PurePosixPath(name).suffix.lower()
        if suffix == ".tex":
            try:
                details, _ = tex(read_part(z, name), {})
            except UnicodeDecodeError:
                unreadable.append(name)
                continue
            parts[name] = details
            if details["classes"]:
                candidates[name] = details
        if suffix in {".bib", ".cls", ".sty", ".bst", ".bbx", ".cbx", ".bbl", ".csl"}:
            resources.append(name)
    for main, details in candidates.items():
        root = posixpath.dirname(main)
        found, missing = [], []
        for ref in details["includes"]:
            for item in ref.split(","):
                path = posixpath.normpath(posixpath.join(root, item.strip()))
                match = next(
                    (path + ending for ending in ("", ".tex", ".bib") if path + ending in names),
                    None,
                )
                if match:
                    found.append(
                        {"path": match, "headings": parts.get(match, {}).get("headings", [])}
                    )
                else:
                    missing.append(item.strip())
        details["direct_inputs_found"] = found
        details["direct_inputs_to_check"] = missing
    return {
        "format": "latex-zip",
        "entry_candidates": candidates,
        "resources": resources,
        "non_utf8_tex": unreadable,
        "choose_entry": len(candidates) != 1,
    }, None


def run(file, values=None, out=None, samples=None, *, reference_lines=False):
    file = Path(file)
    if file.stat().st_size > MAX:
        raise ValueError("Template exceeds 64 MiB. Review it separately.")
    suffix = file.suffix.lower()
    if values is None:
        values = {}
    if not isinstance(values, dict) or any(
        not isinstance(v, str)
        or not v.strip()
        or re.search(
            r"[\x00-\x1f]", v.replace("\n", "") if reference_lines and k == "references" else v
        )
        or MARK.search(v)
        for k, v in values.items()
    ):
        raise ValueError("Use a JSON object of non-empty, single-line plain-text fields.")
    if bool(out) != bool(values):
        raise ValueError("Provide non-empty fields plus a new output path, or neither.")
    examples = {}
    if samples is not None:
        if not isinstance(samples, dict) or not samples or not samples.keys() <= values.keys():
            raise ValueError("Sample names must belong to the supplied fields.")
        for key, sample in samples.items():
            if (
                not re.fullmatch(KEY, key)
                or not isinstance(sample, str)
                or not sample.strip()
                or sample in examples
                or re.search(r"[\r\n]", sample)
                or (suffix == ".tex" and re.search(r"[\\%{}]", sample))
            ):
                raise ValueError("Use a unique, literal sample for each plain-text field.")
            examples[sample] = key
    if out and (suffix == ".zip" or Path(out).suffix.lower() != suffix):
        raise ValueError("ZIP inspection only. For filling, use a matching .docx or .tex output.")
    if suffix == ".tex":
        report, buf = tex(file.read_bytes(), values, examples)
    elif suffix in {".docx", ".zip"}:
        with ZipFile(file) as z:
            checked_zip(z)
            report, buf = docx(z, values, examples) if suffix == ".docx" else package(z)
    else:
        raise ValueError("Use .docx, UTF-8 .tex or a LaTeX .zip. Read PDF guidelines separately.")
    if values:
        counts = Counter(report["fields"])
        bad = [k for k in values if counts[k] != 1]
        if bad:
            raise ValueError("No unique intact slot for: " + ", ".join(bad))
        report["filled"] = list(values)
        report["remaining"] = [k for k in counts if k not in values]
        with Path(out).open("xb") as f:
            f.write(buf)
    return report


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("file", type=Path)
    ap.add_argument("--fields", type=Path, help="JSON mapping field IDs to one paragraph each")
    ap.add_argument(
        "--samples",
        type=Path,
        help="Optional JSON of exact sample text to replace on unmarked templates.",
    )
    ap.add_argument(
        "--out", type=Path, help="New .docx or .tex path. Existing files are never overwritten."
    )
    opt = ap.parse_args()
    try:
        vals = json.loads(opt.fields.read_text(encoding="utf-8-sig")) if opt.fields else None
        if opt.fields and not vals:
            raise ValueError("Empty field map.")
        samples = json.loads(opt.samples.read_text(encoding="utf-8-sig")) if opt.samples else None
        print(json.dumps(run(opt.file, vals, opt.out, samples), ensure_ascii=False, indent=2))
    except (OSError, ValueError, BadZipFile, KeyError, ExpatError, RuntimeError) as exc:
        ap.error(str(exc))
