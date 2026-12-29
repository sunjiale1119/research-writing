"""Topic-only routing and forward handoffs. All fixtures are temporary and offline."""
import hashlib, contextlib, io, json, sys, tempfile
from pathlib import Path
pkg=Path(sys.argv[1] if len(sys.argv)>1 else Path(__file__).parents[1]).resolve()
sys.path.insert(0,str(pkg/'scripts'))
import dispatch

def cli(*args):
    sys.argv=['dispatch.py',*map(str,args)]
    stream=io.StringIO()
    with contextlib.redirect_stdout(stream):
        assert dispatch.main()==0
    return json.loads(stream.getvalue())

def verify(label,ok):
    assert ok,label
    passed.append(label)

def refused(label,*args):
    try:cli(*args)
    except (ValueError,OSError):
        verify(label,True)
        return
    raise AssertionError(label)

def plan(task,*args):
    return cli('plan','--task',task,*args)

def ids(p):return [int(v['id']) for v in p['steps']]
passed=[]
t='你以大模型科学能力评测这个为题写一篇论文，用那个skill'
p=plan(t)
verify('仅原话确定题目与唯一主笔',p['topic_plan']['topic']=='大模型科学能力评测' and
       p['routing']['owners']==['science-research-writing'] and not p['executed'])
verify('取证在前，核查在后',ids(p)==[6,9,27,30,11,12,8,7,21,20,1,41,26,32,31])
verify('仅定量步骤带条件',[int(s['id']) for s in p['steps'] if s.get('when')]==[21,20,32])
verify('没有越权编辑',p['constraints']['editable_fields']==[] and p['constraints']['draft_mode']=='new_copy')
for request,lead in [('围绕降雨径流写一篇中文综述',2),('请以《降雨径流》为题写一篇系统综述',3),
                     ('写一篇关于城市照明的论文',1),('题目：区域史料。写一篇人文社科论文。',4),
                     ('以图学习为题写一篇机器学习论文',5),('Write a paper on urban transport.',1)]:
    q=plan(request)
    if '综述' in request and '系统综述' not in request:
        verify(request,q['status']=='clarify' and q['clarification']['blocking'] and not q['steps'])
    elif '系统综述' in request:
        verify(request,q['status']=='clarify' and q['clarification']['blocking'] and not q['steps'])
    else:
        verify(request,q['topic_plan']['writer']==str(lead).zfill(2) and len(q['routing']['owners'])==1)
base='以城市热岛为题写一篇论文'
for tail in ['，不联网','，不要检索','，禁止使用外部资料','，先等我确认再检索','，仅依据我给的文献','，仅限使用我给的资料','，只允许使用附件']:
    verify(tail,not set(ids(plan(base+tail)))&{9,10,11,21,20,31})
for s in ['不要'+base,'如何'+base+'？',base+'，只给提纲',base+'的摘要',base+'，仅润色英文摘要',base+'，我有实验数据',base+'，只读检查']:
    verify(s,'topic_plan' not in plan(s))
verify('限制图片',not {20,21}&set(ids(plan(t+'，不要画图'))))
verify('原手动入口保留',ids(cli('plan','--skill','01'))==[1])
verify('离线覆盖',ids(plan(t,'--offline'))==[6])
for suffix in ['Do not use external sources.', 'Wait for approval before writing.']:
    q=plan('Write a paper on evolution of languages. '+suffix)
    verify(suffix,ids(q)==[6] and q['topic_plan']['topic']=='evolution of languages')
verify('英文问法','topic_plan' not in plan('How do I write a paper on renewable energy?'))
verify('只读覆盖','topic_plan' not in plan(t,'--read-only'))
verify('关闭模拟审稿',41 not in ids(plan(base+'，不用模拟审稿')) and 31 in ids(plan(base+'，不用模拟审稿')))
verify('保留一次独立模拟审稿',ids(plan(base+'，写完模拟审稿')).count(41)==1)
for adj in ['有深度的','深入的','更有深度的','有一定深度的','高质量的']:
    q=plan('以城市热岛为题写一篇'+adj+'论文')
    verify(adj,q['topic_plan']['topic']=='城市热岛' and ids(q)==ids(p))
for tail in ['不要跳过模拟同行评审','请不要省略模拟审稿','不用排版，模拟同行评审照常进行']:
    verify(tail,41 in ids(plan(base+'，'+tail)))
for tail in ['不模拟审稿','免做模拟审稿','不需要做模拟外审','模拟审稿环节跳过','不需要再进行模拟同行评审']:
    verify(tail,41 not in ids(plan(base+'，'+tail)))
