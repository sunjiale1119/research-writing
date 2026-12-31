"""Deterministic comparison of claims. Surface signals are triage, not semantic proof."""
from __future__ import annotations
from collections import Counter,defaultdict
from dataclasses import dataclass
import re
import unicodedata

NUMBER = re.compile(r"(?<![\w.])[-+−]?(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?(?:[eE][-+]?\d+)?(?!\d)|(?<=[\u3400-\u9fff])[-+−]?(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?")
UNITS = {
 "percentage_points":r"percentage\s+points?\b|个?百分点",
 "percent":r"%|percent(?:age)?\b",
 "full_text":r"full[- ]?text(?:s| articles?| papers?| documents?)?\b|(?:篇|份)?(?:论文)?全文",
 "abstract":r"(?:article |paper |scientific |journal |research )?abstracts?\b|(?:篇|份|条)?(?:论文|文章|文献)?摘要",
 "journal":r"(?:scientific |scholarly |academic |distinct )?journals?\b|(?:本|种|份|个)?期刊",
 "article":r"(?:research |scientific )?(?:articles?|papers?|publications?|studies|documents?|reports?)\b|(?:篇|份|项)?(?:研究|论文|文献|文章)",
 "participant":r"(?:participants?|subjects?|volunteers?|people|individuals?)\b|(?:名|位|人|例)?(?:受试者|参与者|志愿者)",
 "patient":r"patients?\b|(?:名|位|例)?患者",
 "sample":r"(?:samples?|specimens?)\b|(?:个|组|份)?样本",
 "record":r"(?:records?|entries|observations?)\b|(?:条|组|项)?(?:完整|有效|原始)?(?:记录|观测值)",
 "word":r"(?:words?|terms?|tokens?)\b|(?:个|条)?(?:词汇|单词|词语)",
 "person":r"persons?\b|人(?!民)",
 "years":r"years?\b|年(?![至到])", "months":r"months?\b|个月","days":r"days?\b|天",
 "mg_per_kg":r"mg\s*/\s*kg\b","mg":r"mg\b|毫克","g":r"g\b|克","kg":r"kg\b|千克|公斤",
 "mm":r"mm\b|毫米","cm":r"cm\b|厘米","m":r"m\b|米","km":r"km\b|千米",
 "ms":r"ms\b|毫秒","s":r"(?:seconds?|s)\b|秒","ml":r"ml\b|毫升","l":r"l\b|升",
}
UNIT = re.compile(r"[^\S\r\n]*(?:"+"|".join(f"(?P<{k}>{v})" for k,v in UNITS.items())+r")",re.I)
CAUSAL=re.compile(r"\b(?:caus(?:e|es|ed|ing)|led to|leads? to|result(?:s|ed) in|proved?|proves|drove|drives?|demonstrated a causal|directly affects?)\b|导致|引起|直接造成|证实了?因果|证明",re.I)
HEDGE=re.compile(r"\b(?:may|might|could|suggests?|possibly|potentially|perhaps|seems?|appears?|possible|likely|potential)\b|可能|提示|或许|推测|尚未|似乎",re.I)
ABSOLUTE=re.compile(r"\b(?:always|every|all|definitely|conclusively|without exception|unequivocally|certainly)\b|全部|每一种|所有|必然|毫无例外|一定会",re.I)
NEGATED=re.compile(r"\b(?:never|no|neither|cannot|not|failed to|didn't|wasn't)\b|并无|并不|未观察到|没有|未发现|无显著|不显著",re.I)
SIGNIFICANT=re.compile(r"\b(?:statistically significant|significantly)\b|显著|具有统计学意义",re.I)
DIRECTIONS = {
 "up":r"\b(?:increas\w*|ris(?:e|ing)|rose|higher|grew|grow\w*|improv\w*|upward)\b|提高|增加|增长|上升|升高|改善",
 "down":r"\b(?:decreas\w*|declin\w*|fell|fall\w*|lower|reduc\w*|decreased|downward)\b|降低|下降|减少|下滑",
}
TARGETS = {"readability":r"readability|可读性","jargon":r"jargon|行话|术语",
           "reproducibility":r"reproducibility|replication rate|复现率|可重复性",
           "accuracy":r"accuracy|准确率|精度","error":r"error rate|错误率",
           "duration":r"duration|latency|时长|时延","mortality":r"mortality|死亡率",
           "incidence":r"incidence|发生率","cost":r"costs?\b|成本","score":r"scores?\b|得分"}

@dataclass(frozen=True)
class Anchor:
    value:str
    unit:str
    surface:str
    start:int
    end:int

def anchors(s):
    # Spans are always in the original string, even for full-width punctuation.
    s=s.translate(str.maketrans("０１２３４５６７８９，．％","0123456789,.%"))
    for match in NUMBER.finditer(s):
        u=UNIT.match(s,match.end())
        n=match.group().replace(',','').replace('−','-')
        if u:
            start,end=u.span(u.lastgroup)
            yield Anchor(n,u.lastgroup,s[start:end],start,end)
        else:
            yield Anchor(n,"","",match.end(),match.end())

def group(s):
    out=defaultdict(list)
    for a in anchors(s):
        out[a.value].append(a)
    return out

def directions(s):
    seen=defaultdict(set)
    for sent in re.split(r"[。！？;；\n]|(?<!\d)[.!?](?=\s|$)",s):
        if not sent.strip():continue
        dirs=[k for k,rx in DIRECTIONS.items() if re.search(rx,sent,re.I)]
        if re.search(r"harder to read|less readable|更难读|更难阅读",sent,re.I):
            seen["readability"].add("down")
        if re.search(r"easier to read|more readable|更易读|更容易阅读",sent,re.I):
            seen["readability"].add("up")
        for k,rx in TARGETS.items():
            if re.search(rx,sent,re.I):
                seen[k].update(dirs)
    return seen

