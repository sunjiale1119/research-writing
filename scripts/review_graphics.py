"""Print figures for reviews. One display list drives SVG (live text) and high-DPI PNG."""
from __future__ import annotations
import functools
import math
import os
import re
from pathlib import Path
from xml.etree import ElementTree as ET

import library as db
from review import sha, refuse_existing

WIDTH, S = 1080, 3
INK, RULE, GRID = "#231F20", "#3B598E", "#ABB3BE"
BLUE, PEACH, OCHRE, PALE, WHITE = "#CDDAED", "#F2C0A7", "#F7DA97", "#EDEDEE", "#FFFFFF"
SERIES = ("#294B7C", "#883710", "#141414", "#265C4F")


def number(value):
    if isinstance(value, bool) or not isinstance(value, (float, int)) or not math.isfinite(value):
        raise ValueError("图表只接受已核实的有限数值，不得将缺失值补零")
    return float(value)


def fontpath(explicit, zh):
    if explicit:
        choices = [Path(explicit)]
    else:
        fonts = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"
        choices = ([fonts / "simsun.ttc", Path("/System/Library/Fonts/Supplemental/Songti.ttc"),
                    Path("/usr/share/fonts/opentype/noto/NotoSerifCJK-Regular.ttc")] if zh else
                   [fonts / "times.ttf", Path("/System/Library/Fonts/Supplemental/Times New Roman.ttf"),
                    Path("/usr/share/fonts/truetype/liberation2/LiberationSerif-Regular.ttf"),
                    Path("/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf")])
    for file in choices:
        if file.is_file():
            return str(file)
    raise ValueError("未找到可用字体，请显式传入 --font-zh 或 --font-en")


class Canvas:
    def __init__(self, title, h, fonts):
        from PIL import Image, ImageDraw
        if not 80 <= h <= 1400:
            raise ValueError("图幅过长，请按研究问题拆图")
        self.h = h
        self.im = Image.new("RGB", (S * WIDTH, S * h), WHITE)
        self.pen = ImageDraw.Draw(self.im)
        self.svg = ET.Element("svg", {"xmlns": "http://www.w3.org/2000/svg",
                             "width": str(WIDTH), "height": str(h), "viewBox": f"0 0 {WIDTH} {h}"})
        ET.SubElement(self.svg, "title").text = title
        self.element("rect", x=0, y=0, width=WIDTH, height=h, fill=WHITE)
        self.fonts = fonts

    def element(self, key, **args):
        attrs = {k.replace("_", "-"): str(round(v, 3) if isinstance(v, float) else v)
                 for k,v in args.items() if v is not None}
        return ET.SubElement(self.svg, key, attrs)

    @staticmethod
    @functools.lru_cache(maxsize=120)
    def font(path, size):
        from PIL import ImageFont
        return ImageFont.truetype(path, round(size * S))

    def text(self, x, y, text, size=20, maxw=WIDTH, align="middle", ink=INK):
        lines = str(text).splitlines()
        for j, line in enumerate(lines):
            zh = bool(re.search("[\u3000-\u9fff\uff00-\uffef]", line))
            font = self.font(self.fonts[int(zh)],size)
            width = self.pen.textlength(line, font=font) / S
            start = x - {"start":0, "middle":0.5, "end":1}[align] * width
            yy = y + (j - (len(lines)-1)/2) * size * 1.23
            if width > maxw+1 or start < -1 or start+width > WIDTH+1 or not size/2 <= yy <= self.h-size/2:
                raise ValueError(f"文字超出图幅，需缩短或换行：{line}（{width:.1f}/{maxw:.1f}）")
            l,t,r,b = self.pen.textbbox((0,0), line, font=font)
            self.pen.text((round(start*S),round(yy*S-(b+t)/2)), line, font=font, fill=ink)
            fam = font.getname()[0] + (", SimSun, serif" if zh else ", Times New Roman, serif")
            self.element("text", x=x, y=yy, text_anchor=align, font_family=fam,
                         font_size=size, fill=ink, dominant_baseline="central").text=line

    def rect(self, x, y, w, h, fill, line=RULE, r=0):
        if not (0 <= x <= x+w <= WIDTH+0.01 and 0 <= y <= y+h <= self.h):
            raise ValueError("图元越界")
        pts = tuple(round(i*S) for i in (x,y,x+w,y+h))
        self.pen.rounded_rectangle(pts, round(r*S), fill=fill, outline=line, width=S)
        self.element("rect", x=x,y=y,width=w,height=h,rx=r,fill=fill,stroke=line or "none",stroke_width=1.1)

    def box(self,x,y,w,h,text,fill,sz=20,r=5):
        if len(str(text).splitlines())*sz*1.2 > h+1:
            raise ValueError(f"节点高度不足：{text}")
        self.rect(x,y,w,h,fill,r=r)
        self.text(x+w/2,y+h/2,text,sz,w-8)

    def line(self, x, y, a, b, color=INK, width=1.25, dash=False, arrow=False):
        length = math.hypot(a-x,b-y)
        if not length:
            return
        ux,uy = (a-x)/length,(b-y)/length
        self.element("line",x1=x,y1=y,x2=a,y2=b,stroke=color,stroke_width=width,
                     stroke_dasharray="7 5" if dash else None)
        for lo in range(0,math.ceil(length),12 if dash else math.ceil(length)):
            hi = min(length,lo+7) if dash else length
            self.pen.line([((x+ux*i)*S,(y+uy*i)*S) for i in (lo,hi)],fill=color,width=round(width*S))
        if arrow:
            pts = [(a,b),(a-ux*9-uy*3.2,b-uy*9+ux*3.2),(a-ux*9+uy*3.2,b-uy*9-ux*3.2)]
            self.element("polygon",points=" ".join(f"{u},{v}" for u,v in pts),fill=color)
            self.pen.polygon([(u*S,v*S) for u,v in pts],fill=color)

    def marker(self,x,y,index):
        c = SERIES[index]
        if index%2:
            self.rect(x-5,y-5,10,10,WHITE,c)
        else:
            self.pen.ellipse(((x-4.8)*S,(y-4.8)*S,(x+4.8)*S,(y+4.8)*S),fill=c)
            self.element("circle",cx=x,cy=y,r=4.8,fill=c)

    def key(self,names,y,swatch=False):
        spacing=min(320,1040/len(names))
        for i,name in enumerate(names):
            x=WIDTH/2 + (i-len(names)/2)*spacing+24
            if swatch:
                self.rect(x,y-9,36,18,(BLUE,OCHRE,PEACH)[i])
            else:
                self.line(x,y,x+42,y,SERIES[i],2.1,i%2)
                self.marker(x+21,y,i)
            self.text(x+56,y,name,20,spacing-65,"start")


