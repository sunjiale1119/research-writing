"""Audit literature links at their point of use. Never infer semantic support from a key."""

from __future__ import annotations
import argparse, collections, re, subprocess, tempfile
from pathlib import Path
from zipfile import ZipFile, BadZipFile
import library as db
import template

TAGS = {
    "direct": "直接支持",
    "partial": "部分支持",
    "background": "背景相关",
    "unsupported": "不支持",
    "unverified": "待核",
}
MD = re.compile(r"\[\s*@(" + db.KEY + r"(?:\s*;\s*@" + db.KEY + r")*)\s*\]")
TEX = re.compile(
    r"(\\(?:[cC]ite(?:p|t|alp|alt|author|year|num)?|[aA]utocite|[pP]arencite|[tT]extcite)\*?(?:\[[^\]\n]*\]){0,2}\s*)\{([^{}\n]+)\}"
)


GAP = re.compile(
    r"已有研究|文献表明|有研究|学者发现|首次|普遍认为|previous studies|prior work|et al\.|state.of.the.art"
    r"|(?:评审者|评估者|标注员|受试者|参与者|研究者|调查者|研究人员).{0,32}(?:评估|比较|打分|评分|判断|选出|报告|测量|接受)"
    r"|(?:该研究|该实验|这项研究|研究结果|这项实验|试验).{0,18}(?:发现|表明|显示|报告|纳入|测量)"
    r"|\b(?:evaluators|participants|raters|reviewers)\s+(?:were|judged|rated|compared|assessed)\b",
    re.I,
)


def tabletext(value):
    return str(value).replace("|", r"\|").replace("\n", " ").replace("\r", " ")


def reference_location(x):
    label = x["locator"] or "待定位"
    url = str(x["source"])
    if re.fullmatch(r"https?://[^()\s<>|]+", url, re.I):
        return f"[{label}]({url})"
    return (label + " " + url).strip()


def keylist(m, latex):
    if latex:
        return [s.strip() for s in m[2].split(",")]
    return re.split(r"\s*;\s*@", m[1])


def inside_docx(path, issues):
    with ZipFile(path) as z:
        template.checked_zip(z)
        doc = template.xml(template.read_part(z, "word/document.xml", 16 * 1024 * 1024))
        lines = [
            "".join(template.content(t) for t in template.elems(p, "t"))
            for p in template.elems(doc, "p")
        ]
        fields = template.elems(doc, "instrText")
        if fields or template.elems(doc, "fldSimple"):
            issues.append(
                "Word 含域。这里只查正文显式 [@key]，请在原文档中核对 Zotero、EndNote 及交叉引用域。"
            )
        issues.append("Word 仅读取主文档可见标记，未解析脚注、尾注和静态引文。")
        return lines


def sources(path, issues):
    ext = path.suffix.lower()
    if ext == ".json":
        fields = db.load(path)
        if (
            not isinstance(fields, dict)
            or not fields
            or not all(
                isinstance(v, str) and "\n" not in v and "\r" not in v for v in fields.values()
            )
        ):
            raise ValueError("稿件字段须为单段文字组成的 JSON 对象。")
        if "references" in fields:
            raise ValueError("请把原文末表另存为文献库，字段稿中的 references 由工具生成。")
        return fields
    if ext == ".docx":
        lines = inside_docx(path, issues)
    elif ext in {".md", ".txt", ".tex"}:
        lines = db.read(path).splitlines()
    else:
        raise ValueError("需要 .md、.txt、.tex、.docx 或 .json 字段稿")
    return {str(n): v for n, v in enumerate(lines, 1)}


