"""Exercise the review layout checker on real and synthetic WordprocessingML."""
from __future__ import annotations

import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

ROOT = Path(sys.argv[1] if len(sys.argv) > 1 else Path(__file__).parents[1]).resolve()
NS = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'
STYLES = f"""<w:styles {NS}>
<w:style w:type="paragraph" w:styleId="Normal"><w:rPr>
<w:rFonts w:ascii="Times New Roman" w:eastAsia="宋体"/><w:sz w:val="21"/>
</w:rPr></w:style>
<w:style w:type="paragraph" w:styleId="BodyText"><w:basedOn w:val="Normal"/></w:style>
<w:style w:type="paragraph" w:styleId="Title"><w:basedOn w:val="Color"/></w:style>
<w:style w:type="paragraph" w:styleId="Color"><w:rPr><w:color w:val="193A50"/></w:rPr></w:style>
<w:style w:type="character" w:styleId="Hyperlink"><w:rPr><w:color w:themeColor="hyperlink"/></w:rPr></w:style>
<w:style w:type="table" w:styleId="Striped">
<w:tblStylePr w:type="band1Horz"><w:tcPr><w:shd w:fill="F0F5F6"/></w:tcPr></w:tblStylePr>
</w:style></w:styles>"""


def check(doc, expected, *options):
    result = subprocess.run([sys.executable, "-B", str(ROOT / "scripts/check_review_layout.py"), str(doc), *options],
                            capture_output=True, encoding="utf-8", timeout=15)
    assert result.returncode == expected, result
    return json.loads(result.stdout)


def package(path, body, margin=""):
    with ZipFile(path, "w") as doc:
        doc.writestr("word/styles.xml", STYLES)
        doc.writestr("word/document.xml", f"<w:document {NS}><w:body>{body}</w:body></w:document>")
        if margin:
            for part in ("header1", "footer1"):
                doc.writestr(f"word/{part}.xml", f"<w:hdr {NS}>{margin}</w:hdr>")


def font_cases(path):
    def run(text, face, half_points, extra=""):
        return (f'<w:r><w:rPr><w:rFonts w:ascii="Times New Roman" w:eastAsia="{face}"/>'
                f'<w:color w:val="000000"/><w:sz w:val="{half_points}"/>{extra}</w:rPr><w:t>{text}</w:t></w:r>')

    def para(style, runs):
        return f'<w:p><w:pPr><w:pStyle w:val="{style}"/></w:pPr>{runs}</w:p>'

    body = (para("Title", run("综述", "黑体", 36))
            + para("RWAbstract", run("摘要　", "黑体", 18) + run("结果", "楷体_GB2312", 18))
            + para("RWAbstract", run("关键词", "SimHei", 18) + run("测试", "KaiTi", 18))
            + para("Heading1", run("1 引言", "黑体", 28))
            + para("Heading2", run("1.1 比较", "黑体", 21))
            + para("BodyText", '<w:r><w:t>正文1</w:t></w:r>' + run("[1]", "宋体", 14, '<w:vertAlign w:val="superscript"/>'))
            + para("Caption", run("图1　流程", "宋体", 18))
            + para("RWTableCaption", run("表1　比较", "黑体", 18))
            + '<w:tbl><w:tr><w:tc>' + para("Normal", run("数据", "宋体", 15)) + '</w:tc></w:tr></w:tbl>'
            + para("RWReferenceHeading", run("参考文献", "黑体", 21))
            + para("RWReferences", run("[1] 例", "宋体", 18)))
    package(path, body)
    assert not check(path, 0, "--check-fonts")["findings"]
    package(path, body.replace("楷体_GB2312", "宋体").replace('w:val="15"', 'w:val="24"')
            .replace("Times New Roman", "Arial").replace("正文1", "正文"))
    assert not check(path, 0)["findings"]
    errors = check(path, 3, "--check-fonts")["findings"]
    assert {f["kind"] for f in errors} == {"font_size", "font_family"}
    assert any("Arial" in f["value"] for f in errors)
    assert any("表格" in f["value"] for f in errors)
    assert any("楷体" in f["value"] for f in errors)


