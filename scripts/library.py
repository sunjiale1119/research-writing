"""Portable reference library. All imports work offline. Only 'lookup' contacts Crossref."""

from __future__ import annotations
import argparse, collections, datetime, hashlib, json, os, re, shutil, subprocess, sys
from pathlib import Path
from urllib.parse import quote, urlencode
from urllib.request import Request, urlopen
from urllib.error import URLError

KEY = r"[A-Za-z0-9_][A-Za-z0-9_:.+/-]*"


def dump(obj):
    return json.dumps(obj, ensure_ascii=False, indent=2) + "\n"


def read(path):
    return Path(path).read_text(encoding="utf-8-sig")


def unique(pairs):
    d = {}
    for k, v in pairs:
        if k in d:
            raise ValueError(f"重复 JSON 字段 {k}")
        d[k] = v
    return d


def load(path):
    return json.loads(read(path), object_pairs_hook=unique)


def write(directory, files):
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=False)
    for name, data in files.items():
        if isinstance(data, bytes):
            (directory / name).write_bytes(data)
        else:
            (directory / name).write_text(data, encoding="utf-8")


def hashid(data):
    return hashlib.sha256(data.encode("utf-8")).hexdigest()[:16]


def norm(s):
    return re.sub(r"[\W_]+", "", str(s).casefold())


def plain(s):
    return re.sub(r"\s+", " ", s.replace("{", "").replace("}", "").replace(r"\&", "&")).strip()


def doi(s):
    return re.sub(
        r"^(?:https?://(?:dx\.)?doi\.org/|doi\s*:\s*)", "", str(s or "").strip(), flags=re.I
    ).lower()


def names(authors):
    out = []
    for a in authors:
        if not a.strip():
            continue
        if a.startswith("{") and a.endswith("}"):
            out.append({"literal": plain(a)})
            continue
        a = plain(a)
        if "," in a:
            f, g = a.split(",", 1)
        elif " " in a:
            g, f = a.rsplit(" ", 1)
        else:
            f, g = a, ""
        out.append({"family": f.strip(), "given": g.strip()})
    return out


def year(item):
    issued = item.get("issued") or {}
    parts = issued.get("date-parts") or [[]]
    return str(parts[0][0]) if parts and parts[0] else str(issued.get("literal", ""))


def first(item):
    au = (item.get("author") or [{}])[0]
    return au.get("family") or au.get("literal") or ""


def pandoc(args, content):
    exe = os.getenv("PANDOC") or shutil.which("pandoc")
    if not exe:
        try:
            import pypandoc

            exe = pypandoc.get_pandoc_path()
        except (ImportError, OSError) as exc:
            raise ValueError("此操作需要可用的 Pandoc，或设置 PANDOC 指向其程序。") from exc
    run = subprocess.run(
        [exe, *args], input=content.encode("utf-8"), capture_output=True, timeout=60
    )
    if run.returncode:
        raise ValueError(run.stderr.decode("utf-8", "replace")[:600])
    if run.stderr:
        print(run.stderr.decode("utf-8", "replace"), file=sys.stderr)
    return run.stdout.decode("utf-8").replace("\r\n", "\n")


def record(kind, key, fields):
    def val(*keys):
        return next((plain(fields[k]) for k in keys if fields.get(k)), "")

    fmt = {
        "article": "article-journal",
        "inproceedings": "paper-conference",
        "book": "book",
        "incollection": "chapter",
        "techreport": "report",
        "phdthesis": "thesis",
        "mastersthesis": "thesis",
        "online": "webpage",
    }
    r = {
        "id": key,
        "type": fmt.get(kind, "article"),
        "title": val("title"),
        "author": names(re.split(r"\s+and\s+", fields.get("author", ""), flags=re.I)),
        "container-title": val("journal", "journaltitle", "booktitle"),
        "publisher": val("publisher", "institution", "school"),
        "page": val("pages").replace("--", "-"),
        "volume": val("volume"),
        "issue": val("number", "issue"),
        "URL": val("url"),
        "DOI": doi(val("doi")),
    }
    y = re.search(r"\d{4}", val("year", "date"))
    if y:
        r["issued"] = {"date-parts": [[int(y[0])]]}
    if val("eprint") and val("archiveprefix", "eprinttype").lower() == "arxiv":
        r.update({"archive": "arXiv", "archive_location": val("eprint")})
        if not r["URL"]:
            r["URL"] = "https://arxiv.org/abs/" + val("eprint")
    return {k: v for k, v in r.items() if v}