def report_md(a):
    out = [
        "# 引文核查记录",
        "",
        f"稿件 {a['draft']}　库内 {a['library_size']} 条，引用 {len(a['used'])} 条，定位 {len(a['links'])} 处文献关联。",
        "",
        "核查表按措辞和引用位置匹配已有阅读记录。支持程度来自核对原文的人或助手。脚本不判断原文含义，也不保证普通文字中没有漏引。",
        "",
        "## 需要处理",
        "",
    ]
    todo = a["issues"] + [
        f"{x['at']}　{x['key']}　{TAGS[x['status']]}　{x.get('basis') or '补原文与证据位置'}"
        for x in a["links"]
        if x["status"] != "direct"
    ]
    out.extend(
        "- " + line
        for line in todo or ["已识别的关联均匹配到直接支持记录。仍需复读上下文并检查漏引。"]
    )
    out += [
        "",
        "## 论断与证据",
        "",
        "| 行号或字段 | 论断 | 引用键 | 支持程度 | 原文位置 | 判断依据 |",
        "|---|---|---|---|---|---|",
    ]
    for x in a["links"]:
        out.append(
            "| "
            + " | ".join(
                map(
                    tabletext,
                    [
                        x["at"],
                        x["claim"],
                        x["key"],
                        TAGS[x["status"]],
                        reference_location(x),
                        x["basis"] or "待核",
                    ],
                )
            )
            + " |"
        )
    out += ["", "## 由文献反查正文", ""]
    for key, r in a["used"].items():
        out.extend([f"- {key}　{r['title']}　{r['id']}　出现于 " + "、".join(r["positions"])])
    out += [
        "",
        "## 尚未引用的库内文献",
        "",
        "、".join(a["unused"]) or "无",
        "",
        "未引用条目留在文献库，不写入本次文末表。",
    ]
    if a["possible_gaps"]:
        out.extend(["", "## 可能缺少引文的句子", "", "以下是关键词提示，需要结合上下文判断。"])
        out.extend("- " + x["at"] + "　" + x["text"] for x in a["possible_gaps"])
    if a["orphan_evidence"]:
        out += ["", "## 原句、出处或位置已变化的旧记录", ""] + [
            "- "
            + x.get("key", "")
            + "　"
            + x.get("claim", "")
            + "　旧记录依据为"
            + str(x.get("basis") or "待核")
            for x in a["orphan_evidence"]
        ]
    return "\n".join(out) + "\n"


