"""Portable regression set for the new offline components. Uses synthetic materials only."""
import sys, json, tempfile, hashlib, subprocess, zipfile
from pathlib import Path
root=Path(sys.argv[1]).resolve()
sys.dont_write_bytecode=True
sys.path.insert(0,str(root/'scripts'))
import materials, intent, router, quality
w=Path(tempfile.mkdtemp(prefix='rw06-qa-'))
def store(n,x):
 f=w/n
 f.write_text(x if isinstance(x,str) else json.dumps(x,ensure_ascii=False),encoding="utf8")
 return f
def sh(f):return hashlib.sha256(f.read_bytes()).hexdigest()
def cmd(*args,code=0):
 res=subprocess.run([sys.executable,'-B','-X','utf8',str(root/'scripts/dispatch.py'),*map(str,args)],capture_output=True,encoding='utf8',cwd=w)
 assert res.returncode==code,(res.returncode,res.stderr[:300],res.stdout[:300])
 if code==2:return {}
 return json.loads(res.stdout)
checks=[]
def ok(name,condition):
 if not condition:raise AssertionError(name)
 checks.append(name)
reg=json.loads((root/'registry.yaml').read_text(encoding='utf8'))
text='We examined 482 patient records. The analysis covered 376 abstracts in 25 journals.'
orig={"abstract":text,"body":"We collected 376 research abstracts. Then we selected 376 abstracts from a total of 25 journals.", "title":"Demo"}
xml=store("demo.xml",'<article xml:lang="en" article-type="research-article"><front><article-meta><title-group><article-title>Testing text processing</article-title></title-group><abstract><p>'+text+'</p></abstract><kwd-group><kwd>machine learning</kwd></kwd-group></article-meta></front><body><sec><title>Methods</title><p>We retained 376 abstracts in 25 journals.</p></sec><sec><title>Results</title><p>Draft.</p></sec></body></article>')
m=cmd('inspect',xml)
ok("新 JATS 的文种、领域与结构",m['language']=='en' and m['domain']=='cs' and m['structure']=='实证结构')
a="研究纳入了多中心的临床试验数据，核对多项数值并明确组别。"
md=store("note.md","# 摘要\n"+a)
q=materials.inspect(md)[0]
ok("短中文 Markdown",q['language']=='zh' and q['domain']=='biomed' and q['stage']=='仅摘要')
tex=store('paper.tex',r'\begin{abstract}'+text+r'\end{abstract}'+'\n'+r'\section{Results}'+'\nObservations.')
ok("TeX",materials.inspect(tex)[0]['language']=='en')
with zipfile.ZipFile(w/'paper.docx','w') as z:z.writestr('word/document.xml','<document><p><t>摘要</t></p><p><t>'+a+'</t></p></document>')
ok("Word",materials.inspect(w/'paper.docx')[0]['language']=='zh')
f=store('in.json',orig)
ok("字段稿",materials.inspect(f)[0]['language']=='en')
ok("无法识别语言时不猜",materials.inspect(store('x.txt','A 4.'))[0]['language']=='unknown')
ok("非文稿 XML 明确拒绝",cmd('inspect',store('wrong.xml','<record/>'),code=2)=={})
def plan(t,**kw):return router.suggest(reg,t,profile=m,**kw)
for t,expected,allowed,wait in [
 ('只改摘要，正文不动',['24'],['abstract'],False),
 ('只修改摘要不要改正文',['24'],['abstract'],False),
 ('正文不能碰，帮我润色摘要',['24'],['abstract'],False),
 ('先按原文逐句核对摘要，再帮我精简英文摘要',['31','24'],['abstract'],False),
 ('摘要不要动，润色正文',['24'],['body'],False),
 ('题目不要改，只调整英文摘要',['24'],['abstract'],False),
 ('请以正文为参照修改摘要，其他都别变',['24'],['abstract'],False),
 ('在我确认前不要改正文，先核查摘要是否夸大',['31'],[],True),
 ('先看看摘要和正文中的数据是否相符，待我同意后再润色',['32'],[],True),
 ('先帮我看看这个结论有没有说过头，等我点头再写',['31'],[],True),
 ('Check whether the conclusions in the abstract are supported by the text. Wait for my approval before editing.',['31'],[],True),
 ('请把摘要压缩到60词以内，然后标注修改理由',['14'],['abstract'],False),
 ('只修改摘要，摘要不能改',['24'],[],False),
 ('只核对事实，不写回复',['31'],[],False)]:
 z=plan(t); c=z["constraints"]
 ok("语义与权限 · "+t,([i['id'] for i in z['steps']],c['editable_fields'],c['wait_for_confirmation'])==(expected,allowed,wait))
