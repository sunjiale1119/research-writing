"""Typeset the constrained Markdown of an evidence-linked Chinese review. No remote assets."""
from __future__ import annotations
import re
import tempfile
from pathlib import Path
from urllib.parse import urlsplit

import citations
import library as db
from review import sha, refuse_existing
from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.style import WD_STYLE_TYPE
from docx.enum.text import WD_ALIGN_PARAGRAPH as Align, WD_TAB_ALIGNMENT
from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT, WD_TABLE_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.opc.constants import RELATIONSHIP_TYPE as RT
from docx.shared import Pt, Mm, RGBColor

SONG, HEI, KAI, LATIN = "宋体", "黑体", "楷体", "Times New Roman"
FIG = re.compile(r"!\[(图\s*(\d+)\s+.+?)\]\(([^)]+)\)")
TAB = re.compile(r"表\s*(\d+)\s+(.+)")
YEAR = re.compile(r"^\d{4}$")


def set_el(parent, tag, **attrs):
    elem=parent.find(qn("w:"+tag))
    if elem is None:
        elem=OxmlElement("w:"+tag)
        parent.append(elem)
    for key,val in attrs.items():
        elem.set(qn("w:"+key),str(val))
    return elem


def runs(p, value, cn=SONG, sz=10.5, bold=False, superscript=False):
    r=p.add_run(value)
    r.font.name=LATIN
    r.font.size=Pt(sz)
    r.font.bold=bold
    r.font.italic=False
    r.font.color.rgb=RGBColor(0,0,0)
    r.font.superscript=superscript
    f=r._r.get_or_add_rPr()
    set_el(f,"rFonts",eastAsia=cn,ascii=LATIN,hAnsi=LATIN,cs=LATIN)
    set_el(f,"snapToGrid",val=0)
    return r


def para(p, *, indent=0, leading=15.75, before=0, after=0, align=Align.JUSTIFY,
         following=False, together=False):
    s=p.paragraph_format
    s.alignment=align
    s.first_line_indent=Pt(indent)
    s.space_before,s.space_after=Pt(before),Pt(after)
    if leading is not None:
        s.line_spacing=Pt(leading)
    else:
        s.line_spacing=1.0
    s.keep_with_next=following
    s.keep_together=together
    s.widow_control=True
    pr=p._p.get_or_add_pPr()
    set_el(pr,"snapToGrid",val=0)
    set_el(pr,"autoSpaceDE",val=0)
    set_el(pr,"autoSpaceDN",val=0)
    return p


def numeric(indices):
    nums=sorted(set(indices))
    ranges=[]
    for k in nums:
        if ranges and k==ranges[-1][-1]+1:
            ranges[-1].append(k)
        else:
            ranges.append([k])
    return "["+",".join(str(v[0])+"–"+str(v[-1]) if len(v)>2 else ",".join(map(str,v))
                        for v in ranges)+"]"


def records(path):
    data=db.load(path)
    ids={}
    for row in data if isinstance(data,list) else data.get("records",data.get("items",[])):
        item=row.get("item",row)
        key=row.get("key",item.get("id"))
        if not key or key in ids:
            raise ValueError(f"题录标识缺失或重复：{key}")
        ids[key]=item
    return ids


def entry(row, short_venues=False):
    authors=row.get("author",[])
    title=row["title"].strip().rstrip(".。")
    year=str(db.year(row))
    if not title or not YEAR.fullmatch(year) or not authors:
        raise ValueError("参考文献缺题名、年份或作者，请先补足题录："+title)
    cn=bool(re.search("[一-鿿]",title))
    names=[]
    for who in authors[:3]:
        if who.get("literal"):
            names.append(who["literal"].strip())
        else:
            fn=who["family"].strip()
            gn=who.get("given","").strip()
            if re.search("[一-鿿]",fn):
                names.append(fn+gn)
            else:
                initials=" ".join("-".join(e[0].upper() for e in t.split("-") if e.strip("."))
                                  for t in gn.split())
                names.append((fn.upper()+" "+initials).strip())
    if len(authors)>3:
        names.append("等" if cn else "et al")
    prefix=", ".join(names)+". "
    full=row.get("container-title","")
    short=row.get("container-title-short","")
    venue=(short or full) if short_venues else (full or short)
    note=row.get("number","")
    pp=str(row.get("page") or "").replace("--","–")
    kind=row.get("type")
    if kind in {"manuscript","preprint","article"} and ("arXiv" in venue or str(note).startswith("arXiv")):
        ref=f"{title}[EB/OL]. {note or venue}, {year}."
    elif kind=="article-journal":
        vol=str(row.get("volume",""))
        issue=str(row.get("issue",""))
        detail=(", "+vol if vol else "")+(f"({issue})" if issue else "")
        ref=f"{title}[J]. {venue}, {year}{detail}"+(f": {pp}" if pp else "")+"."
    elif kind=="paper-conference":
        ref=f"{title}[C]//{venue}, {year}"+(f": {pp}" if pp else "")+"."
    else:
        ref=f"{title}[EB/OL]. {venue}, {year}."
    if not venue:
        raise ValueError("参考文献缺来源："+title)
    link=("https://doi.org/"+row["DOI"] if row.get("DOI") else row.get("URL",""))
    if link and urlsplit(link).scheme not in ("https","http"):
        raise ValueError("参考文献链接限公开 HTTP(S) 地址")
    return prefix,ref,link


