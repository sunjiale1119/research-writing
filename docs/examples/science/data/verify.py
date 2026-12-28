"""Independent of holdout.py, based on fixing one held-out observation.
Usage: python data/verify.py. Reads CSV files; standard library only.
"""
from pathlib import Path
from collections import defaultdict,Counter
from math import comb
from statistics import mean
from functools import lru_cache
import csv,json
if not __debug__: raise RuntimeError('Run without -O')
def read(name):
    with Path(__file__).with_name(name+'.csv').open(encoding='utf-8-sig') as f:
        return list(csv.DictReader(f))
panels={s:defaultdict(dict) for s in ('CORE','Sci')}
for r in read('pairs'):
    d=panels[r['suite']][r['model']]
    a,b=int(r['pass_A']),int(r['pass_B'])
    assert a in (0,1) and b in (0,1) and b-a==int(r['delta_B_A']) and r['task'] not in d
    d[r['task']]=(a,b)
assert len(read('screen'))==82 and Counter(x['reason'] for x in read('screen'))['matched']==56
assert len(read('pairs'))==1440 and len(read('runs'))==28
for r in read('runs'):
    p=panels[r['suite']][r['model']]
    assert len(p)==int(r['N'])
    assert list(map(sum,zip(*p.values())))==[int(r['count_A']),int(r['count_B'])]
common=set(panels['CORE'])&set(panels['Sci'])
assert len(common)==8
@lru_cache(None)
def share(n,p,q,m,cut):
    z=n-p-q
    return sum(comb(p,i)*comb(q,j)*comb(z,m-i-j) for i in range(p+1) for j in range(q+1)
               if i-j>=cut and 0<=m-i-j<=z)/comb(n,m)
def score(d,m,cut):
    c=Counter(d.values())
    n,p,q=len(d),c[0,1],c[1,0]
    # Fix a test task, then select the m calibration tasks from the remaining n-1.
    winB=p*share(n-1,p-1,q,m,cut) if p else 0
    winA=q*(1-share(n-1,p,q-1,m,cut)) if q else 0
    return 100*(c[1,1]+winB+winA)/n
def check(r):
    group=r['group'];panel=panels[r['suite']]
    if group.startswith('common'):
        panel={k:v for k,v in panel.items() if k in common and not (group=='common7' and k.startswith('Gemini 2.0'))}
    if group.startswith('drop_model_'):
        panel={k:v for k,v in panel.items() if k!=group[11:]}
    if group.startswith(('drop_item_','omit-')):
        bad={group[10:]} if group.startswith('drop_item_') else set(group.split('-')[1:])
        panel={k:{t:x for t,x in d.items() if t not in bad} for k,d in panel.items()}
    n=int(r['tasks']);m=int(r['train'])
    assert all(len(v)==n for v in panel.values()) and len(panel)==int(r['models'])
    fixed=max(sum(x[j] for v in panel.values() for x in v.values()) for j in (0,1))*100/(n*len(panel))
    result=mean(score(v,m,int(r['threshold'])) for v in panel.values())
    error=max(abs(result-float(r['test'])),abs(result-fixed-float(r['vs_fixed'])))
    assert error<1e-8,(r,error)
    return error
curves=read('curve')
assert len(curves)==108 and len(read('leave_out'))==138
for suite,n,k in [('CORE',45,19),('Sci',65,9)]:
    panel=panels[suite]
    assert len(panel)==k and len(set(tuple(sorted(d)) for d in panel.values()))==1
    assert sorted(int(r['train']) for r in curves if r['suite']==suite)==list(range(1,n))
