"""Offline checks for critical synthesis, bibliographic identity and scope."""
from __future__ import annotations

from copy import deepcopy
import json
from pathlib import Path
import re
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

ROOT = Path(sys.argv[1] if len(sys.argv)>1 else Path(__file__).parents[1]).resolve()
sys.path.insert(0,str(ROOT/'scripts'))
import lifecycle
import review_synthesis as synth
import review_prose
import router

REG = json.loads((ROOT/'registry.yaml').read_text(encoding='utf8'))
GUIDE = (ROOT/synth.GUIDE).read_text(encoding='utf8')
BASE = '围绕{}，写一篇中文叙述性综述，近五年，允许公开检索，面向研究生，8000字'


def reject(call, hint):
    try:
        call()
    except ValueError as e:
        assert hint in str(e), e
        return
    raise AssertionError('Bad handoff accepted: '+hint)


def ids(plan):
    return [s['id'] for s in plan['steps']]


def routes():
    for topic, owner in [('城市热岛对居民通勤方式的影响','46'),
                         ('平台劳动者职业认同的影响机制，比较访谈和问卷','47'),
                         ('检索增强生成在多跳问答中的证据识别','48')]:
        plan=router.suggest(REG,BASE.format(topic))
        steps=ids(plan)
        assert steps[steps.index('12')+1:steps.index('08')]==[owner],steps
        assert plan['routing']['owners']==['chinese-academic-paper-assistant']
        assert synth.GUIDE in plan['guides']
        assert synth.GUIDE not in router.suggest(REG,BASE.format(topic)+'，不联网')['guides']
        protocol=router.suggest(REG,BASE.format(topic).replace('叙述性','系统性'))
        assert '03' in ids(protocol) and set(ids(protocol)).isdisjoint(synth.IDS)
    # Only the selected specialist is replaced, with no new writer or stale guidance.
    plan=router.suggest(REG,BASE.format('机器人导航中环境表示的演进与限制'))
    def health(reg, key):
        return {'healthy':key!='survey-synthesis-builder','reasons':['synthetic']}
    with patch.object(lifecycle,'_skill_health',side_effect=health):
        switched=lifecycle.apply_failover(plan,REG)
    step=next(s for s in switched['steps'] if s['id']=='46')
    assert step['synthesis_focus']==synth.FOCUS['46'] and '48' not in ids(switched)
    assert 'synthesis.json' in step['output']
    assert not ids(router.suggest(REG,'帮我做一个关于知识图谱的主题的深度研究/文献综述'))
    assert ids(router.suggest(REG,'只写这篇综述的摘要'))==['14']
    assert ids(router.suggest(REG,'只要跨文献证据矩阵，不写综述正文'))==['12']
    for prompt, owner in [('给这篇综述设计一个提纲','46'),
                          ('请比较三篇论文的研究方法','47'),
                          ('把给的6篇论文按方法归类，给出人工智能技术综述框架','48'),
                          ('帮我针对已有综述做一个文献分歧分析','13'),
                          ('这份综述堆砌了太多文献，帮我分析问题所在，别改原文','22')]:
        task=router.suggest(REG,prompt)
        assert ids(task)==[owner] and task['constraints']['read_only'],(prompt,ids(task))
    task=router.suggest(REG,'请用这些材料整理成一段中文学术综述，保留引文')
    assert ids(task)==['22'] and task['constraints']['scope']==['paragraph'] and task['constraints']['protect_body']
    task=router.suggest(REG,'按概念重组这篇中文综述的正文，不改摘要')
    assert task['constraints']['editable_fields']==['body'] and task['steps'][0]['editorial_mode']=='synthesis'
    task=router.suggest(REG,'写一篇关于知识图谱在科技情报场景中的研究与应用的中文叙述性文献综述，2023-2026，10000字，面向情报领域学者，允许公开检索')
    assert task['topic_plan']['topic']=='知识图谱在科技情报场景中的研究与应用' and '48' in ids(task)
    # The public examples should work as pasted, without a workflow override.
    examples = re.findall(r'^\| ([^|]+) \| \[(4[678]) ', (ROOT/'README.md').read_text(encoding='utf8'),re.M)
    assert len(examples)==3
    for prompt, owner in examples:
        plan=router.suggest(REG,prompt)
        assert ids(plan)==[owner] and plan['constraints']['read_only']
        assert not plan['figure_policy']['required'] and not plan['constraints']['editable_fields']


