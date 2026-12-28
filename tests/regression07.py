"""Offline fixtures. Usage: python regression07.py ../research-writing"""
import json,subprocess,sys,zipfile,tempfile,hashlib
from pathlib import Path
pkg=Path(sys.argv[1]).resolve()
spec=[]
def check(name,condition):
    if not condition:raise AssertionError(name)
    spec.append(name)
def run(*args,expected=0):
    cmd=[sys.executable,'-B','-X','utf8',str(pkg/'scripts/dispatch.py'),*map(str,args)]
    r=subprocess.run(cmd,capture_output=True,encoding='utf8',cwd=base)
    assert r.returncode==expected,(args,r.returncode,r.stderr[:300],r.stdout[:200])
    if r.returncode==2:return r.stderr
    return json.loads(r.stdout)
def csv(name,data,enc='utf8'):
    f=base/name
    f.write_bytes(data.encode(enc))
    return f
def load(p):return json.loads((base/p).read_text(encoding='utf-8-sig'))
def ids(r):return [v['id'] for v in r['steps']]
with tempfile.TemporaryDirectory() as temp:
    base=Path(temp)
    raw=csv('test.csv','id,arm,site,y,event,other\n1,A,k,1,yes,"x,y"\n2,B,k,3,no,NA\n3,A,k,2,no,q\n4,B,k,2,yes,q\n5,B,k,,no,q\n6,A,,2,no,q\n7,A,k,2,no,q\n','utf-8-sig')
    initial=hashlib.sha256(raw.read_bytes()).hexdigest()
    prof=run('inspect',raw)
    check('BOM、引号逗号和缺失标记',prof['rows']==7 and prof['column_count']==6 and prof['missing_cells']==3 and 'preview' not in prof)
    cn=csv('cn.csv','组别;数值\n甲;2.4\n乙;5.1','gb18030')
    check('中文 GB18030 和分号',run('inspect',cn)['columns'][1]['name']=='数值')
    tab=csv('sample.tsv','id\tvalue\n1\t-4.78\n2\t3\n')
    check('TSV 负值',run('inspect',tab)['columns'][1]['minimum']=='-4.78')
    check('缺列不跳行','列数' in run('inspect',csv('bad.csv','x,y\n1\n2,3'),expected=2))
    check('重复表头拒绝','列名' in run('inspect',csv('repeat.csv','x,x\n1,2\n'),expected=2))
    common=['run','data','--input',raw,'--row-key','id','--group','arm','--contrast','A','B','--strata','site','--outcome','y','--word']
    r=run(*common,'--out','one')
    j=load('one/result/analysis.json')
    check('只排分析列缺失，保留重复',j['included']==5 and j['excluded_incomplete']==2 and load('one/result/profile.json')['key_check']['duplicates_without_key']==1)
    check('先比较后舍入',j['contrasts'][0]['display']=='-0.83')
    check('输出 Word 原生表格',b'<w:tbl>' in zipfile.ZipFile(base/'one/result/working-draft.docx').read('word/document.xml'))
    check('不覆盖已存在目录','新输出目录' in run(*common,'--out','one',expected=2))
    check('事件编码不存在时要求复核','事件值' in run('run','data','--input',raw,'--outcome','event','--event','other','--out','badcode',expected=2))
    run('run','data','--input',raw,'--outcome','event','--event','yes','--out','prop')
    check('比例按完整记录计数',load('prop/result/analysis.json')['groups'][0]['events']==2 and load('prop/result/analysis.json')['groups'][0]['n']==7)
    check('没有更改原始输入',initial==hashlib.sha256(raw.read_bytes()).hexdigest())
    candidate=base/'one/result/working-draft.docx'
    good=run(*common,'--verify',candidate,'--out','two')
    check('正确的工作稿通过复算',good['checks']['verify_data']['matched'])
    with zipfile.ZipFile(candidate) as orig,zipfile.ZipFile(base/'changed.docx','w') as bad:
        for entry in orig.infolist():
            x=orig.read(entry)
            if entry.filename=='word/document.xml':x=x.replace(b'-0.83',b'0.83')
            bad.writestr(entry,x)
    check('工作稿丢失负号应阻断',not run(*common,'--verify',base/'changed.docx','--out','three',expected=3)['checks']['verify_data']['matched'])
    check('无原始数据不造结论',run('plan','--task','按实验数据写一篇论文','--have','data')['executed']==False)
    check('只查数据不写作',ids(run('plan','--task','只分析数据，不写论文','--material',raw))==['32'])
    check('复合需求包含两项独立检查',{'31','32'}<=set(ids(run('plan','--task','请核查主张证据、统计数字，核查论文结构，润色全文。'))))
    check('禁止项优先',ids(run('plan','--task','只查参考文献是否存在，不检查原文支持'))==['30'])
    check('局部任务不扩成整稿','01' not in ids(run('plan','--task','只润色摘要，不改正文','--material',raw)))
    check('避免重复计算同份材料',run('plan','--task','请按材料写一篇论文','--material',raw,'--material',raw)['material']['distinct_count']==1)
    for x,y in [('实验未包含独立测试集','实验包含独立测试集'),('仅能描述均值。','可以直接推断干预作用。'),('a was not listed','a was listed'),('变化值为 −2.15','变化值为 2.15')]:
        a=csv('before.json',json.dumps({'body':x}));b=csv('after.json',json.dumps({'body':y}))
        check('检测风险 '+x,run('run','diff','--before',a,'--draft',b,'--out','change'+str(len(spec)),expected=3)['warnings'])
print(json.dumps({'passed':len(spec),'cases':spec},ensure_ascii=False,indent=2))