def taxonomy(c,v):
    groups=v["groups"]
    span=(WIDTH-14)/len(groups)
    c.box(364,8,352,48,v["root"],BLUE,23)
    for i,(heading,children) in enumerate(groups):
        mid=7+span*(i+.5)
        c.line(540,56,mid,103,arrow=True)
        c.box(mid-span*.36,104,span*.72,44,heading,PEACH,21)
        gap=span/len(children)
        for j,(label,leaves) in enumerate(children):
            m=7+i*span+(j+.5)*gap
            c.line(mid,148,m,197,arrow=True)
            c.box(m-gap/2+7,198,gap-14,44,label,OCHRE,18)
            for row,leaf in enumerate(leaves):
                c.box(m-gap/2+4,254+row*46,gap-8,39,leaf,PALE,17,0)


def rows(c,v):
    rows=v["rows"]
    n=len(rows[0])
    gap=32
    if not 2 <= n <= 6 or any(len(r)!=n for r in rows):
        raise ValueError("机制图的各行须有相同的 2 到 6 列")
    weights=v.get("widths",[1]*n)
    if len(weights)!=n or any(number(a)<=0 for a in weights):
        raise ValueError("图形列宽须为正且与列数一致")
    widths=[(WIDTH-16-(n-1)*gap)*a/sum(weights) for a in weights]
    for i,row in enumerate(rows):
        x=8
        y=10+i*90
        for j,(cell,width) in enumerate(zip(row,widths)):
            txt = cell if isinstance(cell,str) else cell["label"]
            role = min(j,3) if isinstance(cell,str) else cell.get("role",min(j,3))
            if type(role) is not int or role not in range(5):
                raise ValueError("机制图的颜色编号应在 0 至 4 之间")
            size = 20 if isinstance(cell,str) else cell.get("size",20)
            if i and v.get("align")=="columns":
                c.line(x+width/2,y-19,x+width/2,y-1,RULE,1.1,True)
            if j and j>=v.get("arrows_from",1) and (i==0 or v.get("align")!="columns"):
                c.line(x-gap+2,y+35,x-2,y+35,arrow=True)
            c.box(x,y,width,70,txt,(BLUE,PEACH,OCHRE,PALE,WHITE)[role],size)
            x+=width+gap


