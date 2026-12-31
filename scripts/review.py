"""Bundled production tools for Chinese narrative reviews. No other Skill is discovered."""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path
import re
from collections import Counter


def arguments(parser):
    commands = parser.add_subparsers(dest="review_action", required=True)
    profile = commands.add_parser("profile", help="统计一份可提取文本的样文或成稿 PDF")
    profile.add_argument("file", type=Path)
    profile.add_argument("--pages", type=Path, help="将各页渲染为 PNG，供人工复核")
    profile.add_argument("--width", type=int, default=880, help="页面预览宽度，单位为像素")
    prose = commands.add_parser("prose", help="定位中文叙述性综述中的流程化表述，供作者复读")
    prose.add_argument("file", type=Path, help="带摘要和正文的 UTF-8 Markdown 或纯文本")
    figures = commands.add_parser("figures", help="从图形说明与数值表生成 SVG 和高分辨率 PNG")
    figures.add_argument("file", type=Path, help="绘图 JSON")
    figures.add_argument("--out", type=Path, required=True)
    figures.add_argument("--proofs", type=Path, help="小尺寸校样，存入独立目录")
    figures.add_argument("--font-zh", help="本地中文字体文件")
    figures.add_argument("--font-en", help="本地西文字体文件")
    book = commands.add_parser("compose", help="套用包内中文综述模板，生成带引文和可编辑表格的 Word")
    book.add_argument("file", type=Path, help="带引用键的 Markdown")
    book.add_argument("--refs", type=Path, required=True, help="CSL JSON 或 library.json")
    book.add_argument("--out", type=Path, required=True, help="新 DOCX 的路径")
    book.add_argument("--options", type=Path, help="可选排版参数 JSON")
    compare = commands.add_parser("compare", help="同口径比较样文和新稿，不自动给论文打分")
    compare.add_argument("file",type=Path,help="成稿 PDF")
    compare.add_argument("--reference",type=Path,required=True,help="用户指定的参考 PDF")
    compare.add_argument("--docx",type=Path,help="同一版本 Word 稿，检查图表与附注")
    compare.add_argument("--source",type=Path,help="与成稿对应的 Markdown，定位图表前的正文提及")
    for cmd in (book, figures, profile, compare, prose):
        cmd.add_argument("--force", action="store_true", help="允许覆盖同名输出")
        cmd.add_argument("--trace", type=Path, help="另存可核对的执行记录")


def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest() if hasattr(hashlib, "file_digest") else hashlib.sha256(f.read()).hexdigest()


def refuse_existing(path, force):
    if path.is_symlink() or (path.exists() and not force):
        raise ValueError(f"输出路径已存在或为符号链接，请另选新路径：{path}")


def profile_pdf(args):
    import pymupdf as fitz
    if not 260 <= args.width <= 3600:
        raise ValueError("预览宽度请设在 260 到 3600 像素范围")
    font_sizes, colors, figures, tables, refs = Counter(), Counter(), {}, {}, set()
    end, body, rows = None, [], []
    with fitz.open(args.file) as pdf:
        if not pdf.is_pdf or pdf.needs_pass:
            raise ValueError("需要可读取且未加密的 PDF")
        if args.pages:
            args.pages.mkdir(parents=True, exist_ok=True)
        for n, page in enumerate(pdf, 1):
            if args.pages:
                img = args.pages / f"p{n:02d}.png"
                refuse_existing(img, args.force)
                page.get_pixmap(matrix=fitz.Matrix(args.width / page.rect.width,
                                                   args.width / page.rect.width)).save(str(img))
            text = page.get_text()
            fragments = text.splitlines()
            for line in fragments:
                line = line.strip()
                if re.fullmatch("参\\s*考\\s*文\\s*献|References", line, re.I):
                    end = end or n
                if end is None:
                    body.append(line)
                    for tag, store in (("图", figures), ("表", tables)):
                        m = re.match(tag + r"\s*(\d+)(?=\s|[.．：:])", line)
                        if m:
                            store.setdefault(int(m[1]), n)
                else:
                    refs.update(int(v) for v in re.findall(r"^\s*[\[［](\d{1,4})[\]］]", line))
            for block in page.get_text("dict", flags=fitz.TEXTFLAGS_DICT & ~fitz.TEXT_PRESERVE_IMAGES)["blocks"]:
                for ln in block.get("lines", []):
                    for span in ln["spans"]:
                        size = round(span["size"] * 2) / 2
                        font = span["font"].split("+")[-1]
                        font_sizes[(font, size)] += len(span["text"].strip())
            for drawing in page.get_drawings():
                for k in ("fill", "color"):
                    val = drawing.get(k)
                    if val and len(val) == 3:
                        colors["#" + "".join("%02X" % round(max(0, min(1, c)) * 255) for c in val)] += 1
            rows.append({"page": n, "hanzi": len(re.findall("[一-鿿]", text)),
                         "images": len(page.get_image_info()), "visible_chars": len(re.sub(r"\s+", "", text))})
    joined = "".join(body)
    if not joined.strip():
        raise ValueError("PDF 未提取到正文，请先核对是否为影印本")
    return {"pages": len(rows), "reference_start": end, "pre_ref_hanzi": len(re.findall("[一-鿿]", joined)),
            "pre_ref_chars": len(re.sub(r"\s+", "", joined)), "figures": figures, "tables": tables,
            "last_reference_label": max(refs, default=None), "detected_reference_labels": len(refs),
            "fonts": [[*name, count] for name, count in font_sizes.most_common(20)],
            "vector_colors": dict(colors.most_common(14)), "page_details": rows,
            "scope": "按 PDF 文本流计数，含可提取的题名、摘要、页眉、表文及图注。图内文字取决于导出方式。图表编号和文献末号仅供定位，需核对跨栏、跨页与无空格题名。"}


