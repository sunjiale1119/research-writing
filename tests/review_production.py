"""Portable smoke test of the standalone journal renderer; no personal skills or network."""
from importlib.util import find_spec
from pathlib import Path
import json, os, sys, subprocess, tempfile

os.environ['RESEARCH_WRITING_AUTO_UPDATE']='0'
from zipfile import ZipFile
from xml.etree import ElementTree as ET

root=Path(sys.argv[1] if len(sys.argv)>1 else Path(__file__).parents[1]).resolve()


def call(*args, ok=True):
    c=subprocess.run([sys.executable,"-B","-X","utf8",str(root/"scripts/dispatch.py"),"review",*map(str,args)],
                     cwd=root,capture_output=True,encoding="utf-8")
    assert (c.returncode==0) == ok,(c.returncode,c.stderr,c.stdout[:150])
    return json.loads(c.stdout) if ok else c.stderr


def dump(path, data):
    path.write_text(json.dumps(data,ensure_ascii=False),encoding="utf-8")
    return path


assert "production_guide" in (root/"scripts/scheduling.py").read_text("utf8")
if all(find_spec(x) is not None for x in ("PIL","docx","pymupdf")):
    import pymupdf
    sys.path.insert(0,str(root/"scripts"))
    import review_graphics as graphics
    with tempfile.TemporaryDirectory() as temp:
        d=Path(temp)
        pdf=pymupdf.open()
        p=pdf.new_page()
        p.insert_text((72,70),"Introduction\nReferences\n[1] Paper")
        pdf.save(d/"x.pdf")
        pdf.close()
        result=call("profile",d/"x.pdf","--pages",d/"pages")
        assert result["pages"]==1 and result["last_reference_label"]==1
        assert (d/"pages"/"p01.png").is_file()
        call("profile",d/"x.pdf","--pages",d/"pages",ok=False)
        # This fixture contains no Chinese glyphs. A Latin test font can stand in on minimal CI images.
        try:
            en=graphics.fontpath(None,False)
        except ValueError:
            print("SKIP graphic smoke test: no local font")
            sys.exit(0)
        values=dict(id="f",type="rows",title="Example",source="Fixture",rows=[["A","B","C"]])
        curves=dict(values,id="trend",type="curves",basis="source tab 1",series=["S1","S2"],
                    unit="%",axis="x",limits=[0,90],x=[0,1],panels=[["P1",[60,55],[65,70]]])
        alloc=dict(values,id="bins",type="allocation",basis="source tab 2",categories=["Old","New"],capacity=[5,6],
                   amount=3,unit="%",part="Yes",other="No",legend="Examples",cases=[["A",1,2],["B",3,0]])
        more=[dict(values,id="tree",type="taxonomy",root="Root",groups=[["A",[["a",["b"]]]],["B",[["c",["d"]]]]]),
              curves,alloc,
              dict(values,id="mean",type="intervals",basis="source tab 3",labels=["A","B"],
                   panels=[dict(limits=[-10,10],values=[-3,4],unit="pp",decimals=1,signed=True)]),
              dict(values,id="mix",type="distribution",basis="source tab 4",series=list("abc"),unit="%",rows=[["S",40,50,10]]),
              dict(values,id="merge",type="fusion",rows=[["A","B","C","D","E","F"]])]
        g=dump(d/"plot.json",{"figures":[values,*more]})
        cmd=["figures",g,"--out",d/"figs","--font-en",en,"--font-zh",en]
        proofs=d/"preview"
        item=call(*cmd,"--proofs",proofs)
        assert len(item["figures"])==7
        for key in item["figures"]:
            assert (proofs/(key+".png")).is_file() and (d/"figs"/(key+".svg")).is_file()
        call(*cmd,"--force","--proofs",d/"figs",ok=False)
        call(*cmd,"--force","--trace",g,ok=False)
        first=(d/"figs/f.png").read_bytes()
        for dataset in ([],[values,dict(values,id="F")]):
            dump(g,{"figures":dataset})
            call(*cmd,"--force",ok=False)
        assert item["figures"]["f"]["size"][0]>2400
        assert ET.parse(d/"figs/f.svg").getroot().tag.endswith('svg')
        call(*cmd,ok=False)
        for bad in [dict(curves,panels=[]),dict(curves,x=[1,1]),dict(curves,panels=[["P",[5],[5,6]]]),
                    dict(alloc,cases=[["A",1,1]]),dict(alloc,cases=[["A",-1,4]]),
                    dict(values,type="fusion",rows=[["a","b"]]),dict(values,rows=[]),
                    dict(values,type="taxonomy",groups=[["only",[]]]),
                    dict(values,type="intervals",panels=[dict(unit="%",values=[1],limits=[-2,2],decimals=99)],labels=["x"],basis="p1"),
                    dict(values,id="../x"),dict(values,rows=[["a"]]),dict(values,source=""),
                    dict(values,rows=[["A"*200,"B"]]),
                    dict(values,type="intervals",basis="Example",labels=["x"],panels=[{"limits":[7,9],"unit":"u","values":[8]}]),
                    dict(values,type="distribution",basis="test",series=list("abc"),unit="%",rows=[["X",50,40,30]])]:
            dump(g,{"figures":[bad]})
            call(*cmd,"--force",ok=False)
        assert (d/"figs/f.png").read_bytes()==first
        line="# 回顾\n摘要　文字\n## 1　缘起\n第一项[@b]。\n公式　q_{1}=a^{2}  (1)\n![图1　示例](figs/f.png)\n图注　说明。\n表1　对照\n|名称|数据|\n|---|---|\n|来源[@a]|文献|\n表注　数据。\n## 2　结语\n复核[@b]。"
        md=d/"p.md"
        md.write_text(line,encoding="utf8")
        refs=dump(d/"refs.json",[dict(id=k,author=[dict(literal="甲")],title=k,issued={"date-parts":[[2020]]},
                          type="paper-conference",**{"container-title":"Test","URL":"https://example.org/"+k}) for k in "abc"])
        doc=d/"out.docx"
        cmd=["compose",md,"--refs",refs,"--out",doc]
        info=call(*cmd)
        assert info["order"]=={"b":1,"a":2} and info["unused"]==["c"]
        with ZipFile(doc) as z:
            xml=z.read("word/document.xml").decode()
            assert all(x in xml for x in ("w:tbl","w:num=\"2\"","superscript","[1]","[2]","w:hyperlink"))
            assert "[@" not in xml
            assert all(t in xml for t in ("m:oMath","m:sSub","m:sSup","RWNote","w:keepNext"))
        call("compare",d/"x.pdf","--reference",d/"x.pdf",ok=False)
        (d/"duplicate.pdf").write_bytes((d/"x.pdf").read_bytes())
        call("compare",d/"x.pdf","--reference",d/"duplicate.pdf",ok=False)
        new=pymupdf.open()
        samplepage=new.new_page()
        samplepage.insert_text((75,100),"Introduction\nReferences\n[1] First\n[2] Second")
        new.save(d/"y.pdf")
        new.close()
        cmp=["compare",d/"y.pdf","--reference",d/"x.pdf"]
        diff=call(*cmp,"--trace",d/"compare.json")
        assert diff["status"]=="ok" and diff["differences"]["references"]==1
        call(*cmp,"--trace",d/"compare.json",ok=False)
        diff=call(*cmp,"--docx",doc)
        assert diff["status"]=="needs-inspection" and diff["word"]["equations"]==1
        assert len(diff["word"]["caption_note_pairs"])==2
        assert any("题注分离" in s for s in diff["warnings"])
        # Numbers in source notes and references to an upstream table do not introduce our table.
        note=md.with_name("upstream.md")
        noise=line.replace("第一项[@b]。","第一项[@b]。原研究表1、表2为出处。\n图1显示主要结果。").replace("图注　说明。","图注　据原表1。")
        note.write_text(noise,encoding="utf8")
        report=call(*cmp,"--docx",doc,"--source",note)
        loc=report["source"]["locations"]
        assert loc["表1"]["mention_line"] is None and loc["图1"]["mention_line"]==5
        assert any("表1 未定位" in t for t in report["warnings"])
        note.write_text(noise.replace("表1　对照","本文表1给出结果。\n表1　对照"),encoding="utf8")
        report=call(*cmp,"--docx",doc,"--source",note)
        assert report["source"]["locations"]["表1"]["paragraphs_between"]==0
        for old,new in [("图注　","表注　"),("q_{1}","q_{i_{1}}"),("@a","@unknown"),("figs/f","../escape"),("图1","图3"),("表1","表3")]:
            md.write_text(line.replace(old,new),encoding="utf8")
            call(*cmd,"--force",ok=False)
        print("Standalone review tools passed")
else:
    print("Optional rendering dependencies not installed; dispatch text checks only")
