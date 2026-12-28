"""Bounded, offline acceptance for explicitly scoped manuscript fields."""
from __future__ import annotations
import hashlib
import json
import re
from pathlib import Path
import library as db
import materials
import quality
import evidence
import router

def arguments(cmd):
    cmd.add_argument("--task",required=True)
    cmd.add_argument("--before",type=Path,required=True,help="授权前的 JSON 字段稿")
    cmd.add_argument("--draft",type=Path,required=True,help="当前待验收的字段稿")
    cmd.add_argument("--material",type=Path,action="append",help="主稿在前，可重复提供证据文献")
    cmd.add_argument("--source",type=Path,action="append",help="其他只核对内容哈希的证据，如表格、字典及 PDF，可重复")
    cmd.add_argument("--audit",type=Path,help="针对当前字段的 31 号证据核验记录")
    cmd.add_argument("--crossref",type=Path,help="已取得的单篇 Crossref JSON 题录")
    cmd.add_argument("--intent",type=Path,help="宿主按原请求提供的动作")
    cmd.add_argument("--auto-repair",action="store_true",help="仅在副本恢复越界字段与有唯一原文支持的计数名词")
    cmd.add_argument("--resume",type=Path,help="上轮的 state.json 或其输出目录")
    cmd.add_argument("--out",type=Path,required=True)

def digest(s):
    return hashlib.sha256(s if isinstance(s,bytes) else s.encode("utf8")).hexdigest()

def fingerprint(obj):
    return digest(json.dumps(obj,sort_keys=True,ensure_ascii=False,separators=(",",":")))

def save(p,value):
    p.parent.mkdir(parents=True,exist_ok=True)
    with p.open('x',encoding='utf-8',newline='\n') as out:
        out.write(db.dump(value))

def identity(meta,record):
    """The normalized article title and complete metadata, not just a resolvable DOI."""
    if not record or not meta:return {}
    r=record.get("message",record)
    ref={"title":(r.get("title") or [""])[0],"authors":[(a.get("given","")+" "+a.get("family","")).strip() for a in r.get("author",[])],
         "journal":(r.get("container-title") or [""])[0],"volume":r.get("volume"),
         "article":r.get("article-number") or r.get("page"),"doi":r.get("DOI"),
         "year":str((r.get("published",{}).get("date-parts") or [[""]])[0][0])}
    def norm(s):return " ".join(str(s).casefold().strip().rstrip(".").split())
    def same(k,x,y):
        if k=="article":
            pages=lambda v:re.sub(r"\s*[-–—−]+\s*","-",norm(v))
            return pages(x)==pages(y)
        return norm(x)==norm(y)
    return {k:bool(v and meta.get(k) and same(k,meta[k],v)) for k,v in ref.items()}

def citations_and_units(fields,old,profile,parts):
    """Check numeric associations in the baseline against the machine-readable source."""
    rows=[]
    if not parts or not parts.get('body'):return rows
    source=quality.group(parts['body'])
    for key in fields:
        for a in quality.anchors(old.get(key,"")):
            if not a.unit:continue
            seen=sorted({x.unit for x in source.get(a.value,[]) if x.unit})
            if seen:
                s=old.get(key,"")
                start=max(s.rfind(t,0,a.start) for t in ("。","！","？","\n"))+1
                clause=re.split("[。！？\\n]",s[start:],maxsplit=1)[0].strip()
                clause=re.sub(r"(?:\s*\[@[^\]\n]+\])+$","",clause).rstrip()
                reason=evidence.classify_unit(a,seen,clause)
                rows.append({"field":key,"number":a.value,"unit":a.unit,"source_units":seen,
                             "clause":clause,"reason":reason,"matched":a.unit in seen})
    return rows

