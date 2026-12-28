"""Behavioral tests on synthetic records. Run with the optional analysis dependencies."""
import contextlib,io,json,sys,tempfile
from pathlib import Path
from zipfile import ZipFile
pkg=Path(sys.argv[1]).resolve()
sys.path.insert(0,str(pkg/'scripts'))
import dispatch,quality
tests=[]
def check(label,passed):
    assert passed,label
    tests.append(label)
def cli(args):
    sys.argv=['dispatch.py']+list(map(str,args))
    target=io.StringIO()
    with contextlib.redirect_stdout(target):code=dispatch.main()
    assert code in (0,3)
    return json.loads(target.getvalue())
def load(path):
    return json.loads(path.read_text(encoding='utf8'))
with tempfile.TemporaryDirectory() as tmp:
    d=Path(tmp)
    data=d/'groups.csv'
    data.write_text('id,arm,site,y,binary\n'+'\n'.join(
        f'{i*8+j*4+h+1},{g},{s},{v+i+j*h},{int(h<=i+1)}'
        for i,g in enumerate(['P','Q']) for j,s in enumerate(['z','a']) for h,v in enumerate([1,3,4,7]))+'\n17,P,a,NA,0\n',encoding='utf8')
    calls=0
    def run(*flags,source=data,match=None):
        global calls
        calls+=1;out=d/f'out{calls}'
        try:t=cli(['run','data','--input',source,*flags,'--out',out])
        except ValueError as exc:
            if not match or match not in str(exc):raise
            assert load(out/'trace.json')['status']=='error'
            assert not (out/'result/paper.docx').exists()
            return True
        assert not match and t['status'] in ('done','needs-review')
        return out/'result'
    def plan(t):
        p=cli(['plan','--task',t,'--material',data])
        return [int(i['id']) for i in p['steps']],p
    ids,pr=plan('把实验数据写成一篇带图表的完整论文，做高级统计分析')
    check('绘图和图注只调一次，主笔唯一',ids==[6,21,20,1,26,32,31] and len(pr['routing']['owners'])==1)
    check('绘图计划不冒充执行',pr['analysis_plan']['model']=='review_design_first' and not pr['executed'])
    check('只要求一张图',plan('只画一张图')[0]==[21])
    check('仅配图不推断',plan('直接从实验数据写论文并配图')[1]['analysis_plan']['model']=='descriptive')
    check('禁止绘图',21 not in plan('写一篇实验论文，不要画图')[0])
    check('否定回归',plan('只画图，不用回归')[1]['analysis_plan']['model']=='descriptive')
    check('只查不改',plan('只检查统计，不要重新绘图')[1]['constraints']['read_only'])
    check('记录与完整记录的计数对象相符',[x.unit for x in quality.anchors('54 条完整记录')]==['record'])
    base=['--outcome','y','--group','arm','--strata','site','--contrast','P','Q']
    fit=base+['--model','factorial']
    case=fit+['--design','exploratory']
    binary=['--outcome','binary','--event','1','--group','arm','--contrast','P','Q','--model','logistic','--design','independent']
    for tag in ['paired','repeated','clustered']:
        check('拒绝独立样本模型遇到 '+tag,run(*fit,'--design',tag,match='配对'))
    check('设计不明确不推断',run(*fit,match='明确设计'))
    check('模型和结局冲突',run(*base,'--model','logistic','--design','independent',match='二分类'))
    check('缺少结局不建模',run('--model','factorial',match='指定 --outcome'))
    check('缺少方向不建模',run(*base[:-3],'--model','factorial','--design','independent',match='确认比较方向'))
    check('缺少第二个因素',run(*base[:4],*base[-3:],'--model','factorial','--design','independent',match='两因素'))
    bad=d/'bad.json';bad.write_text('{"order":["a","a"]}',encoding='utf8')
    check('分层次序不可重复',run(*case,'--labels',bad,match='水平的顺序'))
    zero=d/'zero.csv';zero.write_text('arm,binary\nP,0\nP,1\nQ,0\nQ,0\n')
    check('完全或准分离拒绝',run(*binary,source=zero,match='分离'))
    zero.write_text('arm,binary\nP,0\nP,1\nQ,0\nQ,1\nQ,2\n')
    check('多水平结局拒绝常规二元回归',run(*binary,source=zero,match='两个实际结局水平'))
    zero.write_text(data.read_text().replace('P,z,','P,a,'))
    check('不静默丢弃缺失组合',run(*case,source=zero,match='组合缺失'))
    zero.write_text(data.read_text()+'18,Z,z,100,1\n')
    check('不静默丢弃多余组',run(*case,source=zero,match='恰有两个组'))
    rep=run(*binary)
    test=load(rep/'estimates.json')
    check('无分层的逻辑回归',test['analysis']['n']==17 and 'lr' not in test['analysis'])
    check('未要求作图时不生成图',not (rep/'figures.json').exists())
    empty=run(*base,'--figures','--word')
    check('仅画描述图不展示推断区间',not load(empty/'estimates.json')['inferential'] and not any('区间' in f['caption'] for f in load(empty/'figures.json')))
    check('纯表图文 Word',len([n for n in ZipFile(empty/'illustrated-results.docx').namelist() if n.startswith('word/media/')])==2)
    caption=d/'labels.json';caption.write_text('{"order":["z","a"],"caption":"额外说明。"}',encoding='utf8')
    run_args=[*case,'--labels',caption,'--figures']
    r=run(*run_args)
    f,g=load(r/'figures.json')
    z=load(r/'estimates.json')
    check('图注补充不覆盖假设',all(x in g['caption'] for x in ('独立','探索','额外说明')))
    check('原始点图不附区间警示','区间' not in f['caption'])
    check('图保留字段含义','site' in f['title'] and 'arm' in g['title'])
    check('指定次序切实生效',[row['level'] for row in z['rows']]==[None,'z','a'])
    check('仅按选中列排除缺失',z['analysis']['n']==16 and load(r/'analysis.json')['excluded_incomplete']==1)
    check('自动报告模型、稳健性与多重比较',all(key in z['analysis'] for key in ('f','partial_eta2','hc3_f')) and 'holm_p' in z['rows'][1])
    check('图源中逐点数量守恒',sum(len(g['outcomes']) for g in load(r/'fig1-data.json')['series'])==16)
    check('PNG 与矢量图成对导出',all((r/v['files'][ext]['file']).stat().st_size>500 for v in (f,g) for ext in ('svg','png')))
    paper=d/'paper.json';paper.write_text('{"analysis_id":"stale"}')
    check('旧稿不允许绑定到新数据',run(*run_args,'--paper',paper,match='不匹配'))
    import article
    check('阻止错误的数据来源重用',run(*base[:6],'--contrast','Q','P','--model','factorial','--design','exploratory') and z['analysis_id']!=load(d/f'out{calls}/result/estimates.json')['analysis_id'])
    try:article.prepare(load(r/'analysis.json'),z,[1,2],{'analysis_id':z['analysis_id'],'title':'{{G999.events}}'})
    except ValueError as exc:check('未定义数值引用被拦截','未知数值' in str(exc))
    else:raise AssertionError('unbound values not rejected')
print(json.dumps({'passed':len(tests),'cases':tests},ensure_ascii=False,indent=2))
