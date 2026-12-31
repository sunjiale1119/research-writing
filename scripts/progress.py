"""Host-mediated handoffs for a new topic. No model calls or upstream commands from input."""
from __future__ import annotations
from datetime import datetime, timezone
import hashlib
import subprocess
import sys
from pathlib import Path

import citations
import library as db
import router
import review_prose
import review_synthesis
import lifecycle
import scheduling
import depth
import tablefile

NEED = {
    '06':'question.json，含研究问题、比较单位、对立解释、可推翻条件及范围',
    '08':'gap.json，最近文献及空白、备选解释检验与结论收窄条件',
    '07':'contribution.json 在前，附本步基线与替代条件的实算结果或反例记录',
    '41':'模拟评审 JSON。绑定稿件及 Markdown，定位方法、证据和边界，需改时自动退回原主笔',
    '09':'检索记录与选定的题录，题录放在第一项',
    '10':'数据库检索记录与题录，题录放在第一项',
    '27':'run library 生成的 library.json 放第一项',
    '30':'逐条题录身份、版本与出处核对记录',
    '11':'第一项为阅读记录。仅将核实可复算的观测表作为 data/ 下的后续附件提交',
    '12':'证据矩阵，有观测表时另交计算结果、分析脚本和各表 run data 的 trace.json',
    '21':'实际图文件及绘图依据',
    '20':'图题、图注及单位核对记录',
    '26':'结构复核 JSON，含 document_hash、findings、status',
    '32':'统计复核 JSON，含 document_hash、findings、status',
    '31':'先交 31 号核查 JSON，再交逐处引文 evidence.json',
}


def local(base, path):
    f=(base / path).resolve()
    if not f.is_relative_to(base) or not f.is_file() or not f.stat().st_size or f==base/'progress.json':
        raise ValueError(f'交接文件需在项目内、非空且不能是进度文件。{path}')
    return f


def writer_files(history, writer):
    docs=next(s['files'] for s in history if s['id']==writer)
    return docs[0], next((x for x in docs if x['path'].lower().endswith('.md')),None)


def skill_manifest(reg, plan, history, skipped=(), rounds=()):
    """Describe actual Skill use separately from the routed plan."""
    records=list(history)
    for item in rounds:
        for key in ('draft','review'):
            value=item.get(key)
            if value and value not in records:
                records.append(value)
    steps={str(step['id']):step for step in plan.get('steps',[])}

    def row(key, status, role, step_id=None, evidence=()):
        spec=reg['skills'][key]
        result=dict(status=status,id=spec['id'],skill=key,name=spec['name'],entry=spec['entry'],role=role)
        if step_id is not None:
            result['step_id']=str(step_id)
        if evidence:
            result['evidence']=list(dict.fromkeys(evidence))
        return result

    def add(target, seen, key, status, role, step_id=None, evidence=()):
        if key in reg['skills'] and key not in seen:
            target.append(row(key,status,role,step_id,evidence))
            seen.add(key)

    used=[]; used_keys=set()
    for item in records:
        step=steps.get(str(item.get('id')), {})
        key=item.get('skill') or step.get('skill')
        evidence=[f['path'] for f in item.get('files',[]) if f.get('path')]
        if key:
            add(used,used_keys,key,'已完成','主责入口',item.get('id'),evidence)
        for dependency in step.get('requires',[]):
            add(used,used_keys,dependency,'已完成','共享依赖',item.get('id'),evidence)

    skipped_ids={str(value) for value in skipped}
    skipped_rows=[]; skipped_keys=set()
    planned_rows=[]; planned_keys=set()
    completed_ids={str(item.get('id')) for item in records}
    for step in plan.get('steps',[]):
        step_id=str(step['id'])
        key=step.get('skill')
        if step_id in skipped_ids:
            add(skipped_rows,skipped_keys,key,'条件跳过','主责入口',step_id)
            for dependency in step.get('requires',[]):
                add(skipped_rows,skipped_keys,dependency,'条件跳过','共享依赖',step_id)
        elif step_id not in completed_ids:
            add(planned_rows,planned_keys,key,'计划未执行','主责入口',step_id)
            for dependency in step.get('requires',[]):
                add(planned_rows,planned_keys,dependency,'计划未执行','共享依赖',step_id)
    return {
        'controller': {'status':'已使用','skill':'research-writing','name':'Research Writing',
                       'entry':'SKILL.md','role':'主控入口'},
        'used': used,
        'planned_not_run': planned_rows,
        'skipped': skipped_rows,
        'note':'used 只记录实际完成交接或已记录的入口。plan 中的候选步骤不会自动计入 used。',
    }