error=max(check(r) for r in curves+read('sensitivity')+read('leave_out')+read('headline'))
d=next(v for k,v in panels['CORE'].items() if k.startswith('o3 Medium'))
assert abs(score(d,44,1)*45/100-7)<1e-10
exc=[score(v,22,1)-100*sum(b for a,b in v.values())/45 for k,v in panels['CORE'].items() if k not in common]
assert len(exc)==11 and max(exc)<0 and round(mean(exc),3)==-3.194
# An exact comparison to pooled calibration selection via dynamic programming.
# Count m-subsets by the sum of their task-level B-minus-A differences across configurations.
def unified_score(panel):
    tasks=sorted(next(iter(panel.values())))
    n=len(tasks);m=n//2;k=len(panel)
    delta=[sum(d[t][1]-d[t][0] for d in panel.values()) for t in tasks]
    tab=[Counter() for _ in range(m+1)]
    tab[0][0]=1
    for i,x in enumerate(delta):
        for j in range(min(i+1,m),0,-1):
            for u,count in tab[j-1].items():tab[j][u+x]+=count
    assert sum(tab[m].values())==comb(n,m)
    base=100*sum(a for d in panel.values() for a,b in d.values())/n/k
    pooled=base+100*sum(c*(sum(delta)-v) for v,c in tab[m].items() if v>0)/comb(n,m)/(n-m)/k
    return pooled

exact={}
for suite,panel in panels.items():
    pooled=unified_score(panel)
    m=len(next(iter(panel.values())))//2
    separate=mean(score(d,m,1) for d in panel.values())
    row=next(x for x in read('splits') if x['suite']==suite and x['comparison']=='model_vs_pooled')
    diff=separate-pooled
    assert abs(diff-float(row['mean_pp']))<5*float(row['mcse_pp'])
    exact[suite]={'per_model_pct':separate,'pooled_pct':pooled,'exact_gap_pp':diff,'simulation_pp':float(row['mean_pp']),'simulation_mcse_pp':float(row['mcse_pp'])}

# Validate the comparison to the earlier manuscript on precisely the same model labels.
old = {'CORE': set(), 'Sci': set()}
seen = set()
for row in read('previous'):
    suite = row['suite']
    codes = ('H', 'C') if suite == 'CORE' else ('Z', 'T')
    model, task = row['model'], row['item']
    side = codes.index(row['scaffold'])
    key = (suite, model, task, side)
    assert key not in seen and int(row['pass']) == panels[suite][model][task][side]
    seen.add(key)
    old[suite].add(model)
assert len(seen) == 1540
assert all(models == {m for m in common if not m.startswith('Gemini 2.0')} for models in old.values())

comparisons = set()
for row in read('comparison'):
    suite, group = row['基准'], row['样本']
    members = {'旧版共同7个': old[suite], '目前共同8个': common, '全部': set(panels[suite])}[group]
    panel = {m: panels[suite][m] for m in members}
    m = len(next(iter(panel.values()))) // 2
    count = Counter(pair for values in panel.values() for pair in values.values())
    a, b = count[1, 1] + count[1, 0], count[1, 1] + count[0, 1]
    pairs = sum(count.values())
    assert [int(row[k]) for k in ('配置数', '配对数', 'A通过', 'B通过', '仅B', '仅A', '校准题数')] == [
        len(panel), pairs, a, b, count[0, 1], count[1, 0], m
    ]
    separate = mean(score(d, m, 1) for d in panel.values())
    pooled = unified_score(panel)
    expected = {'逐配置留出率%': separate, '统一选择留出率%': pooled,
                '逐配置相对较优固定_百分点': separate - max(a, b) * 100 / pairs,
                '逐配置相对统一选择_百分点': separate - pooled}
    for name, value in expected.items():
        assert abs(float(row[name]) - value) < 1e-8, (suite, group, name)
    assert (suite, group) not in comparisons
    comparisons.add((suite, group))
assert len(comparisons) == 6
print(json.dumps(dict(curve=108, leave_one_out=138, settings=13, max_error_pp=error,
                      shared_marks=len(seen), comparisons=len(comparisons),
                      excluded_core_vs_B_pp=mean(exc), exact=exact), indent=2))
