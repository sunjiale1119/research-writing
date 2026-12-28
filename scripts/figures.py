"""Two linked scientific figures. Deterministic jitter moves only the categorical coordinate."""
from __future__ import annotations
import hashlib, math, warnings
from collections import defaultdict
import matplotlib as mpl
from matplotlib.figure import Figure
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib import font_manager, ticker
from matplotlib.lines import Line2D
from models import write_json

INK='#1C3546'
TEAL='#006D70'
COPPER='#AF491B'
COLORS=(TEAL,COPPER)
SHAPES=('o','s')
GRID='#DCE5E8'
def font():
    found={f.name for f in font_manager.fontManager.ttflist}
    for name in ('Noto Sans CJK SC','Source Han Sans SC','Microsoft YaHei','PingFang SC','Noto Sans SC','WenQuanYi Zen Hei','SimHei','SimSun'):
        if name in found:return name
    raise ValueError('渲染中文图注需要中文字体，如 Noto Sans CJK SC 或微软雅黑。安装后刷新 Matplotlib 字体缓存。')

def axes(height,rect):
    fig=Figure(figsize=(7.05,height),facecolor='white',dpi=110)
    FigureCanvasAgg(fig)
    ax=fig.add_axes(rect)
    for spine in ax.spines.values():spine.set_visible(False)
    ax.set_axisbelow(True)
    ax.tick_params(axis='both',length=0,pad=6,colors=INK)
    return fig,ax

def export(folder,fig,n,title,caption,alt,source,ident):
    name='fig'+str(n)
    files={}
    with warnings.catch_warnings():
        warnings.filterwarnings('error',message='Glyph .*missing.*')
        try:
            for ext in ('png','svg'):
                target=folder/(name+'.'+ext)
                opts={'Title':title,'Description':alt}
                if ext=='svg':opts.update(Date=None)
                fig.savefig(target,format=ext,dpi=360,metadata=opts,bbox_inches='tight',pad_inches=.09)
                files[ext]={'file':target.name,'sha256':hashlib.sha256(target.read_bytes()).hexdigest()}
        except UserWarning as exc:
            raise ValueError('字体未覆盖图中字符，请更换中文字体或标签。'+str(exc)) from exc
    write_json(folder/(name+'-data.json'),{'analysis_id':ident,'series':source})
    fig.clear()
    return dict(index=n,title=title,caption=caption,alt=alt,source=name+'-data.json',
                analysis_id=ident,files=files,dpi=360)

def key(ax,labels,raw=False):
    handles=[Line2D([],[],marker=SHAPES[i],color=COLORS[i],lw=0,ms=7,label=t) for i,t in enumerate(labels)]
    if raw:handles.append(Line2D([],[],marker='o',mfc='white',mec='#536A78',ms=5,lw=0,label='单条观测'))
    ax.legend(handles=handles,frameon=False,loc='lower left',bbox_to_anchor=(0,1.025),
              ncol=len(handles),borderaxespad=0,handletextpad=.4,handlelength=1.2,columnspacing=1.9)

def rates(series,labels,ci,names):
    n=len(series)
    fig,ax=axes(max(2.55,1.1+.66*n),[.12,.21,.83,.64])
    key(ax,[t if names['group'] in t else names['group']+' '+t for t in labels])
    if names['order']:ax.set_ylabel(names['x'],labelpad=7)
    ax.grid(axis='x',color=GRID,lw=.65)
    hi=max(c.get('ci',[0,c['value']])[1] for r in series for c in r['cells'])
    ax.set_xlim(0,max(hi,1)*1.21)
    ax.set_ylim(n-.55,-.45)
    for i,row in enumerate(series):
        for j,c in enumerate(row['cells']):
            y=i+(j-.5)*.38
            x=c['value']
            left,right=c.get('ci',[x,x])
            if ci:ax.hlines(y,left,right,color=COLORS[j],lw=1.6)
            ax.plot(x,y,SHAPES[j],color=COLORS[j],ms=6.5,mew=.65,mec='white')
            ax.annotate(c['display']+'%',(right,y),xytext=(7,0),textcoords='offset points',va='center',fontsize=10,color=COLORS[j])
        if i+1<n:ax.axhline(i+.5,c=GRID,lw=.65)
    ax.set_yticks(range(n),[r['name'] for r in series])
    ax.xaxis.set_major_locator(ticker.MaxNLocator(6))
    ax.set_xlabel(names['y']+'（%）',labelpad=7)
    return fig