def curves(c,v):
    xs=[number(i) for i in v["x"]]
    if len(xs)<2 or xs!=sorted(set(xs)):
        raise ValueError("横坐标需严格递增")
    ymin,ymax=map(number,v["limits"])
    if ymin>=ymax:
        raise ValueError("纵坐标范围无效")
    if not v["panels"] or not 1<=len(v["series"])<=2:
        raise ValueError("曲线图需要分面和一至两个系列")
    c.key(v["series"],24)
    c.text(16,24,v["unit"],19,190,"start")
    for i,(name,*series) in enumerate(v["panels"]):
        x=61+356*(i%3)
        y=82+231*(i//3)
        if not 1 <= len(series)==len(v["series"]) <= 2:
            raise ValueError("曲线分面支持一到两个序列")
        c.text(x+132,y-25,name,20,293)
        for k in range(4):
            yy=y+50*k
            c.line(x,yy,x+269,yy,GRID,0.85)
            c.text(x-8,yy,f"{ymax-(ymax-ymin)*k/3:g}",17,45,"end")
        c.line(x,y,x,y+150)
        c.line(x,y+150,x+269,y+150)
        for j,vals in enumerate(series):
            if len(vals)!=len(xs):
                raise ValueError("请明确处理缺失点，不可跨越缺失值连线")
            points=[]
            for xx,t in zip(xs,vals):
                if not ymin<=number(t)<=ymax:
                    raise ValueError(f"超出纵轴范围：{t}")
                px=x+269*(xx-xs[0])/(xs[-1]-xs[0])
                py=y+150*(ymax-t)/(ymax-ymin)
                if not j:
                    c.text(px,y+169,f"{xx:g}",17,60)
                if points:
                    c.line(*points[-1],px,py,SERIES[j],2.3,j%2)
                points.append((px,py))
            for px,py in points:
                c.marker(px,py,j)
    c.text(WIDTH/2,c.h-16,v["axis"],20)


def distribution(c,v):
    if len(v["series"]) != 3:
        raise ValueError("构成图要求三个互斥类别")
    c.key(v["series"],24,True)
    left=276
    for i,(label,*data) in enumerate(v["rows"]):
        total=sum(map(number,data))
        if len(data)!=3 or min(data)<0 or abs(total-100)>.16:
            raise ValueError(f"{label} 的分类比例缺失或合计异常")
        y=54+42*i
        c.text(left-14,y+16,label,19,left-20,"end")
        x=left
        for j,val in enumerate(data):
            width=778*val/total
            if width:
                c.rect(x,y,width,32,(BLUE,OCHRE,PEACH)[j])
                if width>50:
                    c.text(x+width/2,y+16,f"{val:.1f}",18,width)
            x+=width
    base=c.h-45
    for tick in range(0,101,20):
        x=left+778*tick/100
        c.line(x,base,x,base+5)
        c.text(x,base+22,str(tick),18,52)
    c.line(left,base,left+778,base)
    c.text(left-14,base+16,v["unit"],19,left-20,"end")

def intervals(c,v):
    """Aligned numeric panels with independent units and axes. Points are printed exactly."""
    panels=v["panels"]
    if not 1 <= len(panels) <= 2:
        raise ValueError("点图区分一到两个独立量纲")
    labels=v["labels"]
    if not labels or len(set(labels))!=len(labels):
        raise ValueError("每一行需要唯一标签")
    left=228
    for i,name in enumerate(labels):
        c.text(left-14,79+38*i,name,19,left-22,"end")
    for j,panel in enumerate(panels):
        span=(WIDTH-left)/len(panels)
        x=left+j*span+22
        width=span-77
        lo,hi=map(number,panel["limits"])
        if not lo <= 0 <= hi or lo==hi:
            raise ValueError("差值图须显示零点")
        c.text(x+width/2,21,panel["unit"],20,span-25)
        data=panel["values"]
        if len(data)!=len(labels):
            raise ValueError("数据行数与标签不符")
        def at(val):
            return x+width*(val-lo)/(hi-lo)
        for tick in sorted(set([lo,hi,0]+list(map(number,panel.get("ticks",[]))))):
            if not lo<=tick<=hi:
                raise ValueError("轴标越界")
            t=at(tick)
            c.line(t,57,t,c.h-6,INK if tick==0 else GRID,1.3 if tick==0 else .8)
            c.text(t,45,f"{tick:g}",17,75)
        decimals=panel.get("decimals",1)
        if type(decimals) is not int or decimals not in range(7):
            raise ValueError("小数位数应为 0 至 6 的整数")
        for i,vv in enumerate(data):
            if not lo<=number(vv)<=hi:
                raise ValueError(f"数据超出横轴：{vv}")
            y=79+38*i
            pos=at(vv)
            color=SERIES[int(vv<0)]
            if vv:
                c.line(at(0),y,pos,y,color,2)
            c.marker(pos,y,int(vv<0))
            txt=f"{vv:.{decimals}f}"
            if vv>0 and panel.get("signed"):
                txt="+"+txt
            # Label on the side away from zero, not across the quantitative line.
            margin = c.pen.textlength(txt,font=c.font(c.fonts[0],18))/S
            if margin>67:
                raise ValueError("数据标签过长，请换算单位或减少无意义的小数")
            if vv<0:
                if pos-x < margin+11:
                    raise ValueError("负值标签靠近左边界，请降低下限以留出数字空间")
                c.rect(pos-margin-12,y-10,margin+4,20,WHITE,None)
                c.text(pos-10,y,txt,18,68,"end")
            else:
                if width-(pos-x)+40 < margin+10:
                    raise ValueError("标签空间不足，请提高点图上限")
                c.rect(pos+8,y-10,margin+4,20,WHITE,None)
                c.text(pos+10,y,txt,18,68,"start")
        for k in v.get("groups_after",[]):
            if not 1<=k<len(labels):
                raise ValueError("分组行标不在范围内")
            c.line(8 if j==0 else x-7,60+38*k,x+width+10,60+38*k,GRID,.8,True)


def allocation(c,v):
    """Compare feasible allocations of a fixed amount across categories of fixed capacity."""
    labels=v["categories"]
    caps=list(map(number,v["capacity"]))
    cases=v["cases"]
    if (not 2<=len(caps)<=4 or len(caps)!=len(labels) or len(set(labels))!=len(caps)
            or min(caps)<=0 or not 1<=len(cases)<=6):
        raise ValueError("分配图须有二至四项正容量和一至六组数据")
    total=number(v["amount"])
    if not 0<=total<=sum(caps)+1e-7:
        raise ValueError("总分配量超出容量")
    left=248
    gap=802/len(caps)
    width=gap-28
    scale=width/max(caps)
    c.text(left-26,25,v["unit"],20,left-32,"end")
    for j,(name,cap) in enumerate(zip(labels,caps)):
        x=left+gap*j
        c.box(x,4,width,42,f"{name}  {cap:g}",BLUE,19)
    for i,(name,*vals) in enumerate(cases):
        if len(vals)!=len(caps) or abs(sum(map(number,vals))-total)>1e-6:
            raise ValueError("各方案的分配总量须相同，须提供未舍入值")
        y=63+i*73
        c.text(left-26,y+16,name,19,left-30,"end")
        for j,(count,cap) in enumerate(zip(vals,caps)):
            if not 0<=count<=cap:
                raise ValueError("单项分配超出容量")
            x=left+gap*j
            c.rect(x,y,cap*scale,32,PALE)
            if count:
                c.rect(x,y,count*scale,32,PEACH)
            c.text(x+width/2,y+49,f"{v['part']} {count:g}　{v['other']} {cap-count:g}",18,width)
    c.text(532,c.h-14,v['legend'],18,1046)


def fusion(c,v):
    """Each comparison joins two independent, explicitly named inputs at one operator."""
    for i,(name,first,second,op,out,what) in enumerate(v["rows"]):
        y=i*150+6
        if i:c.line(5,y-6,1075,y-6,GRID,1,True)
        c.box(8,y+38,141,62,name,PALE,20)
        for j,t in enumerate([first,second]):
            yy=y+7+j*70
            c.box(174,yy,236,54,t,(BLUE,PEACH)[j],19)
            c.line(410,yy+27,434,yy+27)
            c.line(434,yy+27,434,y+69)
        c.line(434,y+69,462,y+69,arrow=True)
        c.box(463,y+36,200,66,op,OCHRE,20)
        c.line(663,y+69,697,y+69,arrow=True)
        c.box(698,y+36,192,66,out,WHITE,19)
        c.box(916,y+34,156,70,what,PALE,18)


def height(v):
    kind=v["type"]
    if kind=="allocation":
        return 95+73*len(v["cases"])
    if kind=="fusion":
        return 150*len(v["rows"])
    if kind=="taxonomy":
        g=v["groups"]
        if not 2<=len(g)<=5 or any(not 1<=len(b)<=3 for _,b in g):
            raise ValueError("分类图需要二到五组，每组一到三个子类")
        n=max(len(ls) for _,branches in g for _,ls in branches)
        return 254+n*46
    if kind=="curves":
        return 86+231*math.ceil(len(v["panels"])/3)
    if kind=="intervals":
        return 67+38*len(v["labels"])
    if kind in ("distribution","rows"):
        return 96+42*len(v["rows"]) if kind=="distribution" else 90*len(v["rows"])
    raise ValueError(f"未知图型：{kind}")


def render(args):
    fonts=(fontpath(args.font_en,False),fontpath(args.font_zh,True))
    drawing=db.load(args.file)
    reports={}
    plotters={"rows":rows, "taxonomy":taxonomy, "curves":curves,
              "distribution":distribution, "intervals":intervals,
              "fusion":fusion, "allocation":allocation}
    if not isinstance(drawing,dict) or not isinstance(drawing.get("figures"),list) or not drawing["figures"]:
        raise ValueError("图形清单为空")
    planned={}
    proofs=getattr(args,"proofs",None)
    if proofs and proofs.resolve()==args.out.resolve():
        raise ValueError("校样与原图须分目录保存")
    for spec in drawing["figures"]:
        key=spec["id"]
        if not re.fullmatch("[A-Za-z][A-Za-z0-9_-]{0,55}",key) or key.lower() in planned:
            raise ValueError(f"图形标识符重名或格式错误：{key}")
        if not spec.get("title") or not spec.get("source"):
            raise ValueError(f"{key} 缺图名或来源")
        kind=spec["type"]
        for field in ("rows","labels","panels","series","groups","cases","categories"):
            if field in spec and (not isinstance(spec[field],list) or not spec[field]):
                raise ValueError(f"{key} 的 {field} 需要非空列表")
        if kind=="fusion" and any(len(row)!=6 for row in spec["rows"]):
            raise ValueError("融合图每行提供名称、两个输入、运算、输出、比较维度共六项")
        if kind in {"intervals","curves","distribution","allocation"} and not spec.get("basis"):
            raise ValueError(f"{key} 需给出原始数据位置与计算口径")
        for ext in (".svg",".png"):
            refuse_existing(args.out/(key+ext),args.force)
        if proofs:
            refuse_existing(proofs/(key+".png"),args.force)
        planned[key.lower()]=spec
    import tempfile
    args.out.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=args.out) as tmp:
        for v in planned.values():
            key=v["id"]
            c=Canvas(v["title"],height(v),fonts)
            plotters[v["type"]](c,v)
            svg,png=(Path(tmp)/(key+ext) for ext in (".svg",".png"))
            ET.ElementTree(c.svg).write(svg,encoding="utf-8",xml_declaration=True)
            c.im.save(png,dpi=(480,480))
            reports[key]=dict(title=v["title"],type=v["type"],source=v["source"],
                              basis=v.get("basis"),size=c.im.size,png_sha256=sha(png),svg_sha256=sha(svg))
        if proofs:
            from PIL import Image
            proofs.mkdir(parents=True,exist_ok=True)
            for key in reports:
                with Image.open(Path(tmp)/(key+".png")) as img:
                    img.thumbnail((810,1130),Image.Resampling.LANCZOS)
                    img.save(proofs/(key+".png"))
        for f in Path(tmp).iterdir():
            f.replace(args.out/f.name)
    return dict(fonts=[Path(i).name for i in fonts],figures=reports,
                scope="原图和数值图同源导出，未自动判断论文间可比性。小于标签宽度的构成比例见源数据。")