def check(lib, path, evidence=None, order=None):
    rows = db.load(lib)["records"]
    index = db.aliases(rows)
    issues = []
    possible_gaps = []
    orig = sources(path, issues)
    if order:
        if set(orig) - set(order):
            raise ValueError("模板未识别字段 " + ",".join(sorted(set(orig) - set(order))))
        orig = {k: orig[k] for k in order if k in orig}
    latex = path.suffix.lower() == ".tex"
    pat = TEX if latex else MD
    tagged = db.load(evidence) if evidence else []
    if not isinstance(tagged, list):
        raise ValueError("证据文件应为 JSON 数组")
    for t in tagged:
        if (
            not isinstance(t, dict)
            or not all(isinstance(t.get(k), str) and t[k].strip() for k in ["claim", "key"])
            or t.get("status", "unverified") not in TAGS
        ):
            raise ValueError("检查证据的 claim、key、status")
    seen = set()
    used = {}
    links = []
    normalized = {}
    stack = False
    for at, line in orig.items():
        body = line
        if latex:
            body = re.split(r"(?<!\\)%", line, 1)[0]
            if re.search(r"\\(?:input|include)\b", body):
                issues.append(f"{at}　另有输入文件，请一并核对。")
        elif path.suffix.lower() == ".md":
            if re.match(r"^\s*(?:~~~|\x60{3})", line):
                stack = not stack
                normalized[at] = line
                continue
            if stack:
                normalized[at] = line
                continue
        prev = 0
        chunks = []
        mask = body
        if not latex and path.suffix.lower() in (".txt", ".md"):
            mask = re.sub(r"\x60[^\x60]*\x60", lambda m: " " * len(m[0]), mask)
        # A marked sentence does not establish evidence for its neighbours.
        for sentence in re.split(r"(?<=[。！？!?])|(?<!et al\.)(?<=\.)\s+(?=[A-Z])", mask):
            if not pat.search(sentence) and GAP.search(sentence):
                possible_gaps.append({"at": at, "text": sentence.strip()[:160]})
        for m in pat.finditer(mask):
            part = body[prev : m.start()]
            claim = part.strip()
            chunks.append(part)
            target = []
            for name in keylist(m, latex):
                ids = index.get(name, set())
                if len(ids) != 1:
                    issues.append(
                        f"{at}　{name}　" + ("同键异文" if ids else "正文引用在库中不存在")
                    )
                    target.append(name)
                    continue
                i = next(iter(ids))
                row = rows[i]
                item = row["item"]
                k = row["key"]
                if len(index[k]) != 1:
                    issues.append(f"{at}　主键 {k} 不唯一，先消除冲突")
                if k in target:
                    continue
                target.append(k)
                if k not in used:
                    for issue in row["risks"]:
                        issues.append(f"{at}　{k}　{issue}")
                used.setdefault(
                    k, {"id": row["id"], "title": item.get("title", ""), "positions": []}
                )["positions"].append(at)
                matches = [
                    (j, t)
                    for j, t in enumerate(tagged)
                    if t["claim"] == claim
                    and index.get(t["key"]) == {i}
                    and str(t.get("at", "")) == at
                    and t.get("id") == row["id"]
                ]
                state = "unverified"
                locator = basis = access = source = ""
                if len(matches) == 1:
                    j, t = matches[0]
                    seen.add(j)
                    locator = str(t.get("locator") or "").strip()
                    basis = str(t.get("basis") or "").strip()
                    access = t.get("access", "")
                    source = t.get("source", "")
                    state = t.get("status", "unverified")
                    if access != "full" or not locator or not basis or not claim:
                        if state != "unverified":
                            issues.append(f"{at}　{k}　缺全文、位置、判断依据或原句，已降为待核。")
                        state = "unverified"
                elif len(matches) > 1:
                    issues.append(f"{at}　{k}　存在多份证据判断，需合并复核。")
                links.append(
                    {
                        "at": at,
                        "claim": claim,
                        "key": k,
                        "id": row["id"],
                        "status": state,
                        "access": access,
                        "source": source or item.get("URL", ""),
                        "locator": locator,
                        "basis": basis,
                    }
                )
            chunks.append(
                m[1] + "{" + ",".join(target) + "}" if latex else "[@" + "; @".join(target) + "]"
            )
            prev = m.end()
        chunks.append(line[prev:])
        normalized[at] = "".join(chunks)
        remaining = pat.sub("", mask)
        if (
            not latex
            and re.search(r"\[[^\]\n]*@|\[[0-9][0-9, \-–]*\]|(?<![\w.])@[A-Za-z0-9_]", remaining)
        ) or (latex and re.search(r"\\\w*cite\w*", remaining, re.I)):
            issues.append(f"{at}　有未解析的引文形式，请单独核对。")
    if not links:
        issues.append("没有解析到可关联的正文引文。")
    orphan = [t for j, t in enumerate(tagged) if j not in seen]
    if orphan:
        issues.append(f"有 {len(orphan)} 条旧证据记录未匹配，检查改稿、删除或版本变化。")
    for x in links:
        if not x["claim"]:
            issues.append(x["at"] + "　缺少引文前的明确论断。")
    audit = {
        "draft": path.name,
        "library_size": len(rows),
        "links": links,
        "used": used,
        "issues": list(dict.fromkeys(issues)),
        "possible_gaps": possible_gaps,
        "orphan_evidence": orphan,
        "unused": [r["key"] for r in rows if r["key"] not in used],
    }
    selected = [rows[next(iter(index[k]))] for k in used if len(index[k]) == 1]
    return audit, normalized, selected


def label(item):
    a = item.get("author") or []
    first = db.first(item) or item.get("title", "")[:24]
    if len(a) == 2:
        first += " & " + (a[1].get("family") or a[1].get("literal", ""))
    if len(a) > 2:
        first += " et al."
    return first + " " + (db.year(item) or "n.d.")


def source_line(item, year_suffix=""):
    parts = []
    for a in item.get("author", []):
        parts.append(a.get("literal") or ", ".join(filter(None, [a.get("family"), a.get("given")])))
    link = "https://doi.org/" + item["DOI"] if item.get("DOI") else item.get("URL")
    s = [
        "; ".join(parts),
        (db.year(item) or "n.d.") + year_suffix,
        item.get("title"),
        ("Version "+str(item["version"])) if item.get("version") and str(item["version"]) not in item.get("title","") else None,
        item.get("container-title") or item.get("publisher"),
        ", ".join(str(v) for v in [item.get("volume"), item.get("issue"), item.get("page")] if v),
    ]
    return ". ".join(str(t).rstrip(".") for t in s if t) + ". " + (link or "")