def main():
    assert not check(ROOT / "assets/templates/review-zh.docx", 0, "--check-fonts")["findings"]
    template = ROOT / "assets/templates/review-zh.docx"
    with ZipFile(template) as z:
        from xml.etree import ElementTree as ET
        w = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
        styles = {s.get(w+"styleId"): s for s in ET.fromstring(z.read("word/styles.xml")).findall(w+"style")}
        for name, family, size in (("Title", "黑体", 36), ("RWAbstract", "楷体", 18), ("Normal", "宋体", 21),
                                   ("Heading1", "黑体", 28), ("Heading2", "黑体", 21), ("Caption", "宋体", 18),
                                   ("RWTableCaption", "黑体", 18), ("RWTableText", "宋体", 15),
                                   ("RWReferences", "宋体", 18)):
            props = styles[name].find(w+"rPr")
            assert props.find(w+"rFonts").get(w+"eastAsia") == family, name
            assert props.find(w+"rFonts").get(w+"ascii") == "Times New Roman", name
            assert props.find(w+"sz").get(w+"val") == str(size), name
        fields = {n.get(w+"name") for n in ET.fromstring(z.read("word/document.xml")).iter(w+"bookmarkStart")}
        assert fields == {"rw_"+key for key in "title authors abstract keywords intro scope synthesis discussion declarations references".split()}
    with TemporaryDirectory() as tmp:
        path = Path(tmp) / "测试 文件.docx"
        font_cases(path)
        title = '<w:p><w:pPr><w:pStyle w:val="Title"/></w:pPr><w:r><w:t>标题</w:t></w:r></w:p>'
        neutral = title.replace("<w:r>", '<w:r><w:rPr><w:color w:val="000000"/></w:rPr>')
        package(path, neutral + "<w:p><w:r><w:drawing/></w:r></w:p>")
        good = check(path, 0)
        assert good["pictures"] and good["manual_review"] and not good["findings"]
        package(path, title + """
        <w:p><w:hyperlink><w:r><w:rPr><w:rStyle w:val="Hyperlink"/></w:rPr>
        <w:t>[12]</w:t></w:r></w:hyperlink></w:p>
        <w:tbl><w:tblPr><w:tblStyle w:val="Striped"/><w:tblLook w:firstRow="1"/>
        <w:tblBorders><w:insideV w:val="single"/><w:right w:val="nil"/></w:tblBorders></w:tblPr>
        <w:tr><w:tc><w:tcPr><w:shd w:fill="193A50"/></w:tcPr></w:tc></w:tr>
        <w:tr><w:tc/><w:tc><w:tcPr><w:shd w:fill="FFFFFF"/></w:tcPr></w:tc></w:tr>
        <w:tr><w:tc><w:tcPr><w:shd w:fill="EFEFEF"/></w:tcPr></w:tc></w:tr>
        </w:tbl>""", margin=title)
        problems = check(path, 3)["findings"]
        assert {(row["kind"], row["value"], row["count"]) for row in problems} == {
            ("text_color", "193A50", 1), ("citation_color", "theme:hyperlink", 1),
            ("vertical_rule", "insideV", 1), ("header_fill", "193A50", 1),
            ("body_fill", "F0F5F6", 1), ("body_fill", "EFEFEF", 1)}
        assert {row["locations"][0].partition(":")[0] for row in problems} == {
            "word/document.xml", "word/header1.xml", "word/footer1.xml"}
        path.write_bytes(b"invalid")
        assert check(path, 2)["status"] == "error"
        package(path, "<w:p>")
        assert check(path, 2)["status"] == "error"
    print("review layout: template, overrides, fonts, images, used styles, margins, tables and bad input passed")


if __name__ == "__main__":
    main()
