"""Evidence-bound research handoffs. Interpretations remain the host's responsibility."""
from __future__ import annotations
import re

import library as db
import review_prose

GUIDE = 'references/depth.md'
LENGTH_GUIDE = 'references/expansion.md'
BRIEF = {
    '06': '研究问题深化。将主题落成相互竞争的解释，说明什么观察会改变判断。',
    '08': '从证据矩阵界定研究空白。对照已完成的最近工作，先确定能挑战结论的检验。',
    '07': '执行检验后评估贡献。比较基线与替代结果，说明增量、反例及可保留的最小结论。',
    '41': '模拟同行评审。按方法、证据和适用边界查找最强异议，定位原句，必要时退回主笔。',
}

def wants_review(text):
    enabled=True
    for clause in re.split(r"[,，。；;！？!?\n]",text.lower()):
        target=r'(?:模拟)?(?:同行)?(?:评审|审稿|评阅|评议|外审)|peer[ -]?review|referee'
        if not re.search(target,clause):
            continue
        if re.search(r'(?:不(?:要|必|用|能|得)?|别|请勿|勿|do not |don.t ).{0,3}(?:跳过|取消|省略|免做|略过|skip|omit)',clause):
            enabled=True
        elif re.search(r'(?:不|不要|不用|不做|无需|不必|不需要|禁止|别|免去|免做|免除|省略|跳过|略过|取消|不再|不进行|不含|不加|不做任何|不允许|without|skip|no|do not|don.t)'
                       r'(?:再|做|加|进行|安排|启动|另行|任何|模拟|the |a |run |perform |include |simulated |\s){0,16}(?:'+target+r')',clause):
            enabled=False
        elif re.search(r'(?:'+target+r')(?:环节)?(?:就)?(?:跳过|不做|不用|免了|取消|省略|不需要)',clause):
            enabled=False
        elif re.search(r'照常|保留|务必|仍要|必须|继续',clause):
            enabled=True
    return enabled


def length_mode(text, *, review=False, topic=False):
    """Choose a content expansion level without inventing a page target."""
    s = text.lower()
    if re.search(r'摘要|提纲|大纲|短文|简短|精简|压缩|限字|字以内|'
                 r'\b(?:brief|concise|short|outline)\s+(?:paper|draft|report|version|summary)\b|'
                 r'\babstract\s+(?:only|section)\b', s):
        return 'compact'
    if re.search(r'深入|深度|详细|充分展开|长稿|完整综述|deep|detailed|extended|long.form', s):
        return 'extended'
    if review or topic or re.search(r'完整(?:论文|全文|初稿)|整篇(?:论文|文章)|full paper|manuscript', s):
        return 'moderate'
    return 'compact'


def configure_length(plan, text, *, review=False, topic=False):
    mode = length_mode(text, review=review, topic=topic)
    plan['draft_length'] = {
        'mode': mode,
        'guide': LENGTH_GUIDE,
        'reason': {
            'compact': '用户要求短交付或明确限字，保留必要证据和边界，不主动扩展。',
            'moderate': '完整论文默认适度展开，补足概念、证据比较、限制和结论边界。',
            'extended': '用户要求深入或长稿，在证据允许时增加框架、分类、比较、反例和实践建议。',
        }[mode],
    }
    if LENGTH_GUIDE not in plan.get('guides', []):
        plan.setdefault('guides', []).append(LENGTH_GUIDE)
    note = {
        'compact': '按短交付模式写作，不用重复背景增加篇幅。',
        'moderate': '完整论文采用适度展开，优先补足概念、证据比较、限制和结论边界。',
        'extended': '按深度展开，增加有证据支撑的框架、分类、比较、反例和实践建议，不用空泛重复扩充。',
    }[mode]
    if note not in plan.setdefault('notes', []):
        plan['notes'].append(note)
    return plan['draft_length']


def configure(plan, text, *, topic):
    configure_length(plan, text, review=True, topic=topic)
    opts = dict(guide=GUIDE, mode='checked' if topic else 'guided',
                review=wants_review(text),
                robustness='evidence' if re.search(
                    r'(?:不要|无需|不做|仅做|只做|不需要|跳过|不必|不进行|禁止|只要).{0,5}(?:统计|检验|稳健|敏感性|定量|数据分析|描述)|'
                    r'(?:no|without|skip).{0,8}(?:statistics|quantitative|sensitivity)',text,re.I) else 'adaptive')
    opts['stages'] = {'06':'question', '08':'gap_and_design', '07':'stress_test_and_contribution'}
    if opts['review']:
        opts['stages']['41']='simulated_review'
    plan['research_depth']=opts
    plan['guides'].append(GUIDE)
    plan['notes'].append('先用最接近的研究限定空白。按材料做定量敏感性或反例检验，将实际结果与可支持的新增判断一并交给主笔。')
    if opts['review']:
        plan['notes'].append('模拟评审对照稿件和证据，必须修改的异议退回主笔，改后重审。模拟意见不能冒称外部评审。')
    return opts

def require(obj, *fields):
    if not isinstance(obj,dict):
        raise ValueError('交接应为 JSON 对象')
    for name in fields:
        value=obj.get(name)
        if (not isinstance(value,str) or value.strip().lower() in
                ('','-','…','...','todo','tbd','n/a','待填','占位','略','待补','待定','无')):
            raise ValueError('需实质填写 '+name)