def finding(kind,field,details,owner="31",**extra):
    return dict(code=kind,field=field,detail=details,reviewer=owner,**extra)

# Preserve common math and cross-reference spans during a language-only edit.
# This intentionally does not expand macros or execute the TeX document.
TEX_MATH = re.compile(
    r'(?<!\\)\$\$(?:(?!\$\$)[\s\S])+?(?<!\\)\$\$'
    r'|(?<![\\$])\$(?![\s$])(?:\\.|[^\\$\n])+(?<![\\\s])\$(?!\$)'
    r'|\\\([^\n]*?\\\)|\\\[[\s\S]*?\\\]'
    r'|\\begin\{(?P<env>equation\*?|align\*?|gather\*?|multline\*?)\}[\s\S]*?\\end\{(?P=env)\}')
TEX_REF = re.compile(r'\\(?:label|ref|eqref|pageref|autoref|[cC]ref)\*?\s*\{[^{}\n]+\}')


def _spans(pattern, value):
    return Counter(m[0] for m in pattern.finditer(value))


def compare(old,new):
    issues=[]
    for key in old.keys()|new.keys():
        left,right=old.get(key,''),new.get(key,'')
        if left==right:continue
        a,b=group(left),group(right)
        x,y=Counter({n:len(v) for n,v in a.items()}),Counter({n:len(v) for n,v in b.items()})
        if x!=y:
            issues.append(finding("number",key,"数值、样本量或出现次数发生变化。","32",
                                  removed=list((x-y).elements())[:12],added=list((y-x).elements())[:12]))
        for n in sorted(a.keys() & b.keys()):
            ua=sorted(z.unit for z in a[n])
            ub=sorted(z.unit for z in b[n])
            if ua!=ub:
                issues.append(finding("unit_or_object",key,"同一数值关联的计数对象或单位变化。","32",
                                  value=n,before_units=ua,after_units=ub))
        import screen
        for flags in screen.compare(left,right):
            issues.append(finding("claim_scope",key,"否定、研究结局或推断范围改变，请按原句逐项核实。",**flags))
        da,db=directions(left),directions(right)
        for name in sorted(da.keys() & db.keys()):
            if da[name] and db[name] and da[name].isdisjoint(db[name]):
                issues.append(finding("direction",key,"同一指标的变化方向可能反转。",metric=name))
        for pattern,code,msg in [
          (CAUSAL,"causal_upgrade","新增因果或证明性表达，回查研究设计。"),
          (ABSOLUTE,"scope_expansion","出现全称或绝对化措辞。"),
          (SIGNIFICANT,"significance","统计显著性措辞有变化。"),
          (NEGATED,"negation","否定与肯定表达可能发生变化。"),
          (HEDGE,"lost_qualification","可能性或不确定性限定减少。")]:
            b0=len(pattern.findall(left));b1=len(pattern.findall(right))
            if (b1>b0 if code in ("causal_upgrade","scope_expansion") else b1<b0 if code=="lost_qualification" else b1!=b0):
                issues.append(finding(code,key,msg))
        import citations
        if any(_spans(pattern,left)!=_spans(pattern,right)
               for pattern in (re.compile(r"\[@[^\]]+\]|\\cite\w*\{[^}]+\}"),citations.TEX)):
            issues.append(finding("citations",key,"引用标识或出现次数改变。","30"))
        if _spans(TEX_MATH,left)!=_spans(TEX_MATH,right):
            issues.append(finding("formula",key,"公式片段发生变化，请对照原式核查。","master"))
        if _spans(TEX_REF,left)!=_spans(TEX_REF,right):
            issues.append(finding("cross_reference",key,"LaTeX 标签或交叉引用发生变化，请核对指向。","master"))
    return sorted(issues,key=lambda x:(x["field"],x["code"],x.get("value","")))

def repairs(old,new,fields,body):
    """Only restore uniquely grounded count labels; never recalculate numbers or rewrite claims."""
    result=dict(new)
    changes=[]
    for field in sorted((old.keys()|new.keys())-set(fields)):
        if old.get(field)==new.get(field):continue
        if field in old:result[field]=old[field]
        else:result.pop(field,None)
        changes.append({"field":field,"action":"restore_protected"})
    original=group(body)
    for field in fields:
        if field not in old or field not in new:continue
        a,b=group(old[field]),group(new[field])
        fixes=[]
        for n in sorted(a.keys()&b.keys()):
            if len(a[n])!=1 or len(b[n])!=1 or not n.isdigit():continue
            left,right=a[n][0],b[n][0]
            allowed={"abstract","journal","article","full_text","sample","record","participant","patient"}
            if left.unit not in allowed or right.unit not in allowed or left.unit==right.unit:continue
            known={t.unit for t in original.get(n,[]) if t.unit}
            if known!={left.unit}:continue
            if bool(re.search("[a-zA-Z]",left.surface))!=bool(re.search("[a-zA-Z]",right.surface)):continue
            fixes.append((right.start,right.end,left.surface,n,right.surface))
        for start,end,rep,n,old_surface in sorted(fixes,reverse=True):
            result[field]=result[field][:start]+rep+result[field][end:]
            changes.append(dict(field=field,action="restore_count_label",value=n,from_unit=old_surface,to_unit=rep))
    return result,changes