def source_callouts(path):
    """Locate nearby callouts in the package's line-based Chinese review format."""
    if path.suffix.lower() != ".md":
        raise ValueError("--source 请提供排版所用的 Markdown 稿")
    source = [(i, s.strip()) for i, s in enumerate(path.read_text(encoding="utf-8-sig").splitlines(), 1)
              if s.strip()]
    callouts, excluded, findings = {}, [], {}
    para = 0
    for j, (n, line) in enumerate(source):
        cap = re.match(r"!\[(图)\s*(\d+)\s", line)
        if not cap and j + 1 < len(source) and source[j + 1][1].startswith("|"):
            cap = re.match(r"(表)\s*(\d+)\s", line)
        if cap:
            tag = "".join(cap.groups())
            if tag in findings:
                raise ValueError(f"稿源中 {tag} 编号重复")
            matches = callouts.get(tag, [])
            mention, position = matches[-1] if matches else (None, None)
            findings[tag] = dict(caption=n, mention_line=mention,
                                 paragraphs_between=para-position if matches else None,
                                 candidate_lines=[row[0] for row in matches])
            continue
        if line.startswith(("#","|","![","表注","图注","公式　","作者　","摘要","关键词","Abstract","Keywords","English title")):
            continue
        para += 1
        external = False
        last = 0
        for m in re.finditer(r"(图|表)\s*(\d+)(?!\d|[.．-]\d)", line):
            tag = "".join(m.groups())
            prefix = line[last:m.start()]
            # Avoid "据某研究表3、表4整理" and "参见文献[1]的图2".
            external = bool(
                re.search(r"(?:原文|原论文|该文|论文|该研究|原研究|他文|文献(?:\[[^]]+\])?|"
                          r"\[@[^]]+\]|[a-zA-Z0-9])(?:中|的|中的|所附)?\s*$", prefix)
                or (external and re.fullmatch(r"[\s、及和与或，,~～至]+", prefix)))
            last = m.end()
            if external:
                excluded.append(dict(tag=tag,line=n))
            elif tag not in findings:
                callouts.setdefault(tag, []).append((n, para))
    return dict(sha256=sha(path), locations=findings, possible_external=excluded,
                scope="按稿源行号定位最近的前置提及，排除题注、表内文字及部分外部文献编号。涉及同号表格、跨节引用或提取遗漏时人工确认。")