def many(obj,key):
    items=obj.get(key)
    if not isinstance(items,list) or not items:
        raise ValueError('缺少非空列表 '+key)
    return items

def prior(base, history, n):
    return db.load(base / next(i for i in history if i['id']==n)['files'][0]['path'])

def anchor(text, excerpt):
    if not excerpt.strip() or excerpt not in text:
        raise ValueError('锚点未在对应文件中找到 '+excerpt[:100])

def verify(n, base, files, history, plan, writer_files, revision):
    first=files[0]
    if first.suffix.lower()!='.json':
        raise ValueError('请先交 '+n+' 的 JSON。格式见 '+GUIDE)
    r=db.load(first)
    require(r)
    if n=='06':
        require(r,'question','unit','comparison','explanation','rival','falsifier','limit')
        if r['explanation'].strip()==r['rival'].strip():
            raise ValueError('竞争解释不能和原解释相同')
        return {'question':r['question']}
    if n=='08':
        require(r,'question','gap','test','weakens_if')
        if r['question']!=prior(base,history,'06')['question']:
            raise ValueError('08 应回连 06 的原问题，可用 refined_question 补充收窄后的问题')
        keys={x['key'] for x in prior(base,history,'27')['records']}
        for src in many(r,'closest'):
            require(src,'key','locator','known','missing')
            if src['key'] not in keys:
                raise ValueError('对照文献未登记 '+src['key'])
        synthesis=next((s['checks'] for s in history if 'concepts' in s.get('checks',{})),None)
        if synthesis and not set(synthesis['keys']).intersection(s['key'] for s in r['closest']):
            raise ValueError('08 应至少对照一项已综合的研究，请复查来源与空白的关系')
        return {'sources':[s['key'] for s in r['closest']], 'test':r['test']}
    if n=='07':
        gap=prior(base,history,'08')
        require(r,'gap','test','baseline','alternative','impact','contribution','limit','verdict','mode')
        if any(r[k]!=gap[k] for k in ('gap','test')):
            raise ValueError('需对应 08 记录的空白和检验')
        if r['verdict'] not in ('supported','narrowed','inconclusive'):
            raise ValueError('请说明检验后结论保留、收窄或无法确定')
        has_data=any(i['id']=='11' and i['checks']['measurements'] for i in history)
        quantitative=has_data and plan['research_depth']['robustness']=='adaptive'
        if r['mode'] not in ('quantitative','counterexample') or (r['mode']=='quantitative' and not quantitative):
            raise ValueError('没有可用的定量分支，请检验反例或其他合理解释')
        if quantitative and r['mode']=='counterexample':
            require(r,'why_not_quantitative')
        # Only inspect attached results, never run supplied code.
        attached={f.relative_to(base).as_posix():f for f in files[1:]}
        for k in ('baseline','alternative'):
            ref=r.get(k+'_source')
            require(ref,'path','excerpt')
            path=attached.get(ref['path'])
            if not path or path.suffix.lower() not in ('.md','.csv','.tsv','.txt','.json'):
                raise ValueError('检验依据须是本步所附的可读结果文件')
            anchor(db.read(path),ref['excerpt'])
        if r['baseline_source']==r['alternative_source'] or r['baseline'].strip()==r['alternative'].strip():
            raise ValueError('区分基准与替代条件，包括结果相同的情形')
        return {k:r[k] for k in ('mode','verdict','contribution','limit')}
    if n!='41':
        raise ValueError('未知深度环节')
    doc,md=writer_files(history,plan['topic_plan']['writer'])
    require(r,'decision','document_hash','markdown_hash')
    if not md or r['document_hash']!=doc['sha256'] or r['markdown_hash']!=md['sha256']:
        raise ValueError('模拟评审未绑定当前主稿和带键版本')
    draft=db.read(base/md['path'])
    missing={'method','evidence','scope'}
    actions={}
    for issue in many(r,'findings'):
        require(issue,'id','axis','excerpt','objection','assessment','action')
        anchor(draft,issue['excerpt'])
        if issue['id'] in actions or issue['action'] not in ('revise','addressed','limit'):
            raise ValueError('异议编号重复或处理方式无效')
        missing.discard(issue['axis'])
        actions[issue['id']]=issue['action']
    if missing:
        raise ValueError('模拟评审缺少 '+', '.join(sorted(missing)))
    if plan['topic_plan']['writer']=='02' and any(
            step['id']=='41' and step.get('prose_focus') for step in plan['steps']):
        review_prose.validate(draft, r['findings'], review_prose.inspect(draft))
    pending=[key for key,value in actions.items() if value=='revise']
    if r['decision']!=('revise' if pending else 'pass'):
        raise ValueError('评审决定与待修改异议不一致')
    if revision:
        resolved=set()
        for item in many(r,'responses'):
            require(item,'id','change','excerpt')
            anchor(draft,item['excerpt'])
            if item['id'] not in revision['pending']:
                raise ValueError('回复应对应上一次待修改意见')
            if item['excerpt'] in db.read(base/revision['old_markdown']['path']):
                raise ValueError('请定位本轮真实新增或改写后的文字')
            resolved.add(item['id'])
        if resolved!=set(revision['pending']):
            raise ValueError('尚有上轮退修意见未复核')
    return {'decision':r['decision'],'pending':pending,'reviewed':len(actions),
            'old_markdown':md,'document_hash':doc['sha256']}
