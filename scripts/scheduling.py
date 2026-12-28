"""Adapt an existing plan to input types without granting new editing permissions."""
from __future__ import annotations
import re

def refine(reg,ctx,profile,available,plan,lk,workflow=None):
    if not profile and 'data' not in available and workflow!='data-paper' and not ctx.get("effective"):return
    source=profile or {}
    materials=source.get('items',[source] if source else [])
    papers={d['sha256']:d for d in materials if 'fulltext' in d.get('available',[])}
    data='data' in available or workflow=='data-paper'
    text=ctx['effective']
    positive=','.join(z for z in re.split(r'[,;。！？!\n]|(?:然后|再|并|同时)(?=核|写|请|改|检|润)',text)
                      if not re.search('禁止|不必|不要|无需|不允许|不得|不核|不查|不检|不写|不做|不分析|跳过|不用|别|do not|without',z))
    ids=[int(st['id']) for st in plan['steps']]
    previous={int(st['id']):st for st in plan['steps']}
    c=plan['constraints']
    full=bool(workflow in ('full-paper','review-paper','data-paper') or re.search(
        r'(?:写|起草|生成|完成|输出|撰|做成|整理成)(?:带图|图文)(?:论文|文章)|(?:写|起草|生成|完成|撰|做成|整理成).{0,22}(?:篇|完整|整篇|研究|学术|科研|原创|中文|英文|实证|综述).{0,15}(?:论文|综述|文章|稿件)|(?:写|完成|起草|生成)(?:论文|文章|全文|初稿)|\b(?:write|draft).{0,24}(?:paper|manuscript)',positive))
    full=full and not (ctx['read_only'] or (set(ctx['write_targets'])-{'body'} and not re.search('完整.{0,4}论文|整篇论文|撰写全文',positive)) or re.search('只改|只写|只润色|只检查|只核|仅修改|仅写|仅润色|只读|仅检查|只需检查',text))
    refs=bool(re.search(r'核[查对实验]|检查|是否|verify|check',positive) and
        re.search(r'(?:主张|论断|推论|说法).{0,10}(?:原文|支持|依据|证据)|(?:原文|证据).{0,10}(?:支持|论断|主张)|核查(?:主张|论断)|claim.support',positive))
    want_fig=bool(re.search(r'绘图|画图|作图|制图|配图|带有?图|画.{0,4}张图|画.{0,5}(?:折线|散点|柱状|分布|比较|统计)图|数据可视化|(?:带|含|附|有|生成|绘制).{0,6}(?:图表|插图|科研图|统计图|图形)|plot|figures?',positive))
    deny_fig=bool(re.search(r'(?:不|禁止|无需|跳过|别|without|no ).{0,5}(?:带图|带有图|画图|图表|绘图|制图|作图|插图|配图|出图|绘制|plot|figures?)',text))
    want_model=bool(re.search('高级统计|回归|模型拟合|交互作用|方差分析|置信区间|高级分析|logistic|anova|regression',positive))
    deny_model=bool(re.search(r'(?:不|禁止|无需|别|跳过).{0,5}(?:推断|建模|模型|回归|检验|统计)|(?:只|仅)(?:做|要)?描述',text))
    draw=data and want_fig and not deny_fig and not ctx['read_only']
    if data and deny_fig:ids=[n for n in ids if n not in (21,)]
    if refs and 31 not in ids:
        ids.insert(0,31)
    if full and (materials or workflow=='data-paper' or data):
        wanted_review=bool(re.search('综述|meta[ -]?分析|系统评价|prisma|systematic review',positive)) or workflow=='review-paper'
        explicit_research=bool(re.search('实证论文|原创研究|原创论文|研究型论文',positive)) or workflow in ('full-paper','data-paper')
        sysrev=bool(re.search('系统(?:性)?综述|系统评价|meta[ -]?分析|prisma|systematic review',positive))
        infer=len(papers)==1 and not data and not explicit_research and not re.search('叙述|范围综述|narrative',positive)
        inferred=next(iter(papers.values()))['structure'] if infer else ''
        review=sysrev or wanted_review or inferred in ('系统综述','综述')
        if sysrev or inferred=='系统综述':lead=3
        elif review:lead=2 if c['language']!='en' else 22
        else:lead={'cs':5,'humanities':4}.get(c['domain'],1)
        key='review-paper' if review else 'data-paper' if data else 'full-paper'
        plan['guides']=[reg['workflows'][key]['entry']]
        plan['workflow']=key
        plan['guide']=plan['guides'][0]
        ordered=[]
        if data:
            ordered.append(6)
            plan['local_operations']=['data',*plan['local_operations']]
            plan['data_handoff']={'input':[d['filename'] for d in materials if 'data' in d.get('available',[])],
                'stage':'profile_then_describe','output':'独立的新稿，不改原表',
                'order':['核实观察单位与结果列','补齐分组、分层及事件定义','运行 run data，核分母和重复层级',
                         '先写方法与结果，再写引言、讨论、标题与摘要','未交代的试验设计、推断及声明保留待核']}
            plan['notes'].append('数据在本地全表计算。默认只交描述性工作稿，缺字段定义时先做可复核部分。')
        if papers and 'notes' not in available and 'matrix' not in available:ordered.append(11)
        if len(papers)>1 and 'matrix' not in available:ordered.append(12)
        if len(papers)==1 and 12 in ids:plan['notes'].append('仅见一篇全文，先做单篇证据表，暂不宣称跨文献综合。')
        if lead==3:
            repeat=bool(re.search('重新检索|更新检索|新做|从头|重新开展|重新做|新一轮',positive))
            plan['review_mode']='published_review_audit' if inferred=='系统综述' and not repeat else 'protocol_required'
            plan['notes'].append('复核既有汇总不代表重新检索。新综述须独立保存检索及纳排记录。')
        if review and lead==22:plan['notes'].append('英文综述由宿主按证据矩阵分节撰写，22 用于英文表述复核。')
        others=[n for n in ids if n not in (1,2,3,4,5,6,11,12,14,15,16,17,18,19,22,23,24,26,31,32,33,34)]
        ordered.extend(n for n in others if n in (9,10,27,30))
        if draw:
            ordered.extend([21,20])
            others=[n for n in others if n not in (20,21)]
        ordered.append(lead)
        ordered.extend(n for n in others if n not in (9,10,27,30))
        for n in (26,32,31):
            if n==32 and lead==4 and not data and 32 not in ids:continue
            if not re.search({26:r'(?:不|跳过|无需|不必).{0,6}结构',32:r'(?:不|跳过|无需|不必).{0,6}(统计|数字)',31:r'(?:不|跳过|无需|不必).{0,6}(证据|原文|论断)'}[n],text):
                ordered.append(n)
        if re.search('排版|模板|word|latex|套版',positive):
            ordered.append(34 if 'template' in available or 34 in ids else 33)
        ids=ordered
        c['draft_mode']='new_copy'
        plan['notes']=[n for n in plan['notes'] if not n.startswith(('没有明确对应','缺阅读记录时'))]
    elif data and not any(n in ids for n in (14,22,23,24,25,33,34,35,43)):
        if draw or want_model or not ids or 32 in ids or re.search('分析|统计|汇总|读表|检查数据|描述数据',positive):
            plan['local_operations'].insert(0,'data')
            if draw and 21 not in ids:ids.append(21)
            if draw and re.search('图注|图说|legend|caption',positive) and 20 not in ids:ids.append(20)
            if (want_model and not deny_model and 32 not in ids) or not ids:ids.append(32)
            plan['notes']=[n for n in plan['notes'] if not n.startswith('没有明确对应')]
    elif len(papers)>1 and 12 in ids and 11 not in ids and not {'notes','matrix'}&available:
        ids.insert(ids.index(12),11)
    if data and 'data' in plan['local_operations']:
        plan['local_operations']=list(dict.fromkeys(plan['local_operations']))
        plan['analysis_plan']={'guide':reg['planning']['data_analysis'],
             'model':'review_design_first' if want_model and not deny_model else 'descriptive',
             'figures':bool(draw),'assemble':bool(draw and full),'execute':False}
        if want_model and not deny_model:
            plan['notes'].append('先锁定估计目标和独立单位。模型条件不足只做描述或注明假设的敏感性分析。')
        if draw:
            if full:
                plan['data_handoff']['order'][3:3]=['按设计决定是否建模，保留诊断','21 根据统计底表制图，20 核对图注与单位']
            plan['notes'].append('用 run data --figures 生成原图。带图全文还需主笔审定的 --paper 字段稿。')
    if not ids:return
    steps=[]
    for n in dict.fromkeys(ids):
        key=lk[n];v=reg['skills'][key]
        step=previous.get(n) or dict(id=v['id'],skill=key,name=v['name'],mode='只交核查报告' if n in (26,30,31,32) else '按指定范围交付',
                    entry=v['entry'],input=v['input'],output=v['output'],reason=v['use'],boundary=v['boundary'],requires=v['requires'])
        if n==20 and draw and full:step=dict(step,mode='专责图注，不改论文正文')
        if n==11 and papers:step=dict(step,materials=[d['filename'] for d in papers.values()],mode='逐篇精读')
        if n==3 and plan.get('review_mode')=='published_review_audit':step=dict(step,mode='复核现有综述',output='汇总口径、原文定位和不可复现项')
        if n==33 and 'template' not in available and re.search('默认|通用',positive):step=dict(step,mode='内置通用模板')
        steps.append(step)
    plan.update(steps=steps,status='plan')
    if 31 in ids and '主张与证据' not in ctx['checks']:ctx['checks'].append('主张与证据')
