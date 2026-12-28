"""Auditable two-group analyses. No user formula, code evaluation or implicit inference."""
from __future__ import annotations
import hashlib, json, math, platform, re
from importlib.metadata import version
from pathlib import Path

def write_json(path,obj):
    path.write_text(json.dumps(obj,ensure_ascii=False,indent=2,allow_nan=False)+'\n',encoding='utf8')

def load_spec(path,trace):
    if path.stat().st_size>2**20:raise ValueError('JSON 说明超过 1 MiB')
    raw=path.read_bytes()
    if not any(z['name']==path.name and z['sha256']==hashlib.sha256(raw).hexdigest() for z in trace['inputs']):
        raise ValueError('执行期间说明文件发生了变化')
    v=json.loads(raw.decode('utf-8-sig'))
    if not isinstance(v,dict):raise ValueError('说明文件须为 JSON 对象')
    return v

def label(value):
    value=str(value)
    if not value.strip() or len(value)>48 or re.search(r'[\x00-\x1f$\\]',value):
        raise ValueError('名称太长、为空或含控制符，请在 --labels 指定简短标签')
    return value

def levels(a,o,meta):
    if set(meta)-{'outcome','group','strata','groups','levels','order','unit_name','caption'}:
        raise ValueError('--labels 含未知字段，见 references/analysis.md')
    if not o.group or len(o.strata)>1:raise ValueError('当前制图和模型支持一个两水平组别及至多一个分类分层')
    group=o.group
    strata=o.strata[0] if o.strata else None
    available=sorted({g['where'][group] for g in a['groups'] if group in g['where']})
    groups=o.contrast or available
    if len(available)!=2 or len(groups)!=2:raise ValueError('两组模型和对比图需恰有两个组，不能忽略其他组')
    choices=sorted({g['where'][strata] for g in a['groups'] if strata and strata in g['where']})
    order=meta.get('order',choices)
    if not isinstance(order,list) or sorted(order)!=choices or len(choices)>12:
        raise ValueError('请逐一指定全部分层水平的顺序，最多 12 层，不得重复')
    if strata and len(choices)<2:raise ValueError('分层列至少要有两个水平，或直接省略 --strata')
    names={}
    for k,items in [('groups',groups),('levels',order)]:
        custom=meta.get(k,{})
        if not isinstance(custom,dict) or set(custom)-set(items):raise ValueError('标签不对应当前组别或层次')
        names[k]={z:label(custom.get(z,z)) for z in items}
        if len(set(names[k].values()))!=len(items):raise ValueError('组别或分层标签不得重名')
    rate=a['metric']=='proportion'
    endpoint=o.outcome+(' = '+o.event if rate else '')
    return {**names,'order':order,'pair':groups,'x':label(meta.get('strata',strata or '总体')),
            'y':label(meta.get('outcome',endpoint)),'group':label(meta.get('group',group)),
            'unit_name':label(meta.get('unit_name','条记录')),'unit':'%' if rate else label(o.unit) if o.unit else '',
            'caption':label(meta['caption']) if 'caption' in meta else '', 'ordered':'order' in meta}

def summaries(a,o,names):
    rate=a['metric']=='proportion'
    pair=names['pair']
    if o.model and not o.contrast:raise ValueError('建模前用 --contrast 确认比较方向')
    if o.model:
        if o.design not in ('exploratory','independent'):
            raise ValueError('请明确设计。配对、重复、聚类不能套用独立样本模型。可先省略 --model 做描述图。')
        if rate!=(o.model=='logistic'):raise ValueError('logistic 需二分类和 --event，factorial 需数值结局且不传 --event')
        if o.model=='factorial' and not o.strata:raise ValueError('两因素交互需要 --strata')
        from statsmodels.stats.proportion import proportion_confint,confint_proportions_2indep
    rows=[]
    for key in [None]+names['order']:
        cond={o.strata[0]:key} if key is not None else {}
        cells=[]
        for level in pair:
            g=next((g for g in a['groups'] if g['where']=={**cond,o.group:level}),None)
            if g is None:raise ValueError('组别与分层组合缺失，保留描述底表，不作完整对比图或模型')
            val=float(g['percent' if rate else 'mean'])
            rec={'id':g['id'],'group':level,'label':names['groups'][level],'n':g['n'],'value':val,'display':g['display']}
            if rate:rec.update(events=g['events'])
            else:rec.update(sd=float(g['sd']) if g['sd'] is not None else None)
            if o.model and rate:
                if g['events'] in (0,g['n']):raise ValueError('出现零事件或全事件单元，存在分离风险，停止常规回归')
                rec['ci']=[100*float(x) for x in proportion_confint(g['events'],g['n'],method='wilson')]
            if o.model and not rate and (rec['n']<2 or rec['sd']==0):
                raise ValueError('每个单元至少需两条有变异的记录才能进行本组稳健性分析')
            cells.append(rec)
        l,r=cells
        d=next((v for v in a['contrasts'] if v['where']==cond),None)
        row={'level':key,'name':names['levels'][key] if key is not None else '总体',
             'cells':cells,'delta':float(d['delta']) if d else l['value']-r['value']}
        if d:row['display']=d['display']
        if o.model and rate:
            row['ci']=[float(x)*100 for x in confint_proportions_2indep(l['events'],l['n'],r['events'],r['n'],
                              compare='diff',method='newcomb')]
        rows.append(row)
    return rows