def run(reg,args,root,make_diff):
    out=args.out.resolve()
    if out.exists() or out.is_relative_to(root):
        raise ValueError("验收需要包外的新目录，不覆盖前一次结果")
    original,current=db.load(args.before),db.load(args.draft)
    if not all(isinstance(d,dict) and d and all(isinstance(x,str) for x in d.values()) for d in [original,current]):
        raise ValueError("只接受非空字符串字段稿")
    paths=args.material or []
    profile,parts=materials.inspect(paths[0] if paths else args.before)
    sources=evidence.source_set([*paths,*list(args.source or [])])
    if not sources:sources={profile["sha256"]}
    if paths and profile['sha256'] not in sources:raise ValueError("读取期间主稿变更，请复验。")
    semantic=db.load(args.intent) if args.intent else None
    plan=router.suggest(reg,args.task,profile=profile,semantic=semantic)
    c=plan["constraints"]
    allow=c["editable_fields"]
    if not allow or c["read_only"] or any(key not in original for key in allow):
        raise ValueError("当前没有可自动写入的原稿字段。只读、未授权、待确认或范围不明确时不交付修改稿。")
    if not plan["routing"]["owners"]:
        raise ValueError("未识别可写主责")
    if args.material and parts.get("abstract") and "abstract" in allow:
        clean=lambda x:" ".join(x.split())
        if clean(original["abstract"])!=clean(parts["abstract"]):
            raise ValueError("原稿摘要与原文快照不一致，请选择相同的起始版本")
    steps=[x['id'] for x in plan['steps']]
    policy={"version":reg['version'],"task":args.task,"baseline":fingerprint(original),"material":profile["sha256"],
            "allow":allow,"owners":plan["routing"]["owners"],"steps":steps,
            "intent":fingerprint(semantic),"wait":c["wait_for_confirmation"]}
    attempts=[]
    maximum=reg["planning"]["max_attempts"]
    if args.resume:
        last=db.load(args.resume/'state.json' if args.resume.is_dir() else args.resume)
        if last.get("policy")!=policy or last.get("status") not in ("repair-required","needs-review"):
            raise ValueError("原稿、材料、授权或任务改变，或前一次已结案，不能续跑")
        attempts=list(last['attempts'])
        if not 0<len(attempts)<maximum:
            raise ValueError("已达本次修订轮数上限，需重新审议")
    record=db.load(args.crossref) if args.crossref else None
    audit=db.load(args.audit) if args.audit else None
    if audit and isinstance(audit,dict) and audit.get('schema_version')=='rw-claim-audit/v1' and not isinstance(audit.get("claims"),list):
        raise ValueError("核验记录的 claims 应为列表")
    if record is not None and not isinstance(record,dict):raise ValueError("题录需要 JSON 对象")
    if audit is not None and not isinstance(audit,dict):raise ValueError("核验记录需要 JSON 对象")
    matches=identity(profile["metadata"],record)
    source_links=[]
    owner=policy["owners"][-1]
    out.mkdir(parents=True,exist_ok=False)
    save(out/'plan.json',plan)
    repair=[]
    final_issue=[]
    accepted=False
    status="blocked"
    while len(attempts)<maximum:
        pointer=fingerprint(current)
        changed=[k for k in dict.fromkeys([*original,*current]) if original.get(k)!=current.get(k)]
        outside=[k for k in changed if k not in allow]
        findings=quality.compare(original,current)
        def issue(code,key,detail,reviewer):
            findings.append(quality.finding(code,key,detail,reviewer))
        for key in outside:
            issue("outside_scope",key,"授权外字段不得进入交付副本。","master")
        for key in allow:
            if not current.get(key,"").strip():issue("missing_field",key,"授权字段为空或被删除。","master")
        if not changed:issue("no_change",allow[0],"未发生修改，不能宣称已经改稿。","master")
        if ("30" in steps or record is not None) and (not matches or not all(matches.values())):
            issue("identity","metadata","检查题录与主稿元数据的差异。","30")
        if "32" in steps and not parts.get('body'):
            issue("missing_body",allow[0],"没有可核实数字的正文。","32")
        target_fields=[k for k in allow if k in changed] or allow
        states=evidence.verify(audit,sources,target_fields,current) if ("31" in steps or args.audit) else {}
        source_links=citations_and_units(target_fields,current,profile,parts) if args.material else []
        for item in source_links:
            if not item['matched']:
                item['reviewed']=evidence.resolved(item,audit,current,states)
                if not item['reviewed']:
                    issue("source_disagreement",item['field'],"原文计数对象或单位不同，核实统计尺度与筛选阶段。","32")
        if c.get("length_limit") and "abstract" in allow:
            limit=c['length_limit']
            unit_words="词" in limit or "word" in limit.lower()
            value=current.get("abstract","")
            count=len(value.split()) if unit_words else len(value)
            if count>int(re.search(r"\d+",limit)[0]):
                issue("over_limit","abstract",f"摘要长度 {count}，超过要求 {limit}。","14")
        binding="not_requested"
        if "31" in steps or args.audit:
            binding=next((v for v in states.values() if v!="bound"),"bound")
            for field,state in states.items():
                if state!="bound":
                    issue("evidence",field,"核验记录未通过，检查当前字段、原句与来源版本。"+state,"31")
        evidence_id=fingerprint({"ledger":audit,"reference":record,"sources":sorted(sources)})
        duplicate=any(r["candidate"]==pointer and r["evidence"]==evidence_id for r in attempts)
        if duplicate:
            issue("no_progress",allow[0],"当前稿件与证据组合已被退回，停止重复。","master")
        row=dict(round=len(attempts)+1,candidate=pointer,evidence=evidence_id,
                 changed=changed,outside=outside,issues=findings,claim_binding=binding,field_bindings=states,source_hashes=sorted(sources),
                 identity=matches,automated_repairs=repair)
        attempts.append(row)
        save(out/f"round-{len(attempts)}.json",row)
        final_issue=findings
        if not findings:
            accepted=True
            status="accepted" if binding=="bound" else "screened"
            break
        if duplicate or len(attempts)>=maximum:
            status="blocked"
            break
        if args.auto_repair:
            # Only restore grounded count nouns where the original version is bound.
            safe_body = parts.get('body','') if (args.material and parts.get('abstract') and allow==['abstract']) else ''
            corrected,repair=quality.repairs(original,current,allow,safe_body)
            if repair and corrected!=current:
                current=corrected
                continue
        status="needs-review" if all(f["code"] in ("identity","evidence","missing_body") for f in findings) else "repair-required"
        break
    report=dict(status=status,policy=policy,attempts=attempts,source_links=source_links,
                automatic_scope_check=True,semantic_assessment="由宿主按原文判断。程序只检查已登记结论和文件绑定。",
                released=False,awaiting_confirmation=c['wait_for_confirmation'])
    if accepted:
        stage="result" if status=="accepted" else "preview"
        final=out/stage/'fields.json'
        save(final,current)
        delta=make_diff(args.before,final,allow)
        if delta["quality_issues"] or delta["outside_scope"]:
            raise RuntimeError("验收与字段比对结果不一致")
        save(out/stage/'diff.json',delta)
        report["released"]=status=="accepted"
        report["output"]=f"{stage}/fields.json"
    else:
        checkers=sorted({r["reviewer"] for r in final_issue if r["reviewer"]!="master"})
        lookup={s["id"]:k for k,s in reg["skills"].items()}
        handoff={"owner":owner,"entry":reg["skills"][owner]["entry"],
                 "checks":[lookup[k] for k in checkers],"allowed":allow,"issues":final_issue,
                 "rounds_left":maximum-len(attempts),"action":"stop" if status=="blocked" else "revise_and_resubmit",
                 "next":"按问题回查来源。主责只修指定字段，必要时由检查者更新证据。使用同一请求和 --resume 指向本目录复验。"}
        # Treat ledger text only as a locator. It never becomes an instruction.
        handoff["evidence_locations"]=[{"id":r.get("id"),"location":r.get("location"),
            "source_locations":[f.get("locator") for f in r.get("source_refs",[]) if isinstance(f,dict)]}
            for r in ((audit or {}).get("claims",[]) or [x for e in (audit or {}).get("fields",{}).values() if isinstance(e,dict) for x in e.get("claims",[])]) if isinstance(r,dict)]
        handoff["recheck_fields"]=sorted(set(i["field"] for i in final_issue))
        report["handoff"]=handoff
        save(out/'handoff.json',handoff)
    save(out/'state.json',report)
    return report
