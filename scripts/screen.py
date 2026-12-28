"""Review meaning-bearing changes near the edited text, never certify scientific truth."""
from __future__ import annotations
import re
from difflib import SequenceMatcher
from collections import Counter

# Groups flag changes in what was measured and what kind of claim is being made.
SIGNALS={
 'reporting':r'(?:未|不曾|没有|未曾)(?:予以|明确|单独)?(?:列出|纳入|提供|披露|涵盖|包含|报告|评估|显示|观察到|测量|检测|出现|检出)|\b(?:absent|omitted|unreported|excluded|did not (?:include|report|observe)|not listed)\b',
 'restriction':r'(?:不[能可]|不足以|难以|无法|不宜|尚不能|尚无|不支持|仅能|只能|不得|仅限于|仅报告|只报告|仅凭.{0,8}不能)|\b(?:insufficient|unable to|only (?:report|describe|assess)|limited to|does not establish)\b',
 'assertion':r'(?:足以|据此|即可|可直接|可以直接|能够直接|能直接|可据此|可明确|可以明确|由此|从而)(?:作出|得出|推断|认定|判定|肯定|推导|证明|断定|确定|归因|解释|预测)|\b(?:establish(?:es|ed)?|conclusively|proves?|can (?:infer|conclude|establish))\b',
 'inference':r'交互(?:作用|效应)|调节效应|中介效应|独立效应|因果效应|等效|非劣效|\b(?:interaction|equivalence|noninferiority|mediation|moderation|causal effect)\b',
 'evidence_scope':r'所有人群|所有条件|任意样本|临床获益|实际收益|实际效果|实际结局|真实结局|\b(?:real.world benefits?|all populations|clinical benefit)\b'
}
RX={k:re.compile(v,re.I) for k,v in SIGNALS.items()}
# Avoid global cancellation when one of several claims reverses polarity.
NEG=re.compile(r'(?:不会|不支持|并非|不再|不包括|不包含|未能|未见|未列|没有|无法|不足以|不能|不可)|\b(?:no|never|without|not|cannot|failed to)\b',re.I)
AFFIRM=re.compile(r'可以|能直接|即可|观察到|发现|列出|报告|包括|支持|说明|推断|证明|认定|合并|\b(?:can|included|reported|observed|demonstrated)\b',re.I)
def compare(a,b):
    def segment(s):
        return [v.strip() for v in re.split(r'[。！？；;\n]+|(?<!\d)\.(?=\s|$)',s) if v.strip()]
    left,right=segment(a),segment(b)
    flags=[]
    diffs=SequenceMatcher(None,left,right,autojunk=True)
    for op,i,j,k,l in diffs.get_opcodes():
        if op=='equal':continue
        pairs=zip(left[i:j],right[k:l]) if j-i==l-k else [(' '.join(left[i:j]),' '.join(right[k:l]))]
        for x,y in pairs:
            changes=[name for name,rx in RX.items() if len(rx.findall(x))!=len(rx.findall(y))]
            if len(NEG.findall(x))!=len(NEG.findall(y)) and AFFIRM.search(x+' '+y):
                changes.append('polarity')
            if changes:
                flags.append({'features':changes,'before':x[:240],'after':y[:240],'sentence':k+1})
                if len(flags)>=12:return flags
    return flags