def review_rows(base, history, matrix):
    keys={r['key'] for r in depth.prior(base,history,'27')['records']}
    return review_synthesis.matrix_index(matrix,keys)


def verify(base, root, step, files, history, writer, digest):
    """Inspect handoff types. Only 31 invokes a fixed, pinned local validator."""
    n=step['id']
    first=files[0]
    ext=first.suffix.lower()
    if n in ('09','10') and ext not in ('.bib','.ris','.json'):
        raise ValueError('检索交接需先交 BibTeX、RIS 或 CSL JSON 题录')
    if n=='27':
        lib=db.load(first)
        if not lib.get('records'):
            raise ValueError('文献库为空')
        return {'records':len(lib['records'])}
    if n=='11':
        counts={}
        for f in files[1:]:
            if f.relative_to(base).parts[0]=='data' and f.suffix.lower() in tablefile.TYPES:
                profile=tablefile.read(f)[0]
                if not any(c['kind']=='numeric' for c in profile['columns']):
                    raise ValueError('观测表没有数值列，题录或阅读卡请放在 data 目录之外')
                counts[f.relative_to(base).as_posix()]=profile['rows']
        return {'measurements':counts}
    if n in review_synthesis.IDS:
        matrix=next(s['files'][0] for s in history if s['id']=='12')
        rows=review_rows(base,history,local(base,matrix['path']))
        return review_synthesis.verify(db.load(first),depth.prior(base,history,'06')['question'],rows)
    if n=='12':
        if step.get('synthesis_guide'):
            review_rows(base,history,first)
        reading=next(s for s in history if s['id']=='11')
        tables=reading['checks']['measurements']
        if tables:
            needed={r['sha256'] for r in reading['files'] if r['path'] in tables}
            checked=set()
            for f in files[1:]:
                if f.suffix.lower()=='.json':
                    trace=db.load(f)
                    if isinstance(trace,dict) and trace.get('operation')=='data' and trace.get('status')=='done':
                        checked.add(trace['checks']['data']['sha256'])
            if not needed.issubset(checked) or len(files)<3:
                raise ValueError('请为已提交的每张观测表附上同一版本 run data 的 trace.json 和分析结果')
            return {'tables_checked':len(needed)}
    if n=='21' and ext not in ('.svg','.png','.tif','.tiff','.jpg','.jpeg','.pdf','.eps'):
        raise ValueError('请交源图或导出图')
    if n==writer:
        if ext not in ('.md','.docx','.tex','.txt') or not any(f.suffix.lower()=='.md' for f in files):
            raise ValueError('请先交可编辑定稿，并同时交带引用键的 Markdown 主稿')
    if n in ('26','32','31'):
        doc,md=writer_files(history,writer)
        report=db.load(first)
        if report.get('document_hash')!=doc['sha256']:
            raise ValueError('核查报告没有绑定当前定稿')
        if n!='31':
            if report.get('status')!='pass' or not report.get('findings'):
                raise ValueError('核查尚未通过，处理或注明问题后复查')
            if n=='26' and step.get('synthesis_guide'):
                synthesis=next(s for s in history if s['id'] in review_synthesis.IDS)
                review_synthesis.verify_structure(report,db.read(local(base,md['path'])),synthesis['checks'])
            return {'host_review':n,'document_hash':doc['sha256']}
        if len(files)<2 or not md:
            raise ValueError('缺少逐处引文阅读记录或带键主稿')
        if local(base,first.parent/report['document_path'])!=local(base,doc['path']):
            raise ValueError('论断核查的文稿路径与当前定稿不符')
        for claim in report['claims']:
            for ref in claim['source_refs']:
                if ref.get('source_path'):
                    local(base,first.parent/ref['source_path'])
        tool=root/'skills/rw-claim-audit/scripts/claim_audit.py'
        if digest(tool)!=db.load(root/'shared/files.json')[tool.relative_to(root).as_posix()][1]:
            raise ValueError('31 号验证脚本指纹不符')
        check=subprocess.run([sys.executable,'-B',str(tool),'gate',str(first)],
                             capture_output=True,encoding='utf-8',errors='replace',timeout=60)
        if check.returncode or check.stdout.strip()!='PASS':
            raise ValueError('31 号核查未通过：'+(check.stdout+check.stderr).strip()[:450])
        lib=next(s['files'][0] for s in history if s['id']=='27')
        audit,_,_=citations.check(local(base,lib['path']),local(base,md['path']),files[1])
        if (not audit['links'] or audit['issues'] or audit['possible_gaps'] or audit['orphan_evidence']
                or any(x['status']!='direct' for x in audit['links'])):
            raise ValueError('引文键、定位或支持记录需复核，运行 run audit 查看明细')
        return {'gate':'PASS','claims':len(report['claims']),'citations':len(audit['links']),
                'references':len(audit['used']),'document_hash':doc['sha256']}
    return {}


