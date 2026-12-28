"""Check matched outcomes and calculate fixed and retrospective choices. No network."""
from pathlib import Path
from collections import Counter
import csv,sys
root=Path(__file__).resolve().parent
def read(name):
    with (root/(name+'.csv')).open(encoding='utf-8-sig',newline='')as f:return list(csv.DictReader(f))
def save(name,rows,dest):
    with (dest/(name+'.csv')).open('w',encoding='utf-8-sig',newline='')as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]))
        w.writeheader()
        for r in rows:w.writerow({k:round(v,10) if isinstance(v,float) else v for k,v in r.items()})
def collect():
    rows=read('pairs');meta=read('runs')
    assert len(rows)==len({(r['suite'],r['model'],r['task'])for r in rows})
    assert sum(r['reason']=='matched' for r in read('screen'))==2*len(meta)
    result=[]
    for r in meta:
        s,m=r['suite'],r['model']
        q=[v for v in rows if v['suite']==s and v['model']==m]
        h=Counter((int(u['pass_A']),int(u['pass_B']))for u in q)
        assert len(q)==int(r['N']) and set(h)<={(0,0),(0,1),(1,0),(1,1)}
        a,b=[int(r['count_'+k])for k in 'AB']
        assert a==h[1,0]+h[1,1] and b==h[0,1]+h[1,1]
        result.append(dict(suite=s,model=m,N=len(q),A=a,B=b,D=b-a,both=h[1,1],A_only=h[1,0],B_only=h[0,1],
           neither=h[0,0],best_model=max(a,b),oracle=a+h[0,1],cost_A=float(r['usd_A']),cost_B=float(r['usd_B'])))
    return result
def summary(rows):
    result=[]
    for s in ('CORE','Sci'):
        xs=[v for v in rows if v['suite']==s];z={k:sum(r[k] for r in xs)for k in list(xs[0])[2:]}
        result.append(dict(suite=s,models=len(xs),**z,B_better=sum(x['D']>0 for x in xs),
             equal=sum(x['D']==0 for x in xs),few_discord=sum(x['A_only']+x['B_only']<=4 for x in xs)))
    return result
if __name__=='__main__':
    dest=Path(sys.argv[1]) if len(sys.argv)>1 else root
    dest.mkdir(exist_ok=True,parents=True)
    xs=collect();save('conditions',xs,dest);save('fixed',summary(xs),dest)