def bib_records(s):
    """Ordinary braced or quoted BibTeX. Preserve original source (including fields not in CSL)."""
    p = 0
    start = re.compile(r"(?im)^[ \t]*@(\w+)\s*([\{\(])")

    def whitespace(pos):
        return re.compile(r"(?:\s|%[^\n]*)*").match(s, pos).end()

    def block(pos):
        quoted = s[pos] == '"'
        level = 0
        j = pos + 1
        while j < len(s):
            ch = s[j]
            if ch == "\\":
                j += 2
                continue
            if not level and ch == ('"' if quoted else "}"):
                return s[pos + 1 : j], j + 1
            if ch == "{":
                level += 1
            elif ch == "}":
                level -= 1
            j += 1
        raise ValueError("BibTeX 字段缺少右括号或引号")

    count = 0
    while m := start.search(s, p):
        kind = m[1].lower()
        if kind in ("comment", "string", "preamble"):
            if kind != "comment":
                raise ValueError("含宏定义的 BibTeX 请先用 Pandoc 转 CSL JSON。")
            if m[2] != "{":
                raise ValueError("复杂注释请先转 CSL JSON。")
            _, p = block(m.end() - 1)
            continue
        finish = "}" if m[2] == "{" else ")"
        p = m.end()
        stop = s.index(",", p)
        key = s[p:stop].strip()
        if not key or re.search(r"[\s{}()]", key):
            raise ValueError("无效 BibTeX 键 " + key)
        p = whitespace(stop + 1)
        fields = {}
        while p < len(s) and s[p] != finish:
            f = re.compile(r"([\w.-]+)\s*=\s*").match(s, p)
            if not f:
                raise ValueError(f"{key} 字段格式复杂，请先用 Pandoc 转 CSL JSON。")
            k = f[1].lower()
            if k in fields:
                raise ValueError(f"{key} 重复字段 {k}")
            p = f.end()
            if p >= len(s):
                raise ValueError(f"{key} 缺少字段值")
            if s[p] in '{"':
                value, p = block(p)
            else:
                v = re.compile(r"[^,}()\s#]+").match(s, p)
                if not v:
                    raise ValueError("缺少字段值 " + key)
                value = v[0]
                p = v.end()
                if not value.isdigit() and k != "month":
                    raise ValueError(f"{key} 中的宏值需先按 BibTeX 解析。")
            fields[k] = value
            p = whitespace(p)
            if s[p : p + 1] == ",":
                p = whitespace(p + 1)
        if p == len(s):
            raise ValueError(f"{key} 未闭合")
        p += 1
        count += 1
        yield record(kind, key, fields), s[m.start() : p].strip()
    if not count:
        raise ValueError("未识别到 BibTeX 条目")


def tagged(s, ris):
    rows = []
    row = collections.defaultdict(list)
    for line in s.splitlines() + [""]:
        m = re.match(r"^([A-Z0-9]{2})  -\s?(.*)$" if ris else r"^%(\S)\s+(.*)$", line)
        if m and m[1] in ("TY", "0") and row:
            rows.append(row)
            row = collections.defaultdict(list)
        if m:
            row[m[1]].append(m[2].strip())
    if row:
        rows.append(row)
    for row in rows:

        def v(*tags):
            return next((row[t][0] for t in tags if row[t]), "")

        kind = {
            "JOUR": "article",
            "JFULL": "article",
            "BOOK": "book",
            "CHAP": "incollection",
            "CONF": "inproceedings",
            "CPAPER": "inproceedings",
            "JOURNAL ARTICLE": "article",
            "CONFERENCE PAPER": "inproceedings",
        }.get(v("TY", "0").upper(), "misc")
        data = {
            "title": v("TI", "T1", "T"),
            "year": v("PY", "Y1", "DA", "D"),
            "journal": v("JF", "JO", "T2", "JA", "J", "B"),
            "doi": v("DO", "R"),
            "url": v("UR", "U"),
            "pages": "-".join(filter(None, [v("SP", "P"), v("EP")])),
            "volume": v("VL", "V"),
            "number": v("IS", "N"),
            "publisher": v("PB", "I"),
        }
        r = record(kind, v("ID", "F"), data)
        r["author"] = names(row["AU"] or row["A1"] or row["A"])
        yield r, None