def styles(normalized, selected, style):
    keys = [r["key"] for r in selected]
    if style not in ("numeric", "author-date"):
        raise ValueError("选择 numeric、author-date，或通过 --csl 提供样式。")
    labels = {}
    references = []
    order = selected
    if style == "author-date":
        order = sorted(
            selected, key=lambda r: (label(r["item"]).casefold(), r["item"].get("title", ""))
        )
    count = collections.Counter(label(r["item"]) for r in order)
    seen = collections.Counter()
    for r in order:
        k = r["key"]
        item = r["item"]
        tag = label(item)
        year_suffix = ""
        if style == "numeric":
            tag = str(keys.index(k) + 1)
            prefix = "[" + tag + "] "
        else:
            n = seen[tag]
            seen[tag] += 1
            if count[tag] > 1:
                year_suffix = chr(97 + n) if n < 26 else "-" + str(n + 1)
                tag += year_suffix
            prefix = ""
        labels[k] = tag
        references.append(prefix + source_line(item, year_suffix))

    def fmt(m):
        values = [labels[x] for x in keylist(m, False)]
        return (
            "[" + ", ".join(values) + "]" if style == "numeric" else "(" + "; ".join(values) + ")"
        )

    styled = {}
    fence = False
    for k, v in normalized.items():
        if re.match(r"^\s*(?:~~~|\x60{3})", v):
            fence = not fence
        styled[k] = (
            v
            if fence or re.match(r"^\s*(?:~~~|\x60{3})", v)
            else "".join(
                t if i % 2 else MD.sub(fmt, t)
                for i, t in enumerate(re.split(r"(\x60[^\x60]*\x60)", v))
            )
        )
    return styled, references


def csl_md(normalized, selected, csl):
    path = Path(csl).resolve(strict=True)
    if path.suffix.casefold() != ".csl":
        raise ValueError("需要本地 CSL 样式文件")
    raw = path.read_bytes()
    if b"<!DOCTYPE" in raw.upper() or b"<!ENTITY" in raw.upper() or b"independent-parent" in raw:
        raise ValueError("请使用独立的本地 CSL 样式")
    with tempfile.TemporaryDirectory() as tmp:
        f = Path(tmp) / "refs.json"
        f.write_text(db.dump([r["item"] for r in selected]), encoding="utf-8")
        args = [
            "-f",
            "markdown-yaml_metadata_block-raw_html-raw_tex",
            "-t",
            "plain",
            "--wrap=none",
            "--citeproc",
            "--bibliography",
            str(f),
            "--csl",
            str(path),
            "-M",
            "reference-section-title=参考文献",
            "--fail-if-warnings",
        ]
        return db.pandoc(args, "\n".join(normalized.values()) + "\n")


def csl_fields(fields, selected, path):
    # Ask citeproc to format only the clusters, in order. Keep the author's prose intact.
    marker = "RWCITATIONSEPARATOR"
    entries = []
    for v in fields.values():
        entries.extend(m[0] for m in MD.finditer(v))
    chunks = {
        str(n): "\n" + marker + str(n) + "X " + item + " XRWCLOSE\n"
        for n, item in enumerate(entries)
    }
    result = csl_md(chunks, selected, path)
    vals = re.findall(marker + r"\d+X (.+?) XRWCLOSE", result)
    if len(vals) != len(entries) or "\n参考文献\n" not in result:
        raise ValueError("此样式无法还原行内引文。请按原刊会样式单独排版。")
    it = iter(vals)
    parts = {k: MD.sub(lambda m: next(it), v) for k, v in fields.items()}
    refs = result.rsplit("\n参考文献\n", 1)[1].strip()
    refs = [re.sub(r"\s+", " ", x).strip() for x in re.split(r"\n\s*\n", refs) if x.strip()]
    if len(refs) != len(selected):
        raise ValueError("CSL 返回文末表项数与引用数不一致，保留核查报告。")
    return parts, refs


def render_template(template_path, parts, refs, samples=None):
    # Page and run formatting stay in template.py. Use native line breaks for separate entries.
    suffix = template_path.suffix.lower()
    with tempfile.TemporaryDirectory() as tmp:
        temp = Path(tmp) / ("filled" + suffix)
        parts = {**parts, "references": "\n".join(refs)}
        info = template.run(template_path, parts, temp, samples, reference_lines=True)
        return {"manuscript" + suffix: temp.read_bytes(), "fields-used.json": db.dump(info)}


