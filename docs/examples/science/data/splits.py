"""Shared task splits describe variability conditional on these observed binary matrices."""
from holdout import read_sets,stats,root,save
from pathlib import Path
from statistics import mean
import numpy as np
import sys
def replacement(panel,m):
    # Independent empirical training and evaluation. Not a new test dataset.
    vals=[]
    for scores in panel.values():
        a,b,p,q,n=stats(scores)
        dist={0:1}
        for step in range(m):
            nxt={}
            for d,num in dist.items():
                for delta,c in [(1,p),(-1,q),(0,n-p-q)]:
                    nxt[d+delta]=nxt.get(d+delta,0)+num*c
            dist=nxt
        assert sum(dist.values())==n**m
        prob=sum(v for k,v in dist.items() if k>0)/n**m
        vals.append((a+(b-a)*prob)/n*100)
    return mean(vals)
def simulations(dest):
    rows=[]
    for i,(s,pan) in enumerate(read_sets().items()):
        seed=34170+i
        tasks=sorted(next(iter(pan.values())))
        arr=np.array([[pan[m][q] for m in sorted(pan)] for q in tasks],dtype=np.int64)
        n,k,_=arr.shape;m=n//2
        all_votes=arr.sum(axis=0)
        fixed=int(np.argmax(all_votes.sum(axis=0)))
        rng=np.random.Generator(np.random.PCG64(seed))
        diffs=[];combined=[];votes=[]
        for _ in range(50):
            train=np.argpartition(rng.random((1000,n)),m-1,axis=1)[:,:m]
            hist=arr[train].sum(axis=1);test=all_votes-hist
            chosen=np.argmax(hist,axis=2)
            by_model=np.take_along_axis(test,chosen[:,:,None],axis=2).sum(axis=(1,2))
            total=test.sum(axis=1)
            pooled=total[np.arange(len(train)),np.argmax(hist.sum(axis=1),axis=1)]
            ref=total[:,fixed]
            diffs.append(by_model-ref);combined.append(by_model-pooled);votes.append(pooled-ref)
        ref_all=all_votes.sum(axis=0).max()*100/n/k
        for name,values in [('model_vs_fixed',diffs),('model_vs_pooled',combined),('pooled_vs_fixed',votes)]:
            v=np.concatenate(values)*100/((n-m)*k)
            p=np.percentile(v,[5,50,95])
            rows.append(dict(suite=s,comparison=name,draws=len(v),seed=seed,win=int((v>0).sum()),
                tie=int((v==0).sum()),loss=int((v<0).sum()),win_pct=100*float((v>0).mean()),
                mean_pp=float(v.mean()),mcse_pp=float(v.std(ddof=1)/np.sqrt(len(v))),p05=float(p[0]),p50=float(p[1]),p95=float(p[2]),
                independent_empirical_pp=replacement(pan,m)-ref_all if name=='model_vs_fixed'else ''))
    save('splits',rows,dest)
if __name__=='__main__':
    dest=Path(sys.argv[1]) if len(sys.argv)>1 else root
    dest.mkdir(exist_ok=True,parents=True)
    simulations(dest)