def read_source(path):
    s = read(path)
    ext = path.suffix.lower()
    if ext in (".bib", ".bibtex"):
        yield from bib_records(s)
        return
    if ext in (".ris", ".enw", ".txt"):
        yield from tagged(s, ext == ".ris")
        return
    if ext == ".xml":
        if re.search(r"<!ENTITY|<!DOCTYPE", s, re.I):
            raise ValueError("不支持 XML 外部实体")
        items = json.loads(pandoc(["-f", "endnotexml", "-t", "csljson"], s))
    elif ext in (".json", ".csljson"):
        items = load(path)
        if isinstance(items, dict):
            items = items.get("items", [items])
    else:
        raise ValueError(f"请先将 {path.name} 整理成 CSL JSON 或 BibTeX。")
    for r in items:
        if not isinstance(r, dict) or "data" in r:
            raise ValueError("需要 CSL JSON。Zotero 请导出 CSL JSON 或 BibTeX。")
        yield r, None


def makebib(r, key):
    tag = {
        "article-journal": "article",
        "paper-conference": "inproceedings",
        "book": "book",
        "chapter": "incollection",
    }.get(r["type"], "misc")
    authors = " and ".join(
        a.get("literal") or ", ".join(filter(None, (a.get("family"), a.get("given"))))
        for a in r.get("author", [])
    )
    pairs = {
        "title": r.get("title"),
        "author": authors,
        "booktitle" if tag in ("inproceedings", "incollection") else "journal": r.get(
            "container-title"
        ),
        "year": year(r),
        "pages": r.get("page"),
        "doi": r.get("DOI"),
        "url": r.get("URL"),
        "volume": r.get("volume"),
        "number": r.get("issue"),
        "publisher": r.get("publisher"),
        "archivePrefix": r.get("archive"),
        "eprint": r.get("archive_location"),
    }

    def clean(v):
        t = re.sub("<[^>]*>", "", str(v)).replace("{", "").replace("}", "")
        return re.sub(r"(?<!\\)([&%#_])", r"\\\1", t)

    lines = [
        k + " = {" + (str(v) if k in ("url", "doi", "eprint") else clean(v)) + "}"
        for k, v in pairs.items()
        if v
    ]
    return "@" + tag + "{" + key + ",\n  " + ",\n  ".join(lines) + "\n}"


def bib(row, key=None):
    key = key or row["key"]
    if row.get("bib"):
        return re.sub(r"^(@\w+\s*[{(]\s*)[^,]+", lambda m: m[1] + key, row["bib"], count=1)
    return makebib(row["item"], key)


def identity(r):
    if r.get("DOI") and re.fullmatch(r"10\.\d{4,9}/\S+", doi(r["DOI"])):
        return "doi:" + doi(r["DOI"])
    arx = re.search(r"arxiv\.org/(?:abs|pdf)/([^?#\s]+)", str(r.get("URL", "")), re.I)
    if arx:
        return "arxiv:" + arx[1].removesuffix(".pdf").lower()
    if str(r.get("archive", "")).lower() == "arxiv" and r.get("archive_location"):
        return "arxiv:" + str(r["archive_location"]).casefold()
    return ""


def aliases(rows):
    d = collections.defaultdict(set)
    for i, row in enumerate(rows):
        for k in row["aliases"] + [row["key"]]:
            d[k].add(i)
    return d


