"""Read saved public HAL tables and task maps using only Python's standard library."""
from pathlib import Path
import csv,re,json,sys,html
root=Path(__file__).resolve().parent
src=Path(sys.argv[1]) if len(sys.argv)>1 else root.parent/'evidence'
dest=Path(sys.argv[2]) if len(sys.argv)>2 else root
dest.mkdir(parents=True,exist_ok=True)
def save(name,rows):
    with (dest/name).open('w',encoding='utf-8-sig',newline='')as h:csv.writer(h).writerows(rows)
def clean(col):
    return ' '.join(html.unescape(re.sub('<[^>]+>','',col)).split())
out=[['suite','model','task','pass_A','pass_B','delta_B_A']]
run=[['suite','model','N','count_A','count_B','pct_A','pct_B','usd_A','usd_B','label_A','label_B']]
screen=[['suite','rank','scaffold','model','runs','reason']]
for suite,filename,N,f,g in [('CORE','corebench_hard',45,'HAL Generalist Agent','CORE-Agent'),
                             ('Sci','scicode',65,'Scicode Zero Shot Agent','Scicode Tool Calling Agent')]:
    text=(src/(filename+'.html')).read_text('utf8')
    hm=json.JSONDecoder().raw_decode(text.split("const heatmap_data = JSON.parse('")[1])[0]['data'][0]
    assert len(set(hm['x']))==len(hm['x'])==N
    scores=dict(zip(hm['y'],hm['z']))
    assert len(scores)==len(hm['y'])
    rows={}
    for row in re.findall('<tr[^>]*>(.*?)</tr>',text,re.S):
        cols=[clean(s)for s in re.findall('<td[^>]*>(.*?)</td>',row,re.S)]
        if not cols or not cols[0].isdigit():continue
        rank,agent,m,verified,pct,cost,runs=cols[:7]
        agent=agent.replace('Pareto optimal','').strip()
        reason='other framework' if agent not in (f,g) else 'not single' if runs!='1' else 'not verified' if '✓' not in verified else ''
        screen.append([suite,rank,agent,m,runs,reason])
        if reason:continue
        zz=scores[agent+' ('+m+')']
        assert len(zz)==N and set(zz)<={0.,1.}
        pct=float(pct.split('%')[0])
        assert abs(sum(zz)/N*100-pct)<.0051
        assert (m,agent) not in rows
        rows[m,agent]=(list(map(int,zz)),pct,float(cost.split()[0].strip('$')))
    models=sorted({m for m,t in rows if (m,f) in rows and (m,g) in rows})
    for line in screen:
        if line[0]==suite and not line[-1]:line[-1]='matched' if line[3] in models else 'unpaired'
    for m in models:
        (a,pa,ca),(b,pb,cb)=rows[m,f],rows[m,g]
        out.extend([suite,m,i,x,y,y-x] for i,x,y in zip(hm['x'],a,b))
        run.append([suite,m,N,sum(a),sum(b),pa,pb,ca,cb,f,g])
    print(suite,len(models),'settings',N,'tasks',len(models)*N,'pairs')
save('pairs.csv',out);save('runs.csv',run);save('screen.csv',screen)
