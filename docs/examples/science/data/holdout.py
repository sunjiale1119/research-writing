"""Finite-population estimates. No model calls. Python 3.10+ standard library."""
from baseline import root, read, save
from pathlib import Path
from math import comb
from statistics import mean
from functools import lru_cache
import sys
@lru_cache(None)
def distribution(n,p,q,m):
    # P(d) for m common training tasks. d = B-only minus A-only events.
    z=n-p-q
    weights={}
    for u in range(min(p,m)+1):
        for v in range(max(0,m-u-z),min(q,m-u)+1):
            weights[u-v]=weights.get(u-v,0)+comb(p,u)*comb(q,v)*comb(z,m-u-v)
    denominator=comb(n,m)
    assert sum(weights.values())==denominator and sum(w*d*n for d,w in weights.items())==m*(p-q)*denominator
    return weights,denominator
def per_model(a,b,p,q,n,m,cut=1):
    D=b-a
    assert D==p-q and 0<m<n
    weights,den=distribution(n,p,q,m)
    wins=sum(w for d,w in weights.items() if d>=cut)
    dw=sum(w*d for d,w in weights.items() if d>=cut)
    prob=wins/den
    cov=(n*dw-m*D*wins)/(den*n)
    assert cov>=0
    remaining=a/n+(wins*D-dw)/(den*(n-m))
    fit=a/n+dw/(den*m)
    mixed=a/n+prob*D/n
    assert abs(remaining-(mixed-cov/(n-m)))<1e-12
    assert abs(fit-mixed-cov/m)<1e-12 and -1e-10<remaining<1+1e-10
    return dict(A=a/n,B=b/n,per_model_best=max(a,b)/n,item_oracle=(a+p)/n,select_B=prob,
                ties=weights.get(0,0)/den,fit=fit,mixture=mixed,depletion=cov/(n-m),test=remaining)
def read_sets():
    rows=read('pairs')
    suites={}
    for r in rows:
        suites.setdefault(r['suite'],{}).setdefault(r['model'],{})[r['task']]=(int(r['pass_A']),int(r['pass_B']))
    return suites
def stats(mp):
    x=list(mp.values())
    return (sum(a for a,b in x),sum(b for a,b in x),x.count((0,1)),x.count((1,0)),len(x))
def evaluate(code,settings,m=None,cut=1,group='all'):
    records=[]
    for name,items in sorted(settings.items()):
        a,b,p,q,n=stats(items)
        train=m if m is not None else n//2
        r=per_model(a,b,p,q,n,train,cut)
        records.append(dict(suite=code,group=group,model=name,N=n,train=train,threshold=cut,
                     A_count=a,B_count=b,B_only=p,A_only=q,**r))
    g=dict(suite=code,group=group,models=len(records),tasks=n,train=train,threshold=cut)
    for k in r:g[k]=100*mean(t[k] for t in records)
    g['fixed_best']=max(g['A'],g['B'])
    g['vs_fixed']=g['test']-g['fixed_best']
    g['vs_A']=g['test']-g['A'];g['vs_B']=g['test']-g['B']
    g['scope_for_matching']=g['per_model_best']-g['fixed_best']
    g['fit_minus_test']=g['fit']-g['test']
    return g,records
def compute(dest):
    suites=read_sets()
    common=set.intersection(*(set(x) for x in suites.values()))
    assert len(common)==8
    curve=[];details=[];sensitivity=[];drops=[]
    for s,sett in suites.items():
        tasks=sorted(next(iter(sett.values())))
        assert all(set(t)==set(tasks) for t in sett.values())
        n=len(tasks)
        for m in range(1,n):
            g,r=evaluate(s,sett,m)
            curve.append(g)
            if m==n//2:details.extend(r)
        for c in (1,0,2):
            sensitivity.append(evaluate(s,sett,cut=c)[0])
        for group,subset in [('common8',common),('common7',common-{x for x in common if x.startswith('Gemini 2.0')})]:
            sensitivity.append(evaluate(s,{k:v for k,v in sett.items() if k in subset},group=group)[0])
        if s=='Sci':
            for omit in [('2',),('74',),('2','74')]:
                sensitivity.append(evaluate(s,{k:{i:z for i,z in v.items() if i not in omit} for k,v in sett.items()},group='omit-'+'-'.join(omit))[0])
        for i in tasks:
            drops.append(evaluate(s,{k:{j:z for j,z in v.items() if j!=i}for k,v in sett.items()},group='drop_item_'+i)[0])
        for model in sett:
            drops.append(evaluate(s,{k:v for k,v in sett.items() if k!=model},group='drop_model_'+model)[0])
    save('curve',curve,dest);save('per_model',details,dest);save('sensitivity',sensitivity,dest);save('leave_out',drops,dest)
    save('headline',[d for d in sensitivity if d['group']=='all' and d['threshold']==1],dest)
if __name__=='__main__':
    dest=Path(sys.argv[1]) if len(sys.argv)>1 else root
    dest.mkdir(exist_ok=True,parents=True)
    compute(dest)