def discrepancies(a, b):
    diffs = []
    for key, x, y in (
        ("题名", a.get("title"), b.get("title")),
        ("年份", year(a), year(b)),
        ("首位作者", first(a), first(b)),
        ("页码", a.get("page"), b.get("page")),
    ):
        if x and y and norm(x) != norm(y):
            diffs.append(key)
    aa, bb = (
        [norm(t.get("family") or t.get("literal")) for t in r.get("author", [])] for r in (a, b)
    )
    if aa and bb and aa != bb:
        diffs.append("作者次序或人数")
    return diffs


def build(paths, out, base=None):
    old = load(base) if base else {}
    rows = old.get("records", [])
    notes = list(old.get("notes", []))
    groups = {r["identity"]: r for r in rows if r["identity"]}
    occupied = {r["key"] for r in rows}
    for path in paths:
        parsed = list(read_source(path))
        if not parsed:
            raise ValueError(path.name + " 没有可读条目")
        for n, (r, raw) in enumerate(parsed, 1):
            if not r.get("title") and not r.get("DOI"):
                raise ValueError(f"{path.name} 第 {n} 项缺少题名和 DOI")
            if r.get("DOI"):
                r["DOI"] = doi(r["DOI"])
                if not re.fullmatch(r"10\.\d{4,9}/\S+", r["DOI"]):
                    r["rw-warning"] = "DOI 格式待核"
            if not r.get("type"):
                r["type"] = "article"
            ident = identity(r)
            key = str(r.get("id") or "r" + hashid(ident or dump(r)))
            src = {"file": path.name, "row": n, "key": key}
            row = groups.get(ident)
            if row:
                if r.get("rw-warning"):
                    row["risks"].append(r["rw-warning"])
                conflict = discrepancies(row["item"], r)
                if conflict:
                    row["risks"].append("同一标识字段冲突，须复核 " + "/".join(conflict))
                    row["variants"].append({"source": src, "item": r, "bib": raw})
                if key not in row["aliases"]:
                    row["aliases"].append(key)
                row["sources"].append(src)
                continue
            cid = (
                key
                if re.fullmatch(KEY, key) and key not in occupied
                else "ref" + hashid(ident or dump(r))
            )
            while cid in occupied:
                cid += "x"
            occupied.add(cid)
            row = {
                "id": ident or "local:" + hashid(dump(r) + str(n) + path.name),
                "identity": ident,
                "key": cid,
                "aliases": [key],
                "sources": [src],
                "item": {**r, "id": cid},
                "bib": raw,
                "risks": [],
                "variants": [],
            }
            if not r.get("title") or not (r.get("author") or r.get("editor")):
                row["risks"].append("题名或作者不完整")
            elif not year(r):
                if r.get("type") in ("webpage","software","dataset") and re.match(r"https?://",r.get("URL","")):
                    row["date_review"]="未注明发行日期，暂用 n.d.。应优先查有发行时间的对应版本，禁止把访问日当出版年。"
                    notes.append(cid+" "+row["date_review"])
                else:
                    row["risks"].append("出版年份不完整")
            if r.get("rw-warning"):
                row["risks"].append(str(r["rw-warning"]))
            rows.append(row)
            if ident:
                groups[ident] = row
    index = aliases(rows)
    for key, ids in index.items():
        if len(ids) > 1:
            notes.append(f"同键异文 {key}，请先明确所指文献。")
    bytitle = collections.defaultdict(list)
    for row in rows:
        title = norm(row["item"].get("title", ""))
        if title:
            bytitle[title].append(row["key"])
    for keys in bytitle.values():
        if len(keys) > 1:
            notes.append("题名相同但标识不同或缺失，保留版本 " + ", ".join(keys))
    notes = list(dict.fromkeys(notes))
    total = sum(len(r["sources"]) for r in rows)
    msg = f"导入 {total} 条，按 DOI 或同版本 arXiv 标识归为 {len(rows)} 条，合并 {total-len(rows)} 条。"
    lines = [
        "# 文献导入记录",
        "",
        msg,
        "",
        "保留原始来源与旧键。导入和去重不证明题录正确或原文支持论断。",
        "",
        "## 别名和待核情况",
        "",
    ]
    for row in rows:
        if len(row["sources"]) > 1 or row["risks"]:
            lines.append(
                "- "
                + row["key"]
                + " ← "
                + "、".join(row["aliases"])
                + "　"
                + row["identity"]
                + "　"
                + "、".join(row["risks"])
            )
    lines.extend("- " + note for note in notes)
    payload = {"version": 1, "count": total, "notes": notes, "records": rows}
    write(
        out,
        {
            "library.json": dump(payload),
            "library.csl.json": dump([r["item"] for r in rows]),
            "library.bib": "\n\n".join(bib(r) for r in rows) + "\n",
            "import.md": "\n".join(lines) + "\n",
        },
    )
    print(msg)


