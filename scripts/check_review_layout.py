"""Inspect visible DOCX formatting for the default monochrome review layout, without editing."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import re
import sys
from xml.etree import ElementTree as ET
from zipfile import BadZipFile, ZipFile

W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
CITE = re.compile(r"^\s*(?:[\[［]\d+|doi\b|https?://|10\.\d{4,9}/)", re.I)
VERTICAL = {"left", "right", "start", "end", "insideV"}
FONTS = {
    "题名": ("黑体", 18), "标签": ("黑体", 9), "摘要关键词": ("楷体", 9),
    "正文": ("宋体", 10.5), "一级标题": ("黑体", 14), "二级标题": ("黑体", 10.5),
    "图题": ("宋体", 9), "表题": ("黑体", 9), "表格": ("宋体", 7.5), "文献": ("宋体", 9),
    "文献标题": ("黑体", 10.5)
}
TEMPLATE_ROLES = {"RWAbstract": "摘要关键词", "RWAuthor": None, "RWReferences": "文献",
                  "RWReferenceHeading": "文献标题", "RWTableCaption": "表题", "RWTableText": "表格",
                  "Title": "题名", "Heading1": "一级标题", "Heading2": "二级标题"}
ALIASES = {"simhei": "黑体", "simsun": "宋体", "kaiti": "楷体",
           "楷体_gb2312": "楷体", "kaiti_gb2312": "楷体"}
LABEL = re.compile(r"^\s*(?:摘\s*要|关\s*键\s*词)\s*[:：]?\s*")


def find(node, path):
    if node is not None:
        return node.find("/".join(W + tag for tag in path.split("/")))


def value(node, key="val"):
    return node.get(W + key, "") if node is not None else ""


def ink(node, key="val"):
    theme = value(node, "themeFill" if key == "fill" else "themeColor")
    if theme and theme != "none":
        if theme in ("dark1", "text1"):
            return "000000"
        if theme in ("light1", "background1"):
            return "FFFFFF"
        return "theme:" + theme
    return value(node, key).upper()


def dark(color):
    # Accept script-generated neutral near-black as well as Word default black.
    return color in ("", "AUTO") or (re.fullmatch(r"([0-9A-F]{2})\1\1", color)
                                     and int(color[:2], 16) <= 32)


def read_xml(doc, name):
    if doc.getinfo(name).file_size > 16 * 1024 * 1024:
        raise ValueError("XML 部件过大 " + name)
    raw = doc.read(name)
    if re.search(rb"<!DOCTYPE|<!ENTITY", raw.replace(b"\0", b""), re.I):
        raise ValueError("不支持自定义 XML 实体")
    return ET.fromstring(raw)


def role_of(text, style, p, first, references):
    style = re.sub(r"[\s_-]", "", style).lower()
    if style in ("title", "标题", "题名", "中文题名", "中文标题") or (
            first and value(find(p, "pPr/jc")) == "center" and re.search("[一-鿿]", text)):
        return "题名"
    if LABEL.match(text) or style in ("abstract", "keywords", "摘要", "关键词"):
        return "摘要关键词"
    if style in ("heading1", "标题1", "一级标题") or value(find(p, "pPr/outlineLvl")) == "0":
        return "一级标题"
    if style in ("heading2", "标题2", "二级标题") or value(find(p, "pPr/outlineLvl")) == "1":
        return "二级标题"
    if references or style in ("bibliography", "参考文献", "references"):
        return "文献"
    if re.match(r"^图\s*\d+(?:\s|[：:])", text) or style in ("figurecaption", "图题"):
        return "图题"
    if re.match(r"^表\s*\d+(?:\s|[：:])", text) or style in ("tablecaption", "表题"):
        return "表题"
    if style in ("", "normal", "bodytext", "正文") and not re.match(r"^(注[：:\s]|Abstract\b|Keywords\b)", text):
        return "正文"


def check_run(cascade, role, text, where, flag):
    def setting(tag, key="val"):
        for layer in cascade:
            node = find(layer, "rPr/" + tag)
            if key in ("eastAsia", "ascii") and value(node, key + "Theme"):
                return ""  # Resolving theme fonts requires the native renderer.
            if value(node, key):
                return value(node, key)
        return ""

    if not role or not text.strip() or setting("vertAlign") == "superscript":
        return
    family, points = FONTS[role]
    size = setting("sz")
    if size.isdecimal() and int(size) != 2 * points:
        flag("font_size", where, f"{role} {int(size)/2:g}pt → {points:g}pt")
    for key, pattern, expected in (("eastAsia", "[一-鿿]", family), ("ascii", "[a-zA-Z0-9]", "Times New Roman")):
        actual = setting("rFonts", key)
        if actual and re.search(pattern, text) and ALIASES.get(actual.lower(), actual).lower() != expected.lower():
            flag("font_family", where, f"{role} {actual} → {expected}")


def inspect(path, check_fonts=False):
    if path.suffix.lower() != ".docx":
        raise ValueError("请提供 .docx 文档")
    issues = {}
    pictures = []

    def flag(kind, where, detail):
        row = issues.setdefault((kind, detail, where.partition(":")[0]),
                                dict(kind=kind, value=detail, count=0, locations=[]))
        row["count"] += 1
        if len(row["locations"]) < 5:
            row["locations"].append(where)

    def inherited(key):
        seen = set()
        while key in styles and key not in seen:
            seen.add(key)
            yield styles[key]
            key = value(find(styles[key], "basedOn"))

    def borders(group, where):
        if group is None:
            return
        for edge in group:
            side = edge.tag.removeprefix(W)
            if value(edge) in ("", "none", "nil") or value(edge, "sz") == "0":
                continue
            if side in VERTICAL:
                flag("vertical_rule", where, side)
            color = ink(edge, "color")
            if not dark(color):
                flag("colored_rule", where + "." + side, color)

    def paragraphs(part, name):
        fonts = check_fonts and name == "word/document.xml"
        cells = {p for cell in part.iter(W + "tc") for p in cell.iter(W + "p")} if fonts else set()
        references = False
        first = True
        for i, p in enumerate(part.iter(W + "p"), 1):
            loc = f"{name}:p{i}"
            style = value(find(p, "pPr/pStyle")) or default
            base = [*inherited(style), defaults]
            if fonts:
                paragraph = "".join(t.text or "" for t in p.iter(W + "t"))
                label = LABEL.match(paragraph)
                start = 0
                style_name = value(find(styles.get(style), "name")) or style
                role = TEMPLATE_ROLES.get(style, role_of(paragraph.strip(), style_name, p, first, references))
                if p in cells:
                    role = "表格"
                if p not in cells and paragraph.strip():
                    first = False
                    if re.fullmatch(r"参考文献|references", "".join(paragraph.split()), re.I):
                        references = True
                        role = "文献标题"
                    elif role == "一级标题":
                        references = False
                    elif paragraph.strip().startswith(("摘要", "关键词")) and label:
                        role = "摘要关键词"
            for layer in (p, *base):
                rules = find(layer, "pPr/pBdr")
                if rules is not None:
                    borders(rules, loc)
                    break
            for j, run in enumerate(p.iter(W + "r"), 1):
                where = loc + f".r{j}"
                if find(run, "drawing") is not None or find(run, "pict") is not None:
                    pictures.append(where)
                text = "".join(t.text or "" for t in run.findall(W + "t"))
                if fonts:
                    split = max(0, label.end() - start) if label and role == "摘要关键词" else 0
                    start += len(text)
                if not text.strip():
                    continue
                char = value(find(run, "rPr/rStyle"))
                cascade = (run, *inherited(char), *base)
                hidden = next((v for layer in cascade if (v := find(layer, "rPr/vanish")) is not None), None)
                if hidden is not None and value(hidden) not in ("off", "false", "0"):
                    continue
                if fonts:
                    if split:
                        check_run(cascade, "标签", text[:split], where, flag)
                    check_run(cascade, role, text[split:], where, flag)
                for layer in cascade:
                    color = find(layer, "rPr/color")
                    if color is None:
                        continue
                    if not dark(ink(color)):
                        kind = "citation_color" if CITE.search(text) or char == "Hyperlink" else "text_color"
                        flag(kind, where + (f"[{style}]" if style else ""), ink(color))
                    break

    def tables(part, name):
        for i, table in enumerate(part.iter(W + "tbl"), 1):
            loc = f"{name}:table{i}"
            style = value(find(table, "tblPr/tblStyle"))
            layers = [table, *inherited(style)]
            rules = next((b for layer in layers if (b := find(layer, "tblPr/tblBorders")) is not None), None)
            borders(rules, loc)
            look = find(table, "tblPr/tblLook")
            conditional = {}
            for layer in layers[1:]:
                for prop in layer.findall(W + "tblStylePr"):
                    conditional.setdefault(value(prop, "type"), prop)
            for r, row in enumerate(table.findall(W + "tr"), 1):
                header = r == 1 or find(row, "trPr/tblHeader") is not None
                opts = []
                first = value(look, "firstRow") in ("1", "true")
                if r == 1 and first:
                    opts.append(conditional.get("firstRow"))
                elif value(look, "noHBand") not in ("1", "true"):
                    opts.append(conditional.get("band1Horz" if (r - first) % 2 else "band2Horz"))
                for c, cell in enumerate(row.findall(W + "tc"), 1):
                    where = loc + f".row{r}.cell{c}"
                    borders(find(cell, "tcPr/tcBorders"), where)
                    for layer in (cell, *opts, *layers[1:]):
                        shd = find(layer, "tcPr/shd")
                        if shd is not None:
                            fill = ink(shd, "fill")
                            if value(shd) != "nil" and fill not in ("", "AUTO", "FFFFFF"):
                                flag("header_fill" if header else "body_fill", where, fill)
                            break

    with ZipFile(path) as doc:
        names = doc.namelist()
        if len(names) > 4096 or "word/document.xml" not in names:
            raise ValueError("文档缺少主文件或部件过多")
        sheet = read_xml(doc, "word/styles.xml") if "word/styles.xml" in names else ET.Element("styles")
        styles = {value(s, "styleId"): s for s in sheet.findall(W + "style")}
        default = next((k for k, s in styles.items() if value(s, "type") == "paragraph"
                        and value(s, "default") in ("1", "true")), "")
        defaults = find(sheet, "docDefaults/rPrDefault")
        for name in names:
            if not re.fullmatch(r"word/(document|header\d*|footer\d*)\.xml", name):
                continue
            part = read_xml(doc, name)
            if name == "word/document.xml" and (part.tag != W + "document" or find(part, "body") is None):
                raise ValueError("Word 主文件结构异常")
            paragraphs(part, name)
            tables(part, name)
    return {"status": "needs-review" if issues else "ok",
            "scope": ("按可识别段落抽查显式字体、字号，跳过上标及未解析的主题字体。" if check_fonts else "")
                     + "默认黑白稿显式样式抽查，位置最多列五处。另查实际分页、条件样式和插图。",
            "findings": list(issues.values()), "pictures": pictures,
            "manual_review": ["请目视复核插图的配色、图中文字及黑白打印可辨性。"] if pictures else []}


def main():
    parser = argparse.ArgumentParser(description="检查默认中文综述 Word 的文字、表格和页眉页脚配色")
    parser.add_argument("docx", type=Path)
    parser.add_argument("--check-fonts", action="store_true", help="额外抽查默认中文综述的显式字体、字号")
    try:
        args = parser.parse_args()
        result = inspect(args.docx, args.check_fonts)
    except (OSError, BadZipFile, ET.ParseError, KeyError, ValueError, RuntimeError) as exc:
        result = {"status": "error", "message": str(exc)}
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return {"ok": 0, "needs-review": 3, "error": 2}[result["status"]]


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(main())