def run(reg, args, root, entry, digest):
    base=args.project.resolve()
    if base.is_relative_to(root):
        raise ValueError('请在技能目录外建立独立的写作项目')
    target=base/'progress.json'
    if args.have and not args.task:
        raise ValueError('--have 仅在首次启动时与 --task 一起使用')
    if args.task:
        if args.submit or base.exists():
            raise ValueError('初次使用新项目路径，继续已有任务请省略 --task')
        state={'task':args.task,'version':reg['version'],'history':[],'have':args.have or []}
    else:
        state=db.load(target)
    plan=router.suggest(reg,state['task'],have=state.get('have'))
    if any(s['id'] in review_synthesis.IDS for s in plan['steps']):
        # Limit failover to the interchangeable synthesis stage. Changing a
        # writer or audit id would invalidate existing progress handoffs.
        candidates=[s for s in plan['steps'] if s['id'] in review_synthesis.IDS]
        switched=lifecycle.apply_failover({'steps':candidates,'topic_plan':plan.get('topic_plan')},reg)
        if switched.get('failover'):
            plan['failover']=switched['failover']
    if plan.get('clarification') and args.task:
        return dict(status='clarify',task=state['task'],clarification=plan['clarification'],
                    completed=[],next=None,executed=False)
    if (not plan.get('steps') or not plan.get('topic_plan',{}).get('writer')
            or plan['topic_plan']['source']!='public'):
        raise ValueError('progress 仅适用于允许公开检索的按题写全文请求，其他任务按 plan 和相应工作流执行')
    writer=plan['topic_plan']['writer']
    signature=hashlib.sha256(db.dump(plan).encode()).hexdigest()
    if state['version']!=reg['version'] or state.setdefault('plan_sha256',signature)!=signature:
        raise ValueError('计划已变化，请在独立项目中重新核对原任务')
    history=state['history']
    pending=args.submit
    rounds=state.get('revisions',[])
    revision=rounds[-1]['review']['checks'] if rounds else None
    seen=set()
    for old in rounds:
        for record in old['draft']['files']+old['review']['files']:
            f=local(base,record['path'])
            if digest(f)!=record['sha256']:
                raise ValueError('退修前的历史文件已变化 '+record['path'])
            seen.add(f)
    skipped=[]
    measurements=False
    current=None
    finished=[]
    for step in plan['steps']:
        n=step['id']
        if step.get('when')=='measurements' and not measurements:
            skipped.append(n)
            continue
        index=len(finished)
        if index<len(history):
            item=history[index]
            if item['id']!=n or not item['files']:
                raise ValueError('进度与调度顺序不符')
            for record in item['files']:
                f=local(base,record['path'])
                if digest(f)!=record['sha256']:
                    raise ValueError(f'上游交接已变化，需重新核查 {n} 及后续步骤：{record["path"]}')
                seen.add(f)
            # The source files referenced by the last audit can also change.
            if n=='31':
                verify(base,root,step,[local(base,r['path']) for r in item['files']],history,writer,digest)
        elif pending:
            files=[local(base,f) for f in pending]
            if seen.intersection(files) or len(set(files))!=len(files):
                raise ValueError('每一步须交本步的新成果，不能重复提交同一文件')
            if step.get('research_stage'):
                info=depth.verify(n,base,files,history,plan,writer_files,revision)
            else:
                info=verify(base,root,step,files,history,writer,digest)
            if n=='11' and info['measurements'] and plan['research_depth']['robustness']=='evidence':
                raise ValueError('当前限制仅做证据反例分析，阅读记录不附统计表')
            if n==writer and revision:
                if (digest(files[0])==revision['document_hash'] or
                        digest(next(f for f in files if f.suffix.lower()=='.md'))==revision['old_markdown']['sha256']):
                    raise ValueError('退修后请交已实际更新的稿件与对应的带键文本')
            item=dict(id=n,skill=step['skill'],checked_at=datetime.now(timezone.utc).isoformat(),
                      files=[dict(path=f.relative_to(base).as_posix(),sha256=digest(f)) for f in files],
                      checks=info)
            pending=None
            if n=='41' and info['decision']=='revise':
                if not history or history[-1]['id']!=writer:
                    raise ValueError('评审必须紧接本次主稿')
                draft=history.pop()
                finished.pop()
                rounds.append(dict(draft=draft,review=item))
                state['revisions']=rounds
                revision=info
                current=dict(next(s for s in plan['steps'] if s['id']==writer),
                             handoff='处理模拟评审意见，另存新版稿件和带键文本，保留上轮文件')
                break
            history.append(item)
        else:
            current=dict(step,handoff=NEED.get(n,'可编辑定稿在前，附带引用键的 Markdown 主稿' if n==writer else step['output']))
            break
        if n=='11':
            measurements=bool(item['checks']['measurements'])
        finished.append(n)
    if pending or len(history)!=len(finished):
        raise ValueError('没有相符的待交接步骤')
    result=dict(status='awaiting-artifact' if current else 'handed-off',task=state['task'],
                writer=writer,completed=finished,skipped=skipped,next=current,
                scope='主控选派并核对交接文件。检索、执笔和学术判断由宿主完成。')
    if plan.get('failover'):
        result['failover']=plan['failover']
    synthesis=next((s for s in history if s['id'] in review_synthesis.IDS),None)
    if synthesis and current and current.get('synthesis_guide'):
        result['synthesis_context']=dict(path=synthesis['files'][0]['path'],**synthesis['checks'])
        if current['id']=='26':
            current['handoff']+='。在 synthesis_check 中附 concept、含对应引文键的当前正文段落原句 excerpt 与评价 assessment'
    result['review_rounds']=len(rounds)
    result['skill_usage']=skill_manifest(reg,plan,history,skipped,rounds)
    if current and revision and current['id'] in (writer,'41'):
        result['revision']={'pending':revision['pending'],'report':rounds[-1]['review']['files'][0]['path']}
    if current:
        if current.get('research_stage') or current['id']==writer:
            result['research_depth']={**plan['research_depth'],'has_observations':measurements}
            if args.read:result['research_guide']=db.read(root/depth.GUIDE)
        if current['id']=='41' and writer=='02' and current.get('prose_focus'):
            _, md = writer_files(history, writer)
            report = review_prose.inspect(db.read(local(base,md['path'])))
            report['instructions'] = {key:review_prose.REVIEW[key] for key in report['required_axes']}
            report['review_rule'] = (
                '在同一 review.json 的 findings 中为 required_axes 各交一条或多条意见，excerpt 用对应段落原句。'
                'opening 引用 opening.excerpt，在 assessment 写明首句如何建立研究对象和问题。后文不能代替首段。'
                '仍有问题用 revise 退修。保留时用 addressed，逐例解释依据，按 check 给出要求的原文片段。'
                '不要把文体问题写成研究局限。原有 method、evidence、scope 三项照常核查。')
            result['prose_review'] = report
            current['handoff'] += '，含 prose_review 指定的文体意见'
        if current['id']=='41':
            result['review_context']='限本任务新稿的作者侧模拟自检。采用 41 审阅维度和本地交接规则，披露非独立性质。未启动期刊外审，不可虚填期刊授权。'
        loaded={k:entry(reg,k)[1] for k in [*current['requires'],current['skill']]}
        if args.read:
            result['instructions']=loaded
            scheduling.read_review_context(reg,root,entry,[current],result)
    if args.task or args.submit:
        if args.task:base.mkdir(parents=True,exist_ok=False)
        state.update({k:result[k] for k in ('status','writer','skipped','skill_usage')})
        import tempfile
        with tempfile.NamedTemporaryFile('w',dir=base,delete=False,encoding='utf8') as f:
            f.write(db.dump(state))
        Path(f.name).replace(target)
    return result
