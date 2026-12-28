"""Plot tables computed by holdout.py and splits.py. No external downloads."""
from baseline import read,root
import matplotlib as mpl
mpl.use('Agg')
from matplotlib import pyplot as plt, font_manager
from matplotlib.ticker import MaxNLocator
import sys
from pathlib import Path
dest=Path(sys.argv[1]) if len(sys.argv)>1 else root
dest.mkdir(parents=True,exist_ok=True)
fonts={f.name for f in font_manager.fontManager.ttflist}
face=next(k for k in ['Microsoft YaHei','Noto Sans CJK SC','Source Han Sans SC','PingFang SC','SimHei'] if k in fonts)
ink='#18344A';blue='#215786';rust='#AA461C';teal='#007265';gray='#4E626B';grid='#D0DBDF'
mpl.rcParams.update({'font.family':face,'font.size':10.5,'text.color':ink,'axes.labelcolor':gray,'axes.titlecolor':ink,
 'axes.spines.top':False,'axes.spines.right':False,'axes.spines.left':False,'axes.spines.bottom':False,
 'axes.axisbelow':True,'axes.unicode_minus':False,'xtick.color':gray,'ytick.color':gray,
 'svg.fonttype':'path','svg.hashsalt':'science-rw10','legend.frameon':False})
def save(f,i):
    f.savefig(dest/f'figure{i}.png',dpi=360,facecolor='white')
    f.savefig(dest/f'figure{i}.svg',metadata={'Date':None})
    plt.close(f)
def panels(h,top=.80,bottom=.19):
    f,axes=plt.subplots(1,2,figsize=(7.92,h))
    f.subplots_adjust(left=.080,right=.979,bottom=bottom,top=top,wspace=.25)
    for ax,lab in zip(axes,['（a）CORE-Bench Hard','（b）SciCode']):
        ax.grid(axis='y',color=grid,lw=.7,ls=':')
        ax.tick_params(length=0,pad=5,labelsize=9.6)
        ax.set_title(lab,loc='left',fontweight='bold',fontsize=11.5,pad=8)
    return f,axes
def rows(name,s):return [x for x in read(name)if x['suite']==s]
f,axes=panels(3.46,.789,.185)
for ax,s in zip(axes,['CORE','Sci']):
    rs=rows('curve',s);n=len(rs)+1;m=n//2
    x=[int(r['train']) for r in rs]
    ax.hlines(0,1,n-1,color=ink,lw=1)
    ax.axvline(m,ls=(0,(3,4)),color='#879BA5',lw=.95)
    for k,typ,c,lbl,mark in [('fit','--',rust,'校准题','s'),('test','-',blue,'留出题','o')]:
        y=[float(r[k])-float(r['fixed_best']) for r in rs]
        ax.plot(x,y,typ,color=c,lw=1.8,label=lbl)
        ax.plot(m,y[m-1],marker=mark,mfc='white',mec=c,mew=1.7,ms=6.3)
        ax.annotate(f'{y[m-1]:+.2f}',(m,y[m-1]),xytext=(6,7 if k=='fit' else -13),textcoords='offset points',color=c,fontsize=10,weight='bold')
    ax.set_xlim(.7,n-.7)
    if s=='CORE':ax.set(ylim=(-6.35,10.10),yticks=[-5,0,5,10],xticks=[1,10,22,33,44])
    else:ax.set(ylim=(-.35,2.07),yticks=[0,.5,1,1.5,2],xticks=[1,16,32,48,64])
    ax.set_xlabel('用于选择框架的题数',labelpad=4,fontsize=10)
axes[0].set_ylabel('相对固定基准的差值（百分点）',labelpad=5,fontsize=9.5)
f.legend(*axes[0].get_legend_handles_labels(),loc='upper center',ncol=2,fontsize=10,bbox_to_anchor=(.53,1.028))
save(f,1)
f,axes=panels(3.14,.83,.208)
for ax,s in zip(axes,['CORE','Sci']):
    r=rows('per_model',s); fixed='B' if s=='CORE'else 'A'
    rr=sorted([100*(float(t['test'])-float(t[fixed])) for t in r])
    xx=range(1,len(rr)+1)
    ax.bar(xx,rr,color=[teal if v>0 else rust for v in rr],width=.72)
    ax.axhline(0,color=ink,lw=.9)
    ax.set_xlim(.28,len(rr)+.72)
    for i,v in enumerate(rr):
        if abs(v)<1e-7:ax.plot(i+1,0,'o',mfc='white',mec=gray,ms=4)
        if i in [0,len(rr)-1]:
            ax.text(i+1+(.38 if i==0 else -.38),v+(.3 if s=='CORE' else .08)*(1 if v>0 else -1),f'{v:+.2f}',ha='center',va='bottom' if v>0 else 'top',color=ink,fontsize=9.5)
    ax.set_xlabel('模型配置序号（按差值排序）',fontsize=9.6)
    ax.set_xticks([1,5,10,15,19] if s=='CORE' else [1,3,5,7,9])
    ax.set_ylim((-10,16.8)if s=='CORE'else (-2.65,3.55))
axes[0].set_ylabel('留出差值（百分点）',fontsize=10)
save(f,2)
f,axes=panels(3.42,.798,.221)
for ax,s in zip(axes,['CORE','Sci']):
    group=rows('leave_out',s)
    for j,pfx in enumerate(['drop_model','drop_item']):
        ds=sorted(float(z['vs_fixed'])for z in group if z['group'].startswith(pfx))
        ax.plot([j-.32,j+.32],[0,0],color=gray,lw=1)
        x=[j+(i/(len(ds)-1)-.5)*.49 for i in range(len(ds))]
        ax.scatter(x,ds,color=blue if j==0 else teal,s=17,alpha=.92,marker='o'if j==0 else 's')
        for i,k,align in [(0,-1,'top'),(-1,1,'bottom')]:
            ax.annotate(f'{ds[i]:+.3f}',(x[i],ds[i]),xytext=(0,4*k),textcoords='offset points',va=align,ha='center',fontsize=9.3)
    ax.axhline(0,color=ink,lw=.9)
    ax.axhline(float(rows('headline',s)[0]['vs_fixed']),ls='--',color=rust,lw=1.3)
    ax.set(xlim=(-.52,1.52),xticks=[0,1],xticklabels=['逐一删配置','逐一删任务'])
    if s=='CORE':ax.set(ylim=(-3.25,.20),yticks=[-3,-2,-1,0])
    else:ax.set(ylim=(-.18,.61),yticks=[-.1,0,.2,.4,.6])
axes[0].set_ylabel('重算后的差值（百分点）',fontsize=10)
f.text(.5,.062,'橙色虚线为完整样本结果，实线为两种方案得分相同。',fontsize=9.5,ha='center',color=gray)
save(f,3)