class Review:
    def __init__(self, base, template, refs, options):
        self.base=base.resolve()
        self.source=refs
        self.opts=options
        self.order={}
        self.art=[]
        self.tables=[]
        self.d=Document(str(template))
        body=self.d._element.body
        for elem in list(body):
            if elem.tag!=qn("w:sectPr"):
                body.remove(elem)
        for style in ("RWEnglish","RWNote","RWEquation","RWSeparator","RWCaption"):
            if style not in self.d.styles:
                self.d.styles.add_style(style, WD_STYLE_TYPE.PARAGRAPH).base_style=self.d.styles["Normal"]
        props=self.d.core_properties
        props.author=props.last_modified_by=props.comments=props.subject=props.keywords=""
        section=self.d.sections[-1]
        section.page_height=Mm(297)
        section.page_width=Mm(210)
        section.left_margin=section.right_margin=Mm(19.1)
        section.top_margin=Mm(27.5)
        section.bottom_margin=Mm(22.5)
        section.header_distance=Mm(17.6)
        section.footer_distance=Mm(10)
        section.different_first_page_header_footer=True
        self.full=171.8
        self.cols=1
        self.update(section,1)

    @staticmethod
    def update(section, count):
        props=section._sectPr
        col=set_el(props,"cols",num=count,space=420,equalWidth=1,sep=0)
        for child in list(col):
            col.remove(child)
        grid=props.find(qn("w:docGrid"))
        if grid is not None:
            props.remove(grid)

    def section(self, count):
        if self.cols==count:
            return
        new=self.d.add_section(WD_SECTION.CONTINUOUS)
        new.different_first_page_header_footer=False
        sep=self.d.paragraphs[-1]
        sep.style="RWSeparator"
        para(sep,leading=1)
        sep.paragraph_format.widow_control=False
        self.update(new,count)
        self.cols=count

    def header(self, title):
        s=self.d.sections[0]
        for part in (s.header,s.first_page_header,s.footer,s.first_page_footer):
            for pp in list(part.paragraphs)[1:]:
                pp._p.getparent().remove(pp._p)
            p=part.paragraphs[0]
            p.clear()
        p=para(s.header.paragraphs[0],leading=15,align=Align.CENTER)
        p.style="Header" if "Header" in self.d.styles else "RWNote"
        set_el(set_el(p._p.get_or_add_pPr(),"pBdr"),"bottom",val="single",color="000000",sz=4,space=3)
        runs(p,title,SONG,9)
        for part in (s.footer,s.first_page_footer):
            p=para(part.paragraphs[0],leading=14,align=Align.CENTER)
            p.style="Footer" if "Footer" in self.d.styles else "RWNote"
            r=runs(p,"",SONG,9)
            set_el(r._r,"fldChar",fldCharType="begin")
            ins=OxmlElement("w:instrText")
            ins.set(qn("xml:space"),"preserve");ins.text=" PAGE "
            r._r.append(ins)
            set_el(runs(p,"",SONG,9)._r,"fldChar",fldCharType="end")

    def inline(self, p, text, cn=SONG, size=10.5, bold=False):
        i=0
        for m in citations.MD.finditer(text):
            segment=text[i:m.start()]
            if "[@" in segment:
                raise ValueError("引用键格式有误："+segment[-60:])
            if segment:
                runs(p,segment,cn,size,bold)
            numbers=[]
            for key in re.split(r"\s*;\s*@",m[1]):
                if key not in self.source:
                    raise ValueError("引用键未入库："+key)
                numbers.append(self.order.setdefault(key,len(self.order)+1))
            runs(p,numeric(numbers),SONG,9 if size>=9 else 8,False,True)
            i=m.end()
        if "[@" in text[i:]:
            raise ValueError("未解析的引用："+text[i:i+65])
        if text[i:]:
            runs(p,text[i:],cn,size,bold)

    def opening(self, line):
        if line.startswith("# "):
            t=line[2:].strip()
            if self.d.paragraphs:
                raise ValueError("题名应位于首行")
            self.d.core_properties.title=t
            self.header(t)
            runs(self.p("Title",leading=29,before=3,after=10,align=Align.CENTER,following=True),
                 t,HEI,18)
        elif line.startswith(("摘要　","关键词　","摘要：","关键词：")):
            k="摘要" if line.startswith("摘要") else "关键词"
            p=self.p("RWAbstract",leading=14.5,indent=18,after=4)
            runs(p,("摘　要" if k=="摘要" else k)+"　",HEI,9)
            self.inline(p,line[len(k)+1:].strip(),KAI,9)
        elif line.startswith("English title　"):
            runs(self.p("RWEnglish",leading=21,align=Align.CENTER,before=7,after=6,following=True),
                 line.split("　",1)[1].replace("<br>","\n"),SONG,16,True)
        elif line.startswith(("Abstract　","Keywords　")):
            k,v=line.split("　",1)
            p=self.p("RWEnglish",leading=13.5,indent=18,after=5,align=Align.LEFT if k=="Keywords" else Align.JUSTIFY)
            runs(p,k+"　",SONG,10.5,True)
            runs(p,v,SONG,10.5)
        elif line.startswith("作者　"):
            runs(self.p("RWAuthor",leading=18,after=5,align=Align.CENTER),line[3:],KAI,10.5)
        else:
            return False
        return True

    def p(self,style="Normal",**kwargs):
        return para(self.d.add_paragraph(style=style),**kwargs)

    def heading(self, line):
        major=line.startswith("## ")
        self.section(2)
        title=line.lstrip("# ").strip()
        if title in self.opts.get("new_pages",[]):
            self.d.add_page_break()
        p=self.p("Heading 1" if major else "Heading 2",leading=21 if major else 16,
                 before=8 if major else 5,after=5 if major else 2,
                 align=Align.LEFT,following=True,together=True)
        runs(p,title,HEI,14 if major else 10.5)

    def picture(self,m,has_note=False):
        caption,idx,raw=m.groups()
        if int(idx)!=len(self.art)+1:
            raise ValueError("图号须按顺序连续出现："+caption)
        spec=self.opts.get("figures",{}).get(idx,{})
        col=2 if spec.get("single") else 1
        path=(self.base/raw).resolve()
        if not path.is_relative_to(self.base) or path.suffix.lower() not in (".png",".jpg",".jpeg"):
            raise ValueError("图须为稿件目录内的 PNG 或 JPEG 文件")
        self.section(col)
        mx=self.full if col==1 else 82.0
        mm=float(spec.get("mm",mx))
        if not 10<=mm<=mx:
            raise ValueError("图宽超出版心："+idx)
        pic=self.p("RWCaption",leading=None,before=6,after=1,align=Align.CENTER,following=True,together=True)
        sh=pic.add_run().add_picture(str(path),width=Mm(mm))
        if sh.height>Mm(218):
            raise ValueError("图片高度超出版心："+idx)
        sh._inline.docPr.set("descr",caption)
        pp=self.p("RWCaption",leading=13,align=Align.CENTER,after=2 if has_note else 6,together=True,following=has_note)
        self.inline(pp,caption,SONG,9)
        self.art.append(dict(number=int(idx),file=raw,sha256=sha(path),width_mm=mm))

    def table(self, title, idx, lines, has_note=False):
        if int(idx)!=len(self.tables)+1:
            raise ValueError("表号须连续出现："+title)
        cells=[[x.strip() for x in s.strip("|").split("|")] for s in lines]
        colcount=len(cells[0]) if cells else 0
        if (len(cells)<3 or not 2<=colcount<=12 or any(len(r)!=colcount for r in cells)
            or not all(re.fullmatch(":?-{2,}:?",s) for s in cells[1])):
            raise ValueError("表格缺列、分隔行或数据："+title)
        cells.pop(1)
        spec=self.opts.get("tables",{}).get(idx,{})
        col=2 if spec.get("single") else 1
        self.section(col)
        p=self.p("RWTableCaption",leading=14,align=Align.CENTER,before=6,after=2,following=True,together=True)
        self.inline(p,title,HEI,9)
        weights=spec.get("widths",[1]*colcount)
        if len(weights)!=colcount or any(not isinstance(i,(int,float)) or i<=0 for i in weights):
            raise ValueError("表格列宽比例无效："+title)
        width=self.full if col==1 else 81.6
        widths=[Mm(width*w/sum(weights)) for w in weights]
        table=self.d.add_table(rows=len(cells),cols=colcount)
        table.autofit=False
        table.alignment=WD_TABLE_ALIGNMENT.CENTER
        t=table._tbl.tblPr
        set_el(t,"tblW",w=round(Mm(width).twips),type="dxa")
        set_el(t,"tblLook",firstRow=0,lastRow=0,noHBand=1,noVBand=1,val="0600")
        borders=set_el(t,"tblBorders")
        for k in ("top","left","bottom","right","insideH","insideV"):
            on=k in ("top","bottom")
            set_el(borders,k,val="single" if on else "nil",sz=7 if on else 0,color="000000")
        mar=set_el(t,"tblCellMar")
        for side in ("top","left","bottom","right"):
            set_el(mar,side,w=24 if side in ("top","bottom") else 56,type="dxa")
        for j,size in enumerate(widths):
            table.columns[j].width=size
        for i,vals in enumerate(cells):
            row=table.rows[i]
            props=row._tr.get_or_add_trPr()
            set_el(props,"cantSplit")
            if i==0:
                set_el(props,"tblHeader")
            for j,(cell,label) in enumerate(zip(row.cells,vals)):
                cell.width=widths[j]
                cell.vertical_alignment=WD_CELL_VERTICAL_ALIGNMENT.CENTER
                if i==0:
                    border=set_el(cell._tc.get_or_add_tcPr(),"tcBorders")
                    set_el(border,"bottom",val="single",sz=4,color="000000")
                p=cell.paragraphs[0]
                p.style="RWTableText"
                centered=(not i or j in spec.get("center",[]))
                para(p,leading=float(spec.get("leading",10.75)),align=Align.CENTER if centered else Align.LEFT,
                     following=(i==0 or (i<len(cells)-1 and spec.get("together",False)) or (has_note and i==len(cells)-1)),together=True)
                self.inline(p,label.replace("<br>","\n"),SONG,7.5,i==0)
        self.tables.append({"number":int(idx),"rows":len(cells)-1,"columns":colcount})

    def bibliography(self):
        self.section(2)
        runs(self.p("RWReferenceHeading",leading=17,before=9,after=5,align=Align.CENTER,following=True),
             "参 考 文 献",HEI,10.5)
        for key,number in self.order.items():
            author,ref,link=entry(self.source[key],self.opts.get("short_venues",False))
            if self.opts.get("show_doi") and self.source[key].get("DOI"):
                ref+=" DOI: "+self.source[key]["DOI"]
            p=self.p("RWReferences",leading=float(self.opts.get("reference_leading",11.75)),indent=-23,
                     after=float(self.opts.get("reference_gap",1.25)),align=Align.LEFT,together=True)
            p.paragraph_format.left_indent=Pt(23)
            p.paragraph_format.tab_stops.add_tab_stop(Pt(23))
            set_el(p._p.get_or_add_pPr(),"suppressAutoHyphens")
            runs(p,f"[{number}]\t"+author,SONG,9)
            r=runs(p,ref,SONG,9)
            if link:
                h=OxmlElement("w:hyperlink")
                h.set(qn("r:id"),p.part.relate_to(link,RT.HYPERLINK,is_external=True))
                h.set(qn("w:tooltip"),link[:240])
                h.append(r._r)
                p._p.append(h)

    def equation(self, text):
        """Native editable Word math for flat expressions with optional grouped scripts."""
        label=re.search(r"\s+\((\d+[a-z]?)\)$",text)
        if label:
            text=text[:label.start()]
        p=self.p("RWEquation",leading=22,before=2,after=2,align=Align.LEFT,together=True)
        p.paragraph_format.tab_stops.add_tab_stop(Mm(41.1),WD_TAB_ALIGNMENT.CENTER)
        p.paragraph_format.tab_stops.add_tab_stop(Mm(82.1),WD_TAB_ALIGNMENT.RIGHT)
        runs(p,"\t",SONG,10)
        if "[@" in text:
            raise ValueError("请将公式来源放在公式前后的正文中")
        eq=OxmlElement("m:oMath")
        def term(value):
            r=OxmlElement("m:r")
            rp=OxmlElement("m:rPr")
            style=OxmlElement("m:sty")
            style.set(qn("m:val"),"i" if re.fullmatch(r"[a-zA-Zα-ω]",value) else "p")
            rp.append(style)
            r.append(rp)
            wp=OxmlElement("w:rPr")
            set_el(wp,"rFonts",ascii="Cambria Math",hAnsi="Cambria Math")
            set_el(wp,"sz",val=20)
            set_el(wp,"color",val="000000")
            r.append(wp)
            t=OxmlElement("m:t")
            t.set(qn("xml:space"),"preserve")
            t.text=value
            r.append(t)
            return r
        pos=0
        while pos<len(text):
            tok=re.match(r"([A-Za-z]+|\d+(?:\.\d+)?|[^{}_^])(?:([_^])\{([^{}]*)\})?",text[pos:])
            if not tok or tok.group(2) and not tok.group(3):
                raise ValueError("公式仅支持平面表达式和单层 _{下标} 或 ^{上标}")
            atom,op,sub=tok.groups()
            if op:
                lower=op=="_"
                outer=OxmlElement("m:sSub" if lower else "m:sSup")
                base=OxmlElement("m:e")
                scr=OxmlElement("m:sub" if lower else "m:sup")
                base.append(term(atom));scr.append(term(sub))
                outer.append(base);outer.append(scr)
                eq.append(outer)
            else:
                eq.append(term(atom))
            pos+=len(tok[0])
        p._p.append(eq)
        if label:
            runs(p,"\t("+label[1]+")",SONG,10)

    def parse(self, text):
        lines=[s.strip() for s in text.splitlines() if s.strip()]
        if not lines or not lines[0].startswith("# "):
            raise ValueError("首行需为 # 题名")
        start=True
        expected_note=None
        i=0
        while i<len(lines):
            s=lines[i]
            i+=1
            if start and self.opening(s):
                continue
            start=False
            if s.startswith(("图注　","表注　")) and expected_note!=s[:2]:
                raise ValueError("图注或表注需要紧跟对应的图或表")
            expected_note=None
            if s.startswith(("## ","### ")):
                if re.fullmatch(r"#+\s*(参\s*考\s*文\s*献|references)",s,re.I):
                    raise ValueError("参考文献由键自动生成，请移除手写文献表")
                self.heading(s)
            elif m:=FIG.fullmatch(s):
                expected_note="图注"
                self.picture(m,i<len(lines) and lines[i].startswith("图注　"))
            elif (m:=TAB.fullmatch(s)) and i<len(lines) and lines[i].startswith("|"):
                j=i
                while i<len(lines) and lines[i].startswith("|"):
                    i+=1
                expected_note="表注"
                self.table(s,m[1],lines[j:i],i<len(lines) and lines[i].startswith("表注　"))
            elif s.startswith(("图注　","表注　")):
                self.inline(self.p("RWNote",leading=12,after=4,align=Align.LEFT,together=True),"注　"+s[3:],SONG,8)
            elif s.startswith(("!","|","#")):
                raise ValueError("未识别的图表或标题："+s[:60])
            else:
                self.section(2)
                if s.startswith("公式　"):
                    self.equation(s[3:])
                else:
                    self.inline(self.p(indent=21,leading=float(self.opts.get("leading",15.75))),s)
        if not self.order:
            raise ValueError("综述主稿缺少可解析的引文")
        self.bibliography()


def compose(args, template):
    if args.out.suffix.lower()!=".docx" or args.file.suffix.lower()!=".md":
        raise ValueError("仅接受 Markdown 输入与 Word 输出")
    if args.out.resolve() in {x.resolve() for x in (template,args.refs,args.file,args.options) if x}:
        raise ValueError("成稿必须另存")
    refuse_existing(args.out,args.force)
    opts=db.load(args.options) if args.options else {}
    refdata=records(args.refs)
    book=Review(args.file.parent,template,refdata,opts)
    book.parse(db.read(args.file))
    args.out.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=args.out.parent) as d:
        out=Path(d)/"paper.docx"
        book.d.save(out)
        out.replace(args.out)
    return dict(output=args.out.name,output_sha256=sha(args.out),template_sha256=sha(template),
                library_sha256=sha(args.refs),options_sha256=sha(args.options) if args.options else None,
                references=len(book.order),order=book.order,unused=sorted(set(refdata)-set(book.order)),
                figures=book.art,tables=book.tables,scope="双栏通用中文综述，按首次引文排序。另需核查检索范围、语义支持和 PDF 分页。")