def dots(series,names,rows,index,spec,labels):
    strat=spec['strata']
    raw=defaultdict(list)
    for record in rows:
        key_value=(record[index[strat[0]]] if strat else None,record[index[spec['group']]])
        raw[key_value].append(float(record[index[spec['outcome']]]))
    values=[v for group in raw.values() for v in group]
    n=len(series)
    fig,ax=axes(3.18,[.11,.14,.86,.72])
    ax.grid(axis='y',lw=.65,color=GRID)
    ax.set_xlim(-.5,n-.5)
    key(ax,[names['group']+' '+t+'均值' for t in labels],True)
    plotted=[]
    lo,hi=min(values),max(values)
    pad=(hi-lo or max(1,abs(hi)))
    for i,r in enumerate(series):
        for j,c in enumerate(r['cells']):
            x=i+(j-.5)*.38
            ys=sorted(raw[r['level'],c['group']])
            if len(ys)!=c['n']:raise ValueError('作图分母与估计底表不符')
            # Keep the actual y coordinate, separate close observations deterministically.
            # Keep a separate strip for the mean. Greedy stacking prevents coincident raw dots.
            xs=[]
            center=x-.065
            for t,v in enumerate(ys):
                step=min(.076,n*.021)
                off=next((u for u in (0,-step,step,-2*step,2*step)
                          if all(abs(center+u-xi)>.92*step or abs(v-yi)>.058*pad
                                 for xi,yi in zip(xs[-8:],ys[max(0,t-8):t]))),None)
                xs.append(center+(off if off is not None else (((t*.61803398875+.5)%1)-.5)*.2))
            if len(ys)>4000:raise ValueError('单组超过 4000 个原始点，请改用分布图，不能静默抽样')
            ax.scatter(xs,ys,s=23 if len(ys)<60 else 7,marker=SHAPES[j],facecolors='white',
                       edgecolors=COLORS[j],lw=.9,alpha=.8,zorder=3)
            m=c['value']
            mx=x+.124
            ax.plot(mx,m,SHAPES[j],color=COLORS[j],ms=7,mec='white',mew=.6,zorder=5)
            ax.annotate(c['display'],(mx,m),xytext=(0,7),textcoords='offset points',
                        ha='center',color=COLORS[j],fontsize=9.5)
            plotted.append({'cell':c['id'],'outcomes':ys,'x':xs,'center':mx,'mean':m,'n':len(ys)})
        if i+1<n:ax.axvline(i+.5,c=GRID,lw=.7)
    ax.set_ylim(0 if lo>=0 and lo<.35*pad else lo-.08*pad,hi+.18*pad)
    ax.set_xticks(range(n),[r['name'] for r in series])
    if names['order'] and not all(names['x'] in r['name'] for r in series):
        ax.set_xlabel(names['x'],labelpad=6)
    ax.yaxis.set_major_locator(ticker.MaxNLocator(5))
    ax.set_ylabel(names['y']+('（'+names['unit']+'）' if names['unit'] else ''),labelpad=9)
    return fig,plotted