def lookup(query, identifier, limit, out):
    root = "https://api.crossref.org/works"
    url = root + (
        "/" + quote(doi(identifier), safe="/")
        if identifier
        else "?" + urlencode({"query.bibliographic": query, "rows": limit})
    )
    req = Request(
        url,
        headers={
            "User-Agent": "research-writing/0.4 (Crossref metadata lookup)",
            "Accept": "application/json",
        },
    )
    with urlopen(req, timeout=18) as response:
        result = json.load(response)["message"]
    entries = [result] if identifier else result.get("items", [])
    records = []
    for x in entries:
        if identifier and doi(x.get("DOI")) != doi(identifier):
            raise ValueError("返回的 DOI 与请求不符")
        record = {
            k: x[k] for k in ("DOI", "URL", "volume", "page", "issue", "publisher") if x.get(k)
        }
        record.update(
            {
                "id": "cr" + hashid(doi(x["DOI"])),
                "type": {
                    "journal-article": "article-journal",
                    "proceedings-article": "paper-conference",
                    "book": "book",
                    "book-chapter": "chapter",
                }.get(x["type"], "article"),
                "title": (x.get("title") or [""])[0],
                "container-title": (x.get("container-title") or [""])[0],
                "author": [
                    (
                        {k: a[k] for k in ("given", "family") if k in a}
                        if "family" in a
                        else {"literal": a.get("name", "")}
                    )
                    for a in x.get("author", [])
                ],
                "issued": x.get("published") or x.get("issued") or {},
            }
        )
        if (
            x.get("update-to")
            or x.get("updated-by")
            or re.match(r"^(retract|correct|erratum|withdraw)", record["title"], re.I)
        ):
            record["rw-warning"] = "含更正或撤回关系线索，须核查出版者记录。"
        records.append(record)
    write(
        out,
        {
            "candidates.json": dump(records),
            "crossref.json": dump(
                {"requested": url, "checked": datetime.date.today().isoformat(), "items": entries}
            ),
        },
    )
    print(f"Crossref 返回 {len(records)} 项候选，仅核对题录，未判定原文支持或排除撤稿。")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    sp = ap.add_subparsers(dest="action", required=True)
    b = sp.add_parser("build")
    b.add_argument("inputs", type=Path, nargs="+")
    b.add_argument("--base", type=Path)
    b.add_argument("--out", required=True, type=Path)
    q = sp.add_parser("lookup")
    g = q.add_mutually_exclusive_group(required=True)
    g.add_argument("--doi")
    g.add_argument("--query")
    q.add_argument("--limit", type=int, default=5, choices=range(1, 21))
    q.add_argument("--out", required=True, type=Path)
    opt = ap.parse_args()
    try:
        if opt.out.exists():
            raise ValueError("请使用新的输出目录，原文件将保留。")
        if opt.action == "build":
            build(opt.inputs, opt.out, opt.base)
        else:
            lookup(opt.query, opt.doi, opt.limit, opt.out)
    except (
        ValueError,
        KeyError,
        TypeError,
        AttributeError,
        OSError,
        URLError,
        subprocess.SubprocessError,
    ) as e:
        ap.error(str(e))


if __name__ == "__main__":
    main()