def run(args):
    if args.out.exists():
        raise ValueError("输出目录已存在，请使用新目录。")
    ext = args.draft.suffix.lower()
    samples = db.load(args.samples) if args.samples else None
    if args.samples and not args.template:
        raise ValueError("--samples 必须配合 --template")
    if args.template and ext != ".json":
        raise ValueError("模板填充需要 JSON 字段稿。")
    if args.csl and ext not in (".txt", ".md", ".json"):
        raise ValueError("CSL 排版需要 Markdown 主稿。")
    order = None
    if args.template:
        if args.template.suffix.lower() not in (".docx", ".tex"):
            raise ValueError("请先选择 .docx 或 .tex 主文件")
        if samples:
            inverse = {text: key for key, text in samples.items()}
            if args.template.suffix.lower() == ".tex":
                order = template.tex(args.template.read_bytes(), {}, inverse)[0]["fields"]
            else:
                with ZipFile(args.template) as z:
                    template.checked_zip(z)
                    order = template.docx(z, {}, inverse)[0]["fields"]
        else:
            order = template.run(args.template)["fields"]
        if "references" not in order:
            raise ValueError("模板需要可定位的文末表位置。")
    report, normalized, selected = check(args.library, args.draft, args.evidence, order)
    eligible = (
        not report["issues"]
        and bool(report["links"])
        and all(x["status"] == "direct" for x in report["links"])
    )
    report["matched_direct_only"] = eligible
    canformat = not report["issues"] and (eligible or args.format_only)
    out = {
        "audit.json": db.dump(report),
        "audit.md": report_md(report),
        "evidence.json": db.dump(report["links"]),
    }
    if not report["issues"]:
        out["cited.bib"] = "\n\n".join(db.bib(r) for r in selected) + "\n"
        out["cited.csl.json"] = db.dump([r["item"] for r in selected])
        if ext != ".docx":
            out["normalized" + ext] = (
                db.dump(normalized) if ext == ".json" else "\n".join(normalized.values()) + "\n"
            )
    if args.format_only:
        out["audit.md"] += "\n仅按作者要求排版，证据状态以表内记录为准。排版不表示引用核验通过。\n"
    if canformat and ext in (".md", ".txt", ".json"):
        try:
            if args.csl and ext != ".json":
                out["styled.txt"] = csl_md(normalized, selected, args.csl)
            else:
                parts, refs = (
                    csl_fields(normalized, selected, args.csl)
                    if args.csl
                    else styles(normalized, selected, args.style)
                )
                if ext == ".json":
                    out["styled.json"] = db.dump({**parts, "references": refs})
                    if args.template:
                        out.update(render_template(args.template, parts, refs, samples))
                else:
                    out["styled.md"] = (
                        "\n".join(parts.values()) + "\n\n## 参考文献\n\n" + "\n\n".join(refs) + "\n"
                    )
        except (ValueError, KeyError, OSError, subprocess.SubprocessError) as err:
            db.write(args.out, out)
            raise ValueError(f"已保留核查结果，模板或样式输出失败。{err}") from err
    db.write(args.out, out)
    print(
        f"文献 {len(report['used'])} 篇，引用关系 {len(report['links'])} 处，结构提示 {len(report['issues'])} 项。"
    )
    if not eligible:
        print("需复核，详见 audit.md。")
        if args.strict:
            return 3
    return 0


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("library", type=Path)
    ap.add_argument("draft", type=Path)
    ap.add_argument("--out", required=True, type=Path)
    for name in ("evidence", "template", "samples"):
        ap.add_argument("--" + name, type=Path)
    choices = ap.add_mutually_exclusive_group()
    choices.add_argument("--style", choices=["numeric", "author-date"], default="numeric")
    choices.add_argument("--csl", type=Path)
    ap.add_argument(
        "--format-only",
        action="store_true",
        help="Format existing citations without upgrading support levels.",
    )
    ap.add_argument(
        "--strict", action="store_true", help="Exit 3 if any recorded link still needs review."
    )
    try:
        return run(ap.parse_args())
    except (
        OSError,
        ValueError,
        KeyError,
        TypeError,
        AttributeError,
        subprocess.SubprocessError,
        BadZipFile,
    ) as e:
        ap.error(str(e))


if __name__ == "__main__":
    raise SystemExit(main())