def compare_pdf(args):
    """Use the same extraction on both PDFs. A layout comparison never asserts academic parity."""
    import pymupdf as fitz
    if args.reference.resolve()==args.file.resolve() or args.file.samefile(args.reference):
        raise ValueError("样文与新稿不能是同一个文件")
    def describe(path):
        raw=profile_pdf(argparse.Namespace(file=path,width=640,pages=None))
        return dict(sha256=sha(path),pages=raw["pages"],hanzi=raw["pre_ref_hanzi"],
                    chars=raw["pre_ref_chars"],first_reference_page=raw["reference_start"],
                    references=raw["detected_reference_labels"],figures=len(raw["figures"]),
                    tables=len(raw["tables"]),figure_pages=raw["figures"],table_pages=raw["tables"],
                    fonts=raw["fonts"])
    sample,new=map(describe,(args.reference,args.file))
    if sample["sha256"] == new["sha256"]:
        raise ValueError("样文与新稿的 PDF 内容相同，请分别提供两份稿件")
    warnings=[]
    for tag,info in (("样文",sample),("成稿",new)):
        if not info["first_reference_page"]:
            warnings.append(f"{tag}未定位文献表，文字统计可能包含文末内容。")
        for kind in ("figure_pages","table_pages"):
            ids=sorted(info[kind])
            if ids and ids!=list(range(1,len(ids)+1)):
                warnings.append(f"{tag} {kind} 的编号不连续或有漏检。")
    result=dict(reference=sample,manuscript=new,
                differences={k:new[k]-sample[k] for k in ("pages","hanzi","chars","references","figures","tables")},
                warnings=warnings,
                scope="差值按新稿减样文。题名、页眉、摘要、可提取图表文字等都可能计入。图像、脚注和双栏阅读顺序需目检。仅比较版式和数量，不评价学术质量。")
    if args.docx:
        from zipfile import ZipFile
        from xml.etree import ElementTree as ET
        ns={"w":"http://schemas.openxmlformats.org/wordprocessingml/2006/main",
            "m":"http://schemas.openxmlformats.org/officeDocument/2006/math"}
        with ZipFile(args.docx) as z:
            doc=ET.fromstring(z.read("word/document.xml"))
        stats=dict(sha256=sha(args.docx),tables=len(doc.findall(".//w:tbl",ns)),
                   figures=len(doc.findall(".//w:drawing",ns)),equations=len(doc.findall(".//m:oMath",ns)))
        for what in ("tables","figures"):
            if stats[what]!=new[what]:
                warnings.append(f"Word {what} 数与 PDF 图题或表题识别数不一致。")
        def compact(text):
            return re.sub(r"\s+|\[.*?\]","",text)
        with fitz.open(args.file) as pdf:
            pages=[compact(page.get_text()) for page in pdf]
        nearby=[]
        pending=None
        for para in doc.findall("./w:body/w:p",ns):
            style=para.find("w:pPr/w:pStyle",ns)
            val=style.get("{"+ns["w"]+"}val","") if style is not None else ""
            text="".join(u.text or "" for u in para.findall(".//w:t",ns)).strip()
            if not text:continue
            if val in {"RWCaption","RWTableCaption"}:
                pending=text
            elif val=="RWNote" and pending:
                def findpages(s):
                    token=compact(s)
                    # With shared prefixes, prefer a longer match over the first matching page.
                    for size in (48,32,16):
                        lead=token[:size]
                        hits=[i for i,page in enumerate(pages,1) if lead and lead in page]
                        if hits:
                            return hits
                    return []
                caps,notes=findpages(pending),findpages(text)
                nearby.append({"caption":pending[:12],"on_pages":caps,"note_pages":notes})
                if len(caps)>1 or len(notes)>1:
                    warnings.append(f"{pending[:10]} 题注定位不唯一，请逐页核对。")
                elif not set(caps)&set(notes):
                    warnings.append(f"{pending[:10]} 题注分离或文字提取不全。")
                pending=None
            else:
                pending=None
        stats["caption_note_pairs"]=nearby
        result["word"]=stats
    if getattr(args, "source", None):
        calls = result["source"] = source_callouts(args.source)
        expected = {prefix + str(i) for prefix, field in (("表","table_pages"),("图","figure_pages"))
                    for i in new[field]}
        if set(calls["locations"]) != expected:
            warnings.append("稿源与 PDF 所识别图表编号不完全一致，请核对文件版本与图题。")
        for label, pairing in calls["locations"].items():
            if pairing["mention_line"] is None:
                warnings.append(f"{label} 未定位到正文前置提及，请排查漏引或原文同号图表。")
            elif pairing["paragraphs_between"] > 2:
                warnings.append(f"{label} 与最近的正文提及相隔多段，请核查位置。")
    result["status"]="needs-inspection" if warnings else "ok"
    return result


def run(args, root):
    if args.trace:
        refuse_existing(args.trace, args.force)
        protected = {p.resolve() for p in [args.file, getattr(args, "refs", None),
                     getattr(args, "options", None), getattr(args, "out", None),
                     getattr(args, "reference", None), getattr(args, "docx", None),
                     getattr(args, "source", None)] if p}
        if args.trace.resolve() in protected or args.trace.suffix.lower() != ".json":
            raise ValueError("执行记录应为独立的 .json 文件")
    try:
        if args.review_action == "profile":
            result = profile_pdf(args)
        elif args.review_action == "prose":
            import review_prose
            if args.file.suffix.lower() not in (".txt", ".md", ".markdown"):
                raise ValueError("文体检查请用 .md、.markdown 或 .txt 源稿")
            result = review_prose.inspect(args.file.read_text(encoding="utf-8-sig"))
        elif args.review_action == "compare":
            result = compare_pdf(args)
        elif args.review_action == "figures":
            from review_graphics import render
            result = render(args)
        else:
            from review_docx import compose
            result = compose(args, root / "assets/templates/review-zh.docx")
    except ImportError as exc:
        raise ValueError(f"综述导出组件缺少依赖 {exc.name}，参见 scripts/requirements-review.txt") from exc
    result.update(operation="review." + args.review_action, input=args.file.name, input_sha256=sha(args.file))
    result.setdefault("status", "ok")
    if args.trace:
        args.trace.parent.mkdir(parents=True, exist_ok=True)
        args.trace.write_text(json.dumps(result, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")
    return result
