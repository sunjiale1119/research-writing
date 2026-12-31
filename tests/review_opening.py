"""Fabricated academic prose. No user manuscripts or network access."""
from pathlib import Path
import json
import sys

ROOT = Path(sys.argv[1] if len(sys.argv) > 1 else Path(__file__).parents[1]).resolve()
sys.path.insert(0,str(ROOT/'scripts'))
import review_prose as p
import router

SUBJECT = "城市交通预测中，传感器覆盖率影响模型对路网状态的估计。"
BACKGROUND = "局部观测不足以反映相邻路段的车流变化。"
SCENE = "某位乘客每天八点出门，该坐地铁还是公交车？"
SUMMARY = "时序模型和空间模型在处理局部波动时依赖不同的观测条件。"


def rejected(text, issues, reason):
    try:
        p.validate(text,issues,p.inspect(text))
    except ValueError as error:
        assert reason in str(error), (reason,str(error))
        return
    raise AssertionError("review should reject "+reason)


def row(axis,quote,**kwargs):
    return dict({'axis':axis,'excerpt':quote,'action':'addressed'},**kwargs)


def lead_checks():
    prefix = ("# 演示文章\n\n**摘要**　"+SUMMARY+"\n\n**关键词**　城市交通\n"
              "\nAbstract\n\nShort summary.\n\nKeywords: transport\n\n")
    suffix = "\n\n## 2 结果\n\n"+BACKGROUND+"\n\n## 参考文献\n\n"+SCENE
    a,b = row('abstract',SUMMARY),row('prose',BACKGROUND)
    for h in ('1　引言','## 一、引言','## 0 引言','前 言','### 绪论','**1.引言**',
              '第一章 绪论','引言与研究背景','## 1.1 研究背景','（一）引言',''):
        draft = prefix+h+"\n\n"+SCENE+SUBJECT+suffix
        r = p.inspect(draft)
        assert r['required_axes']==['abstract','opening','prose'], (h,r)
        entry = r['opening']
        assert entry['excerpt']==SCENE and SCENE in draft.splitlines()[entry['line']-1],(h,r)
        assert r['counts']=={'opening_quiz':1}
        rejected(draft,[a,b],'opening')
        rejected(draft,[a,b,row('opening',BACKGROUND)],'对应段落')
        rejected(draft,[a,b,row('opening',SUBJECT)],'首句')
        rejected(draft,[a,b,row('opening',SCENE)],'case_source')
        rejected(draft,[a,b,row('opening',SCENE,case_source=SUBJECT+'[@X]')],'case_source')
        p.validate(draft,[a,b,row('opening',SCENE,action='revise')],r)
        clean = draft.replace(SCENE+SUBJECT,SUBJECT)
        assert not p.inspect(clean)['findings']
        rejected(clean,[a,b],'opening')
        p.validate(clean,[a,b,row('opening',SUBJECT)],p.inspect(clean))
    assert p.inspect(SCENE+SUBJECT)['counts']=={'opening_quiz':1}
    assert not p.inspect('## 讨论\n\n'+SCENE)['findings']
    cited = "这道题来自通勤路线选择调查 [@choices]。"
    live = prefix+"## 1 引言\n\n"+SCENE+cited+suffix
    p.validate(live,[a,b,row('opening',SCENE,case_source=cited)],p.inspect(live))
    # Relevant direct questions and supported cases must not trigger a quiz rule.
    for legitimate in ['传感器分布如何影响路网预测精度？','在某城市的实测路网上，公交车流呈现周期变化 [1]。']:
        clean = prefix+"## 引言\n\n"+legitimate+suffix
        assert p.inspect(clean)['opening']['excerpt']==legitimate
        assert not p.inspect(clean)['findings']
    # A body example is a different editorial decision from a fabricated lead.
    clean = prefix+'## 1 引言\n\n'+SUBJECT+'\n\n'+SCENE+suffix
    assert 'opening_quiz' not in p.inspect(clean)['counts']
    assert p.inspect('## 讨论\n\n'+BACKGROUND)['opening'] is None
    assert not p.inspect('Abstract\n\nA survey.\n\n## Introduction\n\nFirst sentence.')['required_axes']


def abstract_checks():
    outline = '本文从采样、插值和预测三个阶段，考察模型性能。'
    one = '在一次通勤调查中，覆盖率为82%。'
    two = '另一项基准测试中，误差下降了3个百分点。'
    text = '摘要：'+outline+one+two+SUMMARY
    r=p.inspect(text)
    assert r['counts']=={'abstract_outline':1,'abstract_results':1},r
    flagged = [row('abstract',i['excerpt']) for i in r['findings']]
    rejected(text,flagged,'synthesis_excerpt')
    rejected(text,[dict(f,synthesis_excerpt=BACKGROUND) for f in flagged],'synthesis_excerpt')
    rejected(text,[dict(f,synthesis_excerpt="观测条件") for f in flagged],'synthesis_excerpt')
    p.validate(text,[dict(f,synthesis_excerpt=SUMMARY) for f in flagged],r)
    p.validate(text,[dict(f,action='revise') for f in flagged],r)
    for s in [one+SUMMARY,'整合分析中，效应量为6%（95%置信区间为2%至10%）。',
              '某项实验中，响应率从34%提高到56%。'+SUMMARY,
              '无论从何种角度考察，数据覆盖仍有局限。']:
        assert not p.inspect('摘要　'+s)['findings']
    assert not p.inspect('## 结果\n\n'+one+two)['findings']


def scoped():
    reg=json.loads((ROOT/'registry.yaml').read_text('utf8'))
    task='围绕城市热岛对居民通勤方式的影响，写一篇中文叙述性综述，近五年，允许公开检索，面向研究生，8000字'
    plan=router.suggest(reg,task)
    assert {'02','07','41'}.issubset({s['id'] for s in plan['steps'] if '首段' in s.get('prose_focus','')})
    for question in ('我看不懂这句话，为什么要写这个例子？','这篇综述的引言读不懂，别动原稿',
                     '为什么综述摘要中有这么多实验数字？','只解释一下这句话的作用'):
        check=router.suggest(reg,question)
        assert [s['id'] for s in check['steps']]==['22'],question
        assert check['constraints']['read_only'] and not check['constraints']['editable_fields']
    edit=router.suggest(reg,'帮我重写这篇中文综述的引言')
    assert edit['constraints']['editable_fields']==['introduction'] and edit['steps'][0].get('prose_focus')
    other=router.suggest(reg,task.replace('叙述性','系统性'))
    assert not any('prose_focus' in s for s in other['steps'])
    assert not any('prose_focus' in s for s in router.suggest(reg,task.replace('中文','英文'))['steps'])


if __name__=='__main__':
    lead_checks()
    abstract_checks()
    scoped()
    print("passed opening anchors, questions, citations, numerical summaries and scope")