def fit(o,rows,index,names,report):
    import numpy as np
    import scipy.stats as st
    import statsmodels.api as sm
    from statsmodels.stats.multitest import multipletests
    rate=o.model=='logistic'
    y=[r[index[o.outcome]] for r in rows]
    if rate and len(set(y))!=2:raise ValueError('二元回归只接收两个实际结局水平，请核实事件和缺失码')
    y=np.asarray([x==o.event for x in y] if rate else y,dtype=float)
    if not np.isfinite(y).all():raise ValueError('模型结局含非有限数')
    left=names['pair'][0]
    g=np.array([r[index[o.group]]==left for r in rows],float)
    z=names['order']
    cols=[np.array([r[index[o.strata[0]]]==lev for r in rows],float) for lev in z[1:]]
    small=np.column_stack([np.ones(len(y)),g,*cols])
    full=np.column_stack([small,*[g*c for c in cols]])
    if np.linalg.matrix_rank(full)!=full.shape[1] or len(y)<=full.shape[1]:raise ValueError('模型设计矩阵秩不足或无残差自由度')
    info={'n':len(y),'model':o.model,'df_interaction':len(cols),'reference_group':names['pair'][1],
          'reference_stratum':z[0] if z else None,'included_columns':[o.outcome,o.group,*o.strata],
          'independent_rows_assumed':True,'interval_level':0.95,'interaction_scale':'log odds' if rate else 'mean',
          'model_spec':'1 + group'+(' + stratum + group:stratum' if z else '')}
    cells=report['rows'][1:] or report['rows']
    if rate:
        def glm(x):
            m=sm.GLM(y,x,family=sm.families.Binomial()).fit(maxiter=100,tol=1e-10)
            if not m.converged or not np.isfinite(m.bse).all():raise ValueError('回归未收敛或标准误不可估')
            return m
        simple=glm(small)
        info.update(odds_ratio=float(math.exp(simple.params[1])),or_ci=np.exp(simple.conf_int()[1]).tolist(),
            log_or=float(simple.params[1]),se=float(simple.bse[1]),p=float(simple.pvalues[1]),
            or_model='1 + group'+(' + stratum' if z else ''),converged=True,
            intervals='Wilson (group), Newcombe (percentage point difference), Wald (OR)')
        if z:
            broad=glm(full)
            lr=max(0.,2*float(broad.llf-simple.llf))
            info.update(lr=lr,p_interaction=float(st.chi2.sf(lr,len(cols))))
        if any(min(c['events'],c['n']-c['events'])<5 for row in cells for c in row['cells']):
            report['cautions'].append('有单元事件或非事件数低于 5，渐近近似可能较差。')
    else:
        fullfit=sm.OLS(y,full).fit()
        reduced=sm.OLS(y,small).fit()
        f,p,df=fullfit.compare_f_test(reduced)
        ssi=float(reduced.ssr-fullfit.ssr)
        k=len(cols)
        weights=np.eye(full.shape[1])[-k:]
        robust=fullfit.get_robustcov_results(cov_type='HC3').f_test(weights)
        info.update(f=float(f),p_interaction=float(p),df_resid=int(fullfit.df_resid),ss_interaction=ssi,
            ss_resid=float(fullfit.ssr),partial_eta2=ssi/(ssi+float(fullfit.ssr)),
            hc3_f=float(robust.fvalue),hc3_p=float(robust.pvalue),
            max_leverage=float(fullfit.get_influence().hat_matrix_diag.max()),
            sd_ratio=max(c['sd'] for row in cells for c in row['cells'])/min(c['sd'] for row in cells for c in row['cells']),
            intervals='Welch t (unadjusted by level), Holm-adjusted two-sided p')
        for row in cells:
            a,b=row['cells']
            u,v=[c['sd']**2/c['n'] for c in (a,b)]
            d=(u+v)**2/(u*u/(a['n']-1)+v*v/(b['n']-1))
            se=math.sqrt(u+v)
            w=float(st.t.ppf(.975,d)*se)
            row.update(ci=[row['delta']-w,row['delta']+w],welch_df=d,
                       p=float(2*st.t.sf(abs(row['delta']/se),d)))
        for c,p in zip(cells,multipletests([c['p'] for c in cells],method='holm')[1]):
            c['holm_p']=float(p)
        if info['sd_ratio']>2:report['cautions'].append('组内标准差差异较大，比较经典 F 与 HC3 结果，检查残差。')
        if (info['hc3_p']<.05)!=(info['p_interaction']<.05):
            report['cautions'].append('两种交互检验在 0.05 两侧，结论对方差假定敏感，必须同时报告。')
    return info