def forest(series,ci,unit,labels,names):
    n=len(series)
    fig,ax=axes(max(2.12,1.02+.49*n),[.12,.24,.53 if ci else .70,.64])
    l=min([0]+[r.get('ci',[r['delta']])[0] for r in series])
    h=max([0]+[r.get('ci',[r['delta']])[-1] for r in series])
    margin=(h-l or 1)*.11
    ax.set_xlim(l-margin,h+margin)
    ax.set_ylim(n-.5,-.55)
    ax.xaxis.set_major_locator(ticker.MaxNLocator(5))
    ax.grid(axis='x',color=GRID,lw=.65)
    ax.axvline(0,color='#546B79',lw=1.1,ls='--')
    ax.text(1.05,1.01,'差值  [95% CI]' if ci else '差值',transform=ax.transAxes,
            fontsize=9.3,va='bottom',color=INK)
    for i,r in enumerate(series):
        x=r['delta']
        effect=f'{x:.2f}'
        if ci:
            lower,upper=r['ci']
            ax.hlines(i,lower,upper,color=TEAL,lw=1.65)
            ax.plot([lower,upper],[i,i],'|',c=TEAL,ms=7)
            effect+=f'  [{lower:.2f}, {upper:.2f}]'
        ax.plot(x,i,'D',ms=6.8,mfc=TEAL,mec='white',mew=.6)
        ax.text(1.05,i,effect.replace('-','−'),transform=ax.get_yaxis_transform(),va='center',fontsize=10,color=INK)
        if i+1<n:ax.axhline(i+.5,c=GRID,lw=.65)
    ax.set_yticks(range(n),[r['name'] for r in series])
    if names['order'] and not all(names['x'] in r['name'] for r in series[1:]):
        ax.set_ylabel(names['x'],labelpad=6)
    pair=' − '.join(labels)
    if not all(names['group'] in s for s in labels):pair=names['group']+'  '+pair
    ax.set_xlabel(pair+('（'+unit+'）' if unit else ''),labelpad=7)
    return fig

def render(folder,report,rows,index):
    cfg=report['config'];names=cfg['names'];spec=cfg['spec']
    rate=spec['event'] is not None
    ci=report['inferential']
    labels=list(names['groups'].values())
    if any(len(t)>14 for t in labels+list(names['levels'].values())):raise ValueError('请用 --labels 提供短图例与短分层名')
    unit='个百分点' if rate else names['unit']
    allrows=report['rows']
    shown=allrows if rate else allrows[1:] or allrows
    n=str(len(rows))+' '+names['unit_name']
    caveat=names['caption']
    warning='区间假定逐行独立，仅供探索。' if ci and cfg['design']=='exploratory' else ''
    counts={c['n'] for r in shown for c in r['cells']}
    if len(counts)==1:n+='，每组 '+str(next(iter(counts)))+' '+names['unit_name']
    ident=report['analysis_id']
    scope=names['group']+('与'+names['x'] if names['order'] else '')
    alt='；'.join(r['name']+'，'+'、'.join(c['label']+' '+c['display']+names['unit']+' (n='+str(c['n'])+')' for c in r['cells']) for r in shown)
    with mpl.rc_context({'font.family':font(),'font.size':10.5,'axes.labelsize':10.5,'axes.labelcolor':INK,
                         'text.color':INK,'svg.fonttype':'path','svg.hashsalt':ident,'text.parse_math':False,
                         'axes.unicode_minus':True,'axes.formatter.useoffset':False}):
        if rate:
            fig=rates(shown,labels,ci,names)
            data=shown
            title='按'+scope+'分组的'+names['y']
            caption=f'共 {n}。点为观察比例。'+('横线为 Wilson 95% 置信区间。' if ci else '')+warning+caveat
        else:
            fig,data=dots(shown,names,rows,index,spec,labels)
            title='按'+scope+'分组的'+names['y']+'与均值'
            caption=f'共 {n}。空心点为原始值，仅横向错开。右侧实心点及数字表示各组均值。'+caveat
        out=[export(folder,fig,1,title,caption,alt,data,ident)]
        if spec['contrast']:
            chart=forest(shown,ci,unit,labels,names)
            title=(('按'+names['x']+'比较') if names['order'] else '')+names['group']+'间的'+names['y']+('差' if rate else '的均值差')+('与区间估计' if ci else '')
            caption=f'共 {n}。菱形表示'+labels[0]+'减'+labels[1]+'，虚线为零差值。'
            if ci:caption+='横线为'+(' Newcombe 95% 置信区间。' if rate else '未校正多重比较的 Welch 95% 置信区间。')
            caption+=warning+caveat
            alt='；'.join(r['name']+f" 差值 {r['delta']:.2f}"+unit for r in shown)
            out.append(export(folder,chart,2,title,caption,alt,shown,ident))
    return out