t="帮我找出论证里站不住脚的地方"
v=plan(t,semantic={'task':t,'actions':[{'source':t,'intent':'check_support'}]})
ok('宿主语义分流',v['steps'][0]['id']=='31' and not v['constraints']['editable_fields'])
for task,source in [('别改摘要','别改摘要'),('核查事实，等我确认后再修改摘要','修改摘要'),('核查事实','另一个任务')]:
 try:plan(task,semantic={'task':task,'actions':[{'source':source,'intent':'copyedit'}]})
 except ValueError:ok('拒绝扩大授权 · '+task,True)
 else:raise AssertionError(task)
for x,y,k in [
 ('18.5 mg','18.5 g','unit_or_object'),('共36名患者','共36份样本','unit_or_object'),
 ('1,204 participants','1,204 patients','unit_or_object'),('6 percent','6 percentage points','unit_or_object'),
 ('调查761篇论文','调查764篇论文','number'),('The error rate declined.','The error rate increased.','direction'),
 ('准确率有所提高。','准确率有所下降。','direction'),('This may affect outcomes.','This affects outcomes.','lost_qualification'),
 ('A is associated with B.','A caused B.','causal_upgrade'),('未发现差异','发现差异','negation'),
 ('We saw an increase.','We saw a statistically significant increase.','significance'),
 ('样本存在问题 [@S1]','样本存在问题 [@S2]','citations'),('部分文章','全部文章','scope_expansion')]:
 issues=quality.compare({'abstract':x},{'abstract':y})
 ok("变化检测 · "+k+' · '+x,any(q['code']==k for q in issues))
ok('千分符及排序变化无误报',not quality.compare({'abstract':'1,100 abstracts in 125 journals.'},{'abstract':'In 125 journals, we collected 1100 abstracts.'}))
good={**orig,'abstract':text.replace("analysis","study")}
bad={**good,'abstract':good['abstract'].replace("376 abstracts","376 full texts"),'body':'unexpected'}
ok('来源冲突时不自动还原名词',not quality.repairs(orig,{**bad,'body':orig['body']},['abstract'],'376 abstracts and 376 papers')[1])
task="只润色英文摘要，不改正文"
def call(n,val,code=0,task=task,opts=()):
 return cmd("accept","--task",task,"--before",f,"--draft",store(n+'.json',val),"--material",xml,"--out",w/n,*opts,code=code)
x=call('try',bad,opts=['--auto-repair'])
ok("仅在副本复原两处错误，未经主张核验仅供预览",x['status']=='screened' and not x['released'] and len(x['attempts'])==2 and json.loads((w/'try/preview/fields.json').read_text(encoding="utf8"))==good)
a1=call('r1',bad,3)
ok("退回原主责",a1['handoff']['owner']=='sciwrite' and not (w/'r1/result').exists())
a2=call('r2',{**bad,'body':'another version'},3,opts=['--resume',w/'r1'])
a3=call('r3',{**bad,'body':'third version'},3,opts=['--resume',w/'r2'])
ok("第三轮停止",a2['status']=='repair-required' and a3['status']=='blocked')
ok("拒绝第四轮",call('r4',good,2,opts=['--resume',w/'r3'])=={})
ok("只读不交稿",call('read',good,2,'只核查摘要中的事实，等我确认再编辑')=={})
ok("限长",any(i['code']=='over_limit' for i in call('words',good,3,'把英文摘要压到5词以内')['attempts'][0]['issues']))
ok("来源变化时不得复用旧计划",call('new-task',good,2,'改标题和正文',opts=['--resume',w/'r1'])=={})
ok("原稿保持原样",json.loads(f.read_text(encoding='utf8'))==orig)
print(json.dumps({'passed':len(checks),'cases':checks},ensure_ascii=False,indent=2))