with tempfile.TemporaryDirectory() as tmp:
    path=Path(tmp)
    for numeric in (False,True):
        d=path/str(numeric)
        cmd=['progress','--project',d]
        start=cli(*cmd,'--task',base,'--read')
        verify('只加载当前入口',list(start['instructions'])==[start['next']['skill']] and start['next']['id']=='06')
        refused('不得覆盖项目',*cmd,'--task',base)
        (path/'foreign.md').write_text('test')
        refused('禁止跨项目交接',*cmd,'--submit','../foreign.md')
        def file(name,s):
            (d/name).write_text(s,encoding='utf8')
            return name
        def submit(*names):
            a=cli(*cmd,'--submit',*names)
            return a['next']['id']
        def js(name,**obj):return file(name,json.dumps(obj,ensure_ascii=False))
        def sha(name):return hashlib.sha256((d/name).read_bytes()).hexdigest()
        refused('挡住空问题',*cmd,'--submit',js('bad.json',question='待填'))
        q='分母变化能否解释得分差异'
        f=js('question.json',question=q,unit='受试对象',comparison='相同样本',explanation='组成改变',
            rival='成功数改变',falsifier='组成不变',limit='非随机')
        verify('交问题后进入检索',submit(f)=='09')
        refused('不能重复提交',*cmd,'--submit',f)
        bib=file('refs.bib','@article{key, title={Synthetic Test}, author={Anon}, year={2023}}')
        assert submit(bib)=='27'
        cli('run','library','--bib',d/bib,'--out',d/'refs')
        assert submit('refs/library/library.json')=='30'
        assert submit(file('verified.md','仅为测试'))=='11'
        (d/'data').mkdir()
        file('data/table.csv','unit,y\nx,2\ny,3')
        args=[file('located.md','定位资料')]
        if numeric:args.append('data/table.csv')
        assert submit(*args)=='12'
        sheet=file('matrix.csv','source,method\na,one')
        if numeric:
            refused('缺少观测分析不得继续',*cmd,'--submit',sheet)
            cli('run','data','--input',d/'data/table.csv','--outcome','y','--out',d/'calc')
            step=submit(sheet,'calc/trace.json','calc/result/analysis.json')
        else:step=submit(sheet)
        verify('证据矩阵后检索缺口',step=='08')
        gap='分母未明确'
        design='改变分母'
        src=dict(key='unknown',locator='第1页',known='测试情景',missing=gap)
        def question():return js('gap.json',question=q,gap=gap,test=design,weakens_if='基准相同',closest=[src])
        refused('题录必须存在',*cmd,'--submit',question())
        src['key']='key'
        assert submit(question())=='07'
        alt=file('contrast.md','测试样本 A\\n测试样本 B')
        def report(k):return js('contribution.json',gap=gap,test=design,baseline='同条件',alternative='异条件',impact='不稳',
            contribution='仅复现',limit='缺记录',verdict='narrowed',mode='quantitative' if numeric else 'counterexample',
            baseline_source=dict(path=alt,excerpt='测试样本 A'),alternative_source=dict(path=alt,excerpt=k))
        refused('无依据不得评估贡献',*cmd,'--submit',report('不存在'),alt)
        verify('按显式交接观测表分流',submit(report('测试样本 B'),alt)==('21' if numeric else '01'))
        if numeric:
            assert submit(file('example.svg','<svg/>'))=='20'
            assert submit(file('legend.md','图注'))=='01'
        paper=file('paper.md','方法段。依据段。范围段。')
        assert submit(paper)=='41'
        def review(name,doc,decision,**opts):
            rows=[dict(id=k,axis=k,excerpt=word,objection='假设不成立',assessment='模拟材料仅描述',
                  action='revise' if k=='method' and decision=='revise' else 'addressed')
                  for k,word in [('method','方法段'),('evidence','依据段'),('scope','范围段')]]
            return js(name,document_hash=sha(doc),markdown_hash=sha(doc),decision=decision,findings=rows,**opts)
        bad=review('wrong.json',paper,'revise')
        file(bad,(d/bad).read_text('utf8').replace('"decision": "revise"','"decision": "pass"'))
        refused('未处理异议不得通过',*cmd,'--submit',bad)
        if numeric:
            assert submit(review('r1.json',paper,'revise'))=='01'
            refused('改名不能算实质修订',*cmd,'--submit',file('copy.md',(d/paper).read_text('utf8')))
            new=file('rev.md','方法段新增限制。依据段。范围段。')
            assert submit(new)=='41'
            refused('不能漏交回复',*cmd,'--submit',review('bad2.json',new,'pass'))
            refused('不能用旧文证明修订',*cmd,'--submit',review('old.json',new,'pass',responses=[dict(id='method',change='改写',excerpt='方法段')]))
            verify('退修后重审',submit(review('r2.json',new,'pass',responses=[dict(id='method',change='改写',excerpt='方法段新增限制')]))=='26')
        else:
            assert submit(review('r1.json',paper,'pass'))=='26'
        refused('未绑定稿件的报告',*cmd,'--submit',file('bad.json','{}'))
        file('paper.md','稿件已变化')
        refused('版本变化必须复核',*cmd)
print('passed',len(passed),'topic routing and handoff checks')
