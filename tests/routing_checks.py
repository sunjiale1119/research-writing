import sys, json, csv
from pathlib import Path
here=Path(__file__).resolve().parent
pkg=Path(sys.argv[1]) if len(sys.argv)>1 else here.parent
sys.path.insert(0,str(pkg/'scripts'))
import router
registry=json.loads((pkg/'registry.yaml').read_text(encoding='utf-8'))
results=[]
for x,line in enumerate((here/'cases.txt').read_text(encoding='utf-8').splitlines(),1):
 if not line:continue
 expect,t,flags=(line+'||').split('|')[:3]
 p=router.suggest(registry,t)
 c=p["constraints"]
 got=','.join(str(int(v['id'])) for v in p['steps']) or '-'
 errors=[]
 if got!=expect:errors.append(got+' vs '+expect)
 for f in flags.split(','):
  if not f:continue
  if f.startswith('scope='):
   if c['scope']!=f[6:].split('+'):errors.append('scope='+str(c['scope']))
  elif bool(c[f.lstrip('!')])==f.startswith('!'):errors.append(f)
 if ('43' in got.split(',')) != any('nature-shared' in v["requires"] for v in p['steps']):errors.append('dep')
 if errors:print(x,t,*errors)
 results.append([x,t,expect,flags,got,'不符' if errors else '通过'])
print('passed',sum(row[-1]=='通过' for row in results),'/',len(results),'covered:',len(set(k for row in results for k in row[2].split(',') if k!='-')))
if len(sys.argv)>2:
 with Path(sys.argv[2]).open('w',encoding='utf-8-sig',newline='') as f:
  w=csv.writer(f);w.writerow('序号 任务 期望编号 约束 实际编号 验收'.split());w.writerows(results)
sys.exit(int(any(row[-1]!='通过' for row in results)))