def execute(o,a,rows,index,folder,trace):
    if o.design=='independent' and o.model and any('行号有重复' in t for t in a['warnings']):
        raise ValueError('行号重复，不能直接宣称独立。请核实重复层级。')
    if o.model and a['included']>200000:raise ValueError('内置回归最多 20 万条，请使用专门分析环境')
    names=levels(a,o,load_spec(o.labels,trace) if o.labels else {})
    summary=summaries(a,o,names)
    config={'data':a['source_sha256'],'sheet':a.get('sheet'),'spec':a['spec'],'model':o.model,'design':o.design,
            'encoding':o.encoding,'delimiter':o.delimiter,'missing':o.missing,'names':names,'version':trace['version']}
    fingerprint=hashlib.sha256(json.dumps(config,sort_keys=True,ensure_ascii=False).encode()).hexdigest()
    report={'analysis_id':fingerprint,'config':config,'rows':summary,'cautions':[],'analysis':None,
            'environment':{'python':platform.python_version()},'inferential':bool(o.model)}
    if o.model:
        for pkg in ('numpy','scipy','statsmodels'):report['environment'][pkg]=version(pkg)
        report['analysis']=fit(o,rows,index,names,report)
        report['cautions'].insert(0,'以行独立为工作假设，未作配对、重复或聚类校正。')
        if o.design=='exploratory':
            report['cautions'].insert(0,'探索性敏感性分析。独立性未经证实，区间和检验不可作为确证结论。')
        trace['steps'].append({'local_check':'estimate-'+o.model,'status':'done','design':o.design})
    if o.figures:report['environment']['matplotlib']=version('matplotlib')
    if o.paper or (o.word and o.figures and o.contrast):report['environment']['python-docx']=version('python-docx')
    trace['warnings'].extend(c for c in report['cautions'] if not c.startswith('以行独立'))
    trace['checks'].update(analysis_id=fingerprint,stage='model' if o.model else 'descriptive',design=o.design)
    write_json(folder/'estimates.json',report)
    write_json(folder/'values.json',tokens(a,report))
    if o.figures:
        import figures
        drawings=figures.render(folder,report,rows,index)
        write_json(folder/'figures.json',drawings)
        trace['steps'].append({'local_check':'plot-from-estimates','status':'done','count':len(drawings)})
        if o.paper:
            import article
            article.assemble(folder,report,drawings,a,load_spec(o.paper,trace),trace)
        elif o.word and o.contrast:
            import article
            article.results_only(folder,report,drawings,a,trace)


def tokens(a,report):
    values={'N':str(a['included']),'excluded':str(a['excluded_incomplete'])}
    for item in a['groups']:
        for k in ('n','events','display','sum','min','max','median'):
            if k in item:values[item['id']+'.'+k]=str(item[k])
        if item.get('sd') is not None:values[item['id']+'.sd']=f"{float(item['sd']):.2f}"
    for i,r in enumerate(report['rows']):
        pre=f'R{i}.'
        values[pre+'delta']=r.get('display',format(r['delta'],'.2f'))
        if 'events' in r['cells'][0]:
            left,right=r['cells']
            values[pre+'event_gap']=str(left['events']-right['events'])
            if right['events']:values[pre+'relative']=format(100*(left['events']*right['n']/(right['events']*left['n'])-1),'.2f')
        if 'ci' in r:
            for k,v in zip(('lo','hi'),r['ci']):values[pre+k]=f'{v:.2f}'
        for k in ('p','holm_p'):
            if k in r:values[pre+k]=f"{r[k]:.3g}"
    for k,v in (report['analysis'] or {}).items():
        if isinstance(v,(float,int)) and not isinstance(v,bool):
            values['M.'+k]=str(v) if isinstance(v,int) else format(v,'.4g' if 'p'==k or k.startswith('p_') or k.endswith('_p') else '.3f')
        if k=='or_ci':
            values['M.or_lo'],values['M.or_hi']=[f'{x:.3f}' for x in v]
    return {k:v.replace('-','−') for k,v in values.items()}
