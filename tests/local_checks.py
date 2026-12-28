"""Repeat offline CLI checks with the unpacked research-writing directory as the only argument."""
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
from xml.etree import ElementTree as ET
import sys, json, subprocess, itertools, hashlib, tempfile
pkg=Path(sys.argv[1]).resolve()
out=Path(tempfile.mkdtemp(prefix='rw-05-',dir=Path(sys.argv[2]) if len(sys.argv)>2 else None))
logs=[]
def dump(path,data):
    path.write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding="utf8")
    return path
def read(path):return json.loads(path.read_text(encoding='utf-8-sig'))
def do(*args,code=0,script="dispatch.py",raw=False):
    res=subprocess.run([sys.executable,'-B','-X','utf8',str(pkg/'scripts'/script),*map(str,args)],capture_output=True,cwd=out,encoding='utf-8')
    assert res.returncode==code,(code,res.returncode,args,res.stdout[-550:],res.stderr[-550:])
    if code==2:return res.stderr
    if raw:return res.stdout
    return json.loads(res.stdout)
def log(name):logs.append(name);print(len(logs),name,flush=True)
def run(name,action,*args,code=0):
    v=do("run",action,*args,"--out",out/name,code=code)
    if code!=2:assert v==read(out/name/"trace.json")
    return v
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def parse(p):
    with ZipFile(p) as doc:
        assert not doc.testzip()
        return ''.join(ET.fromstring(doc.read('word/document.xml')).itertext())