def matrix(directory):
    record=json.loads(re.search(r'```json\n(.*?)\n```',GUIDE,re.S)[1])
    csv=re.search(r'```csv\n(.*?)\n```',GUIDE,re.S)[1]
    question=record['question']
    def read(name,text):
        path=directory/name
        path.write_text(text,encoding='utf8')
        return synth.matrix_index(path,{'A','B','C'})
    rows=read('matrix.csv',csv)
    result=synth.verify(record,question,rows)
    assert result['coverage']=='unresolved' and result['keys']==['A','B']
    for status in ('bounded','addressed'):
        changed=deepcopy(record)
        changed['coverage']['status']=status
        assert synth.verify(changed,question,rows)['coverage']==status
    tsv=read('matrix.tsv',csv.replace(',','\t'))
    md=read('matrix.md','\n'.join('| '+s.replace(',',' | ')+' |' for s in csv.splitlines()))
    data=[dict(zip(csv.splitlines()[0].split(','),line.split(','))) for line in csv.splitlines()[1:]]
    for other in [tsv,md,read('matrix.json',json.dumps({'rows':data}))]:
        assert synth.verify(record,question,other)==result
    x=deepcopy(record)
    g=x['groups'][0]
    src=g['evidence'][0]
    reject(lambda: synth.verify(x,'错误的原问题',rows),'06')
    reject(lambda: read('empty.csv','key,location\nnot-in-library,p3'),'27')
    x['coverage']['status']='universal'
    reject(lambda: synth.verify(x,question,rows),'coverage')
    x['coverage']['status']='unresolved'
    # Similar-looking key, wrong locator, or excerpt from a different row.
    src['key']='AA'
    reject(lambda: synth.verify(x,question,rows),'未见于')
    src['key']='A'
    split=read('split.csv',csv+'\nA,trial-A,图4,另一项描述')
    src['locator']='图4'
    reject(lambda: synth.verify(x,question,split),'同一行')
    src['locator']='表2'
    # A prefix is not an exact location. Metadata is not a finding.
    for name, text in [('near.csv',csv), ('near.md',csv.replace(',','|')),
                       ('near.json',json.dumps(data,ensure_ascii=False))]:
        wrong=read(name,text.replace('表2','表20'))
        reject(lambda: synth.verify(x,question,wrong),'同一行')
    saved=src['excerpt']
    src['excerpt']='trial-A'
    reject(lambda: synth.verify(x,question,rows),'同一行')
    src['excerpt']=saved
    same=read('versions.csv',csv.replace('trial-B','trial-A'))
    reject(lambda: synth.verify(x,question,same),'单项研究')
    src['study']='another'
    reject(lambda: synth.verify(x,question,rows),'标识')
    del src['study']
    g['relation']='single'
    assert synth.verify(x,question,same)['keys']==['A','B']
    reject(lambda: synth.verify(x,question,rows),'单项研究')
    g['relation']='consistent'
    g['evidence']=[src,src.copy()]
    reject(lambda: synth.verify(x,question,rows),'单项研究')
    # A single study may legitimately inform several distinct questions.
    g['relation']='single'
    g['evidence']=[src]
    x['groups'].append(dict(g,concept='另一个子问题',subquestion='采用什么测量'))
    assert len(synth.verify(x,question,rows)['concepts'])==2
    assertion='指标对应不同环节'
    note={'synthesis_check':dict(concept=result['concepts'][0],excerpt=assertion,assessment='保留测量条件')}
    reject(lambda: synth.verify_structure(note,'摘要　'+assertion+' [@A]。',result),'正文')
    reject(lambda: synth.verify_structure(note,'## 小结\n'+assertion+' [@C]。',result),'无关来源')
    synth.verify_structure(note,'## 小结\n'+assertion+' [@A; @B]。',result)


def catalogue():
    sentences=['张三等[1]发现了新现象。','李某等[@S2]提出解释。','Smith等（2021）采用了这一假设。']
    for sep in ('','\n\n'):
        draft='## 正文\n'+sep.join(sentences)
        report=review_prose.inspect(draft)
        assert report['counts']=={'catalogue':1}
        ex=report['findings'][0]['excerpt']
        assert ex==sentences[-1]
        reject(lambda: review_prose.validate(draft,[dict(axis='prose',excerpt=sentences[0],action='addressed')],report),'提示')
        review_prose.validate(draft,[dict(axis='prose',excerpt=ex,action='addressed')],report)
    for text in ['这三项研究比较了不同的时间范围。', '## 参考文献\n'+''.join(sentences),
                 '｜'.join(sentences[:2]),('各研究的观察对象有差异。').join(sentences)]:
        assert 'catalogue' not in review_prose.inspect(text)['counts']


if __name__=='__main__':
    routes()
    with TemporaryDirectory() as tmp:
        matrix(Path(tmp))
    catalogue()
    print('passed review specialization, failover, matrix provenance, study versions, manuscript and catalogue checks')