def main():
    check=do('check');dump(out/'check.json',check)
    assert check['total_entries']==46 and check['repositories']==25
    reg=read(pkg/'registry.yaml');assert len(reg['skills'])==45
    assert len(do("list",raw=True).splitlines())==len(reg["skills"])+len(reg["workflows"])
    assert "name: abstract-and-title" in do('open','14',raw=True)
    assert '共享依赖' in do('plan','--skill','45',code=2)
    assert '未登记' in do('open','../SKILL.md',code=2)
    log('包内文件和来源核对，入口寻址、共享依赖限制、无效路径拒绝')
    for w,s in reg['workflows'].items():
        v=do('plan','--workflow',w)
        assert s['primary'] in [step['skill'] for step in v['steps']] and v['guide']==s['entry']
    p=do('plan','--task','按上次的处理表写逐条回复，不改论文','--read')
    assert list(p['instructions'])==['nature-shared','nature-response'] and p['constraints']['protect_body']
    assert (pkg/'skills/nature-shared/core/main-text-discipline.md').is_file()
    assert not do('plan','--skill','09','--offline')['steps']
    assert [r['id'] for r in do('plan','--skill','30','--skill','rw-claim-audit')['steps']]==['30','31']
    assert do('plan','--task','只写讨论','--domain','biomed')['steps'][0]['id']=='19'
    assert do('plan','--task','参考样文修改文风','--read-only','--have','samples')['steps']==[]
    log('五条工作流、手选顺序、领域条件、离线限制、只读限制和 43 调用 45')
    for kind,lang,ext in itertools.product(['article','review'],['zh','en'],['docx','tex']):
        name=kind+'-'+lang+'.'+ext
        run(name,'blank','--kind',kind,'--lang',lang,'--type',ext)
        p=out/name/'result'/name
        assert digest(p)==digest(pkg/'assets/templates'/name)
        if ext=='docx':assert parse(p)
        else:assert r'\end{document}' in p.read_text(encoding='utf-8')
        fields=do(p,script='template.py')['fields']
        assert 'references' in fields and 'title' in fields
    log('八套空白模板逐一导出、逐字节比对和结构解析')
    ex=pkg/'assets/example'
    b=ex/'papers.bib'
    v=run('lib','library','--bib',b)
    assert v['checks']['library']['imported']==3 and v['checks']['library']['unique']==2
    lib=out/'lib/library/library.json'
    assert '输出' in run('lib','library','--bib',b,code=2)
    log('BibTeX 三条合并为两条，并阻止覆盖已有输出')
    ris=out/'sample.ris'
    ris.write_text("TY  - JOUR\nTI  - Test reference A\nAU  - Author, Demo\nPY  - 2021\nDO  - 10.0000/qa05\nER  - \n",encoding='utf8')
    val=run('extra','library','--bib',ris,out/'lib/library/library.csl.json','--base',lib)
    assert val['checks']['library']['unique']==3,val
    log('本地 RIS 与 CSL JSON 增量合并')
    good=run('audit','audit','--draft',ex/'draft.md','--library',lib,'--evidence',ex/'claims.json')
    assert good['checks']['citations']['matched_direct_only'] and good['checks']['citations']['links']==2
    run('noclaims','audit','--draft',ex/'draft.md','--library',lib,code=3)
    bad=out/'wrong.md';bad.write_text((ex/'draft.md').read_text(encoding='utf-8').replace('58.7%','95.2%'),encoding='utf8')
    assert not run('badclaim','audit','--draft',bad,'--library',lib,'--evidence',ex/'claims.json',code=3)['checks']['citations']['matched_direct_only']
    log('引文与已有记录匹配、缺少记录和原句数值变化的警告')
    left=dump(out/'before.json',dict(abstract="原句 A 5%",body="正文 1"))
    right=dump(out/'after.json',dict(abstract="修订句 A 5%",body="正文 1"))
    diffargs=['--before',left,'--draft',right,'--allow','abstract']
    assert run('diff','diff',*diffargs)['checks']['changed']==['abstract']
    other=dump(out/'outside.json',dict(abstract="修订句 A 5%",body="正文 2"))
    assert run('outside','diff','--before',left,'--draft',other,'--allow','abstract',code=3)['checks']['outside_scope']==['body']
    assert read(out/'outside/result/diff.json')['changed'][1]['numbers_changed']
    log('摘要范围内修改、正文越界和数字变化检测')
    facts=dump(out/'facts.json',{"C1":{"kind":"percent","source":"表 1","scope":"测试集","metric":"准确率","baseline":"80","value":"82","limit":"仅作测试。"}})
    bound=out/'bound.md';bound.write_text("在{{C1.scope}}上，{{C1.metric}}从 {{C1.baseline}} 变为 {{C1.value}}，{{C1.change}}。",encoding='utf8')
    do(facts,bound,'--out',out/'facts',script='link_claims.py',raw=True)
    text=(out/'facts/draft.md').read_text(encoding='utf8')
    assert '百分点' in text and '82%' in text,text
    log('绑定作者数字并区分百分比与百分点')
    args=['--bib',b,'--draft',ex/'fields.json','--evidence',ex/'field-claims.json']
    for ext in ['docx','tex']:
        base=pkg/('assets/templates/article-zh.'+ext)
        v=run('format-'+ext,'format',*args,'--template',base,code=3)
        assert 'authors' in v['checks']['remaining']
        f=out/('format-'+ext)/'result'/('manuscript.'+ext)
        content=parse(f) if ext=='docx' else f.read_text(encoding='utf8')
        assert '引文核查与模板迁移测试' in content and '58.7' in content and '[@' not in content
    log('Word 和 LaTeX 字段套版、生成文献表、标明未填槽位')
    fields=read(ex/'fields.json')
    slots=['title','intro','discussion','references']
    samples={k:"UNIQUE-SAMPLE-"+k for k in slots}
    sfile=dump(out/'samples.json',samples)
    blank=out/'期刊模板.tex'
    blank.write_text("\\documentclass{article}\n\\begin{document}\n"+'\n'.join(samples.values())+"\n\\end{document}\n",encoding='utf8')
    blankword=out/'期刊样表.docx'
    with ZipFile(pkg/'assets/templates/article-zh.docx') as src,ZipFile(blankword,'w',ZIP_DEFLATED) as dst:
        for f in src.namelist():
            if f=='word/document.xml':
                content='<?xml version="1.0" encoding="UTF-8"?><w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body>'+''.join('<w:p><w:r><w:t>'+v+'</w:t></w:r></w:p>' for v in samples.values())+'</w:body></w:document>'
                dst.writestr(f,content.encode('utf8'))
            else:dst.writestr(f,src.read(f))
    for i,tmpl in enumerate([blank,blankword]):
        name='custom'+str(i);saved=digest(tmpl)
        v=run(name,'format',*args,'--template',tmpl,'--samples',sfile,'--style','author-date')
        f=out/name/'result'/('manuscript'+tmpl.suffix)
        content=parse(f) if i else f.read_text(encoding='utf8')
        assert fields['title'] in content and 'UNIQUE-SAMPLE' not in content and '2017' in content and digest(tmpl)==saved
    log('两种自定义模板的样例文字映射、作者年份样式与源文件保护')
    assert do("check")==check
    dump(out/'summary.json',logs)
    print(out)
if __name__=='__main__':main()
