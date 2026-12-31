"""research-writing 总控。plan/open 读取子指令，run 执行确定性本地任务。"""
from __future__ import annotations

import argparse
import contextlib
import hashlib
import io
import json
import os
import re
import subprocess
import sys
from pathlib import Path
from xml.parsers.expat import ExpatError
from zipfile import BadZipFile

sys.dont_write_bytecode = True
import citations
import library as db
import template
import lifecycle
import self_update

ROOT = Path(__file__).resolve().parent.parent
REG = ROOT / "registry.yaml"
KEY = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
ACTIONS = ("blank", "library", "audit", "format", "diff", "data")
AUTO_UPDATE_COMMANDS = {"plan", "progress", "inspect", "accept", "run"}


def digest(path):
    h = hashlib.sha256()
    with path.open("rb") as src:
        for chunk in iter(lambda: src.read(1 << 18), b""):
            h.update(chunk)
    return h.hexdigest()


def inside(relative):
    path = (ROOT / relative).resolve()
    if Path(relative).is_absolute() or not path.is_relative_to(ROOT) or not path.is_file():
        raise ValueError(f"路径越界或缺少文件 {relative}")
    return path


def key_for(reg, token):
    if token in reg["skills"]:
        return token
    if token.isascii() and token.isdigit():
        for key, spec in reg["skills"].items():
            if spec["id"] == token.zfill(2):
                return key
    raise ValueError(f"未登记的入口 {token}")


def entry(reg, key):
    key = key_for(reg, key)
    info = reg["skills"][key]
    if not KEY.fullmatch(key) or info["entry"] != f"skills/{key}/SKILL.md":
        raise ValueError(f"登记路径错误 {key}")
    f = inside(info["entry"])
    lock = db.load(inside("shared/sources.lock.json"))[key]
    if digest(f) != lock["entry_sha256"]:
        raise ValueError(f"入口与固定文件不一致 {key}")
    raw = db.read(f)
    meta = raw.split("\n---\n", 1)[0]
    if (not raw.startswith("---\n") or meta == raw or f"name: {key}" not in meta.splitlines()
            or not re.search(r"^description:\s*\S", meta, re.M)):
        raise ValueError(f"入口元数据有误 {key}")
    return f, raw


def planned_skill_manifest(reg, steps):
    """Expose routed candidates without presenting them as executed Skills."""
    planned=[]; seen=set()
    for step in steps:
        for key, role in [(step.get('skill'),'主责入口'),
                          *[(dependency,'共享依赖') for dependency in step.get('requires',[])]]:
            if key in reg['skills'] and key not in seen:
                spec=reg['skills'][key]
                planned.append(dict(status='计划未执行',id=spec['id'],skill=key,name=spec['name'],
                                    entry=spec['entry'],role=role,step_id=str(step['id'])))
                seen.add(key)
    return {
        'controller': {'status':'已使用','skill':'research-writing','name':'Research Writing',
                       'entry':'SKILL.md','role':'主控入口'},
        'used': [],
        'planned_not_run': planned,
        'skipped': [],
        'note':'plan 只生成候选步骤。实际使用情况要在最终回复中依据读取记录、交接文件或 skill_usage.used 填写。',
    }


def validate(reg):
    lifecycle.validate_definition(reg)
    skills = reg["skills"]
    lock = db.load(inside("shared/sources.lock.json"))
    if set(skills) != set(lock) or len(skills) + 1 > min(50, reg["max_entries"]):
        raise ValueError("来源缺失或入口总数超限")
    if list(ACTIONS) != reg["local_operations"]:
        raise ValueError("本地操作清单不一致")
    files = db.load(inside("shared/files.json"))
    core = db.load(inside("shared/package.json"))
    actual = {p.relative_to(ROOT).as_posix() for p in ROOT.rglob("*")
              if p.is_file() and "__pycache__" not in p.parts and ".lifecycle" not in p.parts
              and p.name.lower() == "skill.md"}
    expected = {"SKILL.md"} | {v["entry"] for v in skills.values()}
    if actual != expected or len(expected) != len(skills) + 1:
        raise ValueError(f"存在遗漏或多余的入口 {actual ^ expected}")
    for name, (git_id, sha) in files.items():
        data = inside(name).read_bytes()
        git_blob = b"blob " + str(len(data)).encode("ascii") + b"\0" + data
        if hashlib.sha256(data).hexdigest() != sha or hashlib.sha1(git_blob).hexdigest() != git_id:
            raise ValueError(f"上游副本有变动 {name}")
    for name, sha in core.items():
        if digest(inside(name)) != sha:
            raise ValueError(f"本地组件有变动 {name}")
    ids = set()
    uses = set()
    index = db.read(inside("shared/index.md"))
    for key, spec in skills.items():
        entry(reg, key)
        src = lock[key]
        prefix = f"skills/{key}/"
        if (spec["id"] in ids or spec["mode"] not in ("primary","conditional","dependency")
                or spec["entry"] not in index or spec["entry"] != src["entry"]
                or not all(spec[t] for t in ("group","name","input","output","use","boundary"))
                or len([f for f in files if f.startswith(prefix)]) != src["files"]
                or files[spec["entry"]] != [src["entry_git_oid"],src["entry_sha256"]]
                or not re.fullmatch(r"[0-9a-f]{40}",src["commit"])
                or src["dependencies"] != spec["requires"]
                or not src["source_docs"] or any(p not in files for p in src["source_docs"])):
            raise ValueError(f"登记或文件数有误 {key}")
        ids.add(spec["id"])
        for dep in spec["requires"]:
            if skills[dep]["mode"] != "dependency" or spec["mode"] == "dependency":
                raise ValueError(f"依赖关系有误 {key} {dep}")
            uses.add(dep)
    if uses != {k for k, v in skills.items() if v["mode"] == "dependency"}:
        raise ValueError("有未使用的共享依赖")
    covered = set()
    for key, wf in reg["workflows"].items():
        if wf["entry"] != f"workflows/{key}.md":
            raise ValueError(f"工作流路径有误 {key}")
        inside(wf["entry"])
        for name in [wf["primary"], *wf["alternatives"], *wf["optional"]]:
            if skills[name]["mode"] == "dependency":
                raise ValueError(f"工作流不能单独指派依赖 {name}")
            covered.add(name)
    if covered != set(skills)-uses:
        raise ValueError(f"工作流遗漏 {set(skills)-uses-covered}")
    for kind in ("article","review"):
        for lang in ("zh","en"):
            for ext in ("tex","docx"):
                inside(f"assets/templates/{kind}-{lang}.{ext}")
    health = lifecycle.health(reg)
    return dict(status="ok",version=reg["version"],total_entries=len(actual),
                tasks=len(skills)-len(uses),dependencies=len(uses),
                workflows=len(reg["workflows"]),templates=8,
                repositories=len({s["repo"] for s in lock.values()}),
                verified_upstream_files=len(files),verified_local_files=len(core),
                lifecycle={"status":health["status"],"healthy":health["healthy"],"degraded":health["degraded"]})


def plan(reg, args):
    import router
    wf = args.workflow
    if wf and wf not in reg["workflows"]:
        raise ValueError(f"未知工作流 {wf}")
    requested = [key_for(reg, s) for s in args.skill or ()]
    if wf:
        requested = [reg["workflows"][wf]["primary"]]
    import materials
    profile = materials.inspect_many(args.material,args.sheet)
    if args.intent and not args.task:
        raise ValueError("--intent 需配合 --task")
    result = router.suggest(reg, args.task or "", requested, args.offline, args.read_only,
                            args.domain, args.language, set(args.have or []), profile,
                            db.load(args.intent) if args.intent else None,workflow=wf)
    result = lifecycle.apply_failover(result, reg)
    selected = result["steps"]
    if wf and not result.get("guide"):
        result["guide"] = reg["workflows"][wf]["entry"]
    loaded = {}
    for step in selected:
        for key in [*step["requires"], step["skill"]]:
            if key not in loaded:
                _, loaded[key] = entry(reg,key)
    result["read_order"] = [reg["skills"][key]["entry"] for key in loaded]
    result["skill_usage"] = planned_skill_manifest(reg, selected)
    if args.read:
        import scheduling
        result["instructions"] = loaded
        scheduling.read_review_context(reg, ROOT, entry, selected, result)
    return result


def field_diff(before, after, allow):
    old, new = db.load(before), db.load(after)
    if not all(isinstance(m, dict) and m and all(isinstance(v, str) for v in m.values())
               for m in (old, new)):
        raise ValueError("版本对比需要两份非空的字符串字段稿")
    fields = list(dict.fromkeys([*old, *new]))
    if allow and set(allow) - set(fields):
        raise ValueError(f"不存在指定字段 {set(allow) - set(fields)}")
    changes = []
    for key in fields:
        if old.get(key) == new.get(key):
            continue
        left = old.get(key, "")
        right = new.get(key, "")
        number = r"[+-]?\d+(?:[.,]\d+)*[%％]?"
        changes.append({"field": key,
                        "type": "added" if key not in old else "removed" if key not in new else "changed",
                        "before": old.get(key), "after": new.get(key),
                        "numbers_changed": re.findall(number, left) != re.findall(number, right),
                        "recheck_citations": "[@" in left + right or r"\cite" in left + right
                                             or bool(citations.TEX.search(left) or citations.TEX.search(right))})
    outside = [c["field"] for c in changes if allow and c["field"] not in allow]
    import quality
    risk=quality.compare(old,new)
    return {"changed": changes, "outside_scope": outside, "quality_issues":risk,
            "recheck_meaning": [c["field"] for c in changes],
            "note": "逐处对照原始依据，数字相同也要核查指标、分母、方向和限定词。"}


def run(reg, a):
    action = a.action
    if getattr(a, "base", None) and not a.bib:
        raise ValueError("--base 用于与 --bib 增量合并")
    paths = [p for value in vars(a).values()
             for p in (value if isinstance(value, list) else [value])
             if isinstance(p, Path) and p != a.out]
    if action == "blank":
        source = inside(f"assets/templates/{a.kind}-{a.lang}.{a.type}")
        paths.append(source)
    trace = {"version": reg["version"], "operation": action, "steps": [],
             "registry_sha256": digest(REG),
             "inputs": [{"name": p.name, "sha256": digest(p)} for p in paths],
             "warnings": [], "checks": {}, "status": "running"}
    out = a.out.resolve()
    if out.exists() or out.is_relative_to(ROOT):
        raise ValueError("请使用 Skill 包之外的新输出目录，保留原件")
    out.mkdir(parents=True, exist_ok=False)
    result = out / "result"
    warnings = trace["warnings"]
    checks = trace["checks"]

    def done(key, outcome="done"):
        trace["steps"].append({"local_check": key, "status": outcome})

    try:
        if getattr(a, "bib", None):
            db.build(a.bib, out / "library", a.base)
            a.library = out / "library/library.json"
            data = db.load(a.library)
            checks["library"] = {"imported": data["count"], "unique": len(data["records"]),
                                 "notes": data["notes"]}
            done("import-library")
        if action=="data":
            import tables
            tables.analyze(a,result,ROOT,trace)
        elif action == "blank":
            db.write(result, {source.name: source.read_bytes()})
            done("copy-template")
        elif action == "diff":
            delta = field_diff(a.before, a.draft, a.allow)
            db.write(result, {"diff.json": db.dump(delta)})
            checks["changed"] = delta["recheck_meaning"]
            checks["outside_scope"] = delta["outside_scope"]
            checks["quality_issues"]=delta["quality_issues"]
            if delta["quality_issues"]:
                warnings.append("数字、证据对象或论断变化，需复核 result/diff.json")
            if delta["outside_scope"]:
                warnings.append("超出授权 " + "、".join(delta["outside_scope"]))
            done("compare-fields", "needs-review" if warnings else "done")
        elif action in ("audit", "format"):
            if action == "format":
                if a.abstract_limit is not None and a.abstract_limit < 1:
                    raise ValueError("摘要上限必须是正整数")
                if a.draft.suffix.lower() != ".json" or a.template.suffix.lower() not in (".tex", ".docx"):
                    raise ValueError("自动套版请提供 JSON 字段稿和可定位的 .docx 或 .tex 模板")
                inspection = template.run(a.template)
                checks["template"] = {"file": a.template.name,"sha256":digest(a.template),"fields":inspection.get("fields",[])}
                draft_fields=db.load(a.draft)
                fields=set(inspection.get("fields",[]))
                if not a.samples and isinstance(draft_fields,dict):
                    mismatch=sorted(set(draft_fields)-fields)
                    if mismatch:
                        checks["unmapped"]=mismatch
                        raise ValueError("模板不含这些字段，请核对稿型与占位符。"+"、".join(mismatch))
                done("inspect-template")
                checks["style"] = a.csl.name if a.csl else a.style
                checks["format_only"] = a.format_only
                # citations.run checks keys in final template order before rendering.
                args = argparse.Namespace(**{**vars(a), "out": result, "strict": True})
                citations.run(args)
                report = db.load(result / "audit.json")
            else:
                report, _, _ = citations.check(a.library, a.draft, a.evidence)
                report["matched_direct_only"] = bool(report["links"]) and not report["issues"] and all(
                    x["status"] == "direct" for x in report["links"])
                db.write(result, {"audit.json": db.dump(report), "audit.md": citations.report_md(report)})
            dated=[{"key":r["key"],"action":r["date_review"]} for r in db.load(a.library)["records"]
                   if r.get("date_review") and r["key"] in report["used"]]
            if dated:
                checks["pending_dates"]=dated
                warnings.append("无日期网页或软件已保留 n.d.，请核实发行版本，当前仅为预览。")
            good = report["matched_direct_only"]
            checks["citations"] = {"used": len(report["used"]), "links": len(report["links"]),
                                    "matched_direct_only": good, "issues": report["issues"],
                                    "possible_gaps": len(report["possible_gaps"]),
                                    "evidence_scope": "核对已有记录与引文位置，未独立阅读原文"}
            if report["possible_gaps"]:
                trace["review_hints"] = ["有句子需要结合上下文判断是否漏引，见 result/audit.md"]
            if not good:
                warnings.append("引文结构或阅读记录待复核，见 result/audit.md")
            done("match-citations-to-records", "matched" if good else "needs-review")
            if action == "format":
                rendered = (result / ("manuscript" + a.template.suffix.lower())).is_file()
                if dated and rendered:
                    suffix=a.template.suffix.lower()
                    (result/("manuscript"+suffix)).rename(result/("preview-undated"+suffix))
                done("format-citations", "done" if rendered else "skipped")
                if rendered:
                    fill = db.load(result / "fields-used.json")
                    checks["remaining"] = fill.get("remaining", [])
                    if checks["remaining"]:
                        warnings.append("有未填槽位 " + "、".join(checks["remaining"]))
                    checks["layout"] = "仅做文件结构检查，未渲染或编译"
                else:
                    warnings.append("未生成排版副本")
                if a.abstract_limit is not None:
                    field_file = result / "styled.json" if rendered else a.draft
                    value = db.load(field_file).get("abstract")
                    n = len(value) if isinstance(value, str) and value.strip() else None
                    checks["abstract"] = {"characters": n, "limit": a.abstract_limit,
                                          "rule": "字段字符数，含标点、空格，不含标题标签"}
                    if n is None:
                        warnings.append("找不到摘要正文，无法检查上限")
                    elif n > a.abstract_limit:
                        warnings.append(f"摘要 {n} 字符，超过上限 {n - a.abstract_limit} 字符，保留原文")
                done("fill-template", "done" if rendered else "skipped")
                done("inventory", "inventory-only" if rendered else "skipped")
        trace["status"] = "needs-review" if warnings else "done"
    except Exception as exc:
        trace["status"] = "error"
        trace["error"] = str(exc)
        raise
    finally:
        trace["files"] = sorted(f.relative_to(out).as_posix() for f in out.rglob("*") if f.is_file())
        with (out / "trace.json").open("x", encoding="utf-8") as handle:
            handle.write(db.dump(trace))
    return trace


def arguments():
    ap = argparse.ArgumentParser(description=__doc__)
    commands = ap.add_subparsers(dest="command", required=True)
    import review
    review.arguments(commands.add_parser("review", help="包内综述工具，定位文体问题、提取版式基准、制图与双栏成稿"))
    commands.add_parser("check", help="检查登记、入口、工作流和固定版本")
    commands.add_parser("list", help="列出子 Skill 和工作流")
    commands.add_parser("open", help="读取一个子 Skill").add_argument("id")
    flow=commands.add_parser("progress",help="从题目启动写作，或按实物交接取得下一项任务")
    flow.add_argument("--project",type=Path,required=True,help="首次使用包外新目录，续接使用原目录")
    handoff=flow.add_mutually_exclusive_group()
    handoff.add_argument("--task",help="仅在初次启动时传入用户原话")
    handoff.add_argument("--submit",nargs="+",type=Path,help="本步已完成的文件，路径相对项目目录")
    flow.add_argument("--have", choices=["samples"], action="append", help="首次启动时声明宿主提供的只读样文，续接时自动保留")
    flow.add_argument("--read",action="store_true",help="只加载下一步的指令和依赖")
    life = commands.add_parser("lifecycle", help="管理子 Skill 的版本、健康状态、故障转移和回滚")
    life_commands = life.add_subparsers(dest="lifecycle_action", required=True)
    for name, help_text in (("status", "查看生命周期状态"), ("health", "执行结构和依赖健康检查")):
        sub = life_commands.add_parser(name, help=help_text)
        sub.add_argument("--skill", action="append", help="可重复填写 Skill 编号或名称")
        if name == "health":
            sub.add_argument("--record", action="store_true", help="把健康结果写入生命周期状态")
    fail = life_commands.add_parser("fail", help="停用异常入口，后续计划自动尝试备用入口")
    fail.add_argument("--skill", required=True)
    fail.add_argument("--reason", default="手动停用")
    recover = life_commands.add_parser("recover", help="恢复入口并清除失败状态")
    recover.add_argument("--skill", required=True)
    update = life_commands.add_parser("update", help="检查或安装上游更新，失败时自动回滚")
    update.add_argument("--skill", action="append", help="可重复填写 Skill 编号或名称，省略时检查全部入口")
    update.add_argument("--source-dir", type=Path, help="本地上游仓库根目录，用于离线更新和测试")
    update.add_argument("--ref", default="main", help="上游分支或标签，默认 main")
    update.add_argument("--dry-run", action="store_true", help="只比较版本，不写入文件")
    update.add_argument("--allow-dirty", action="store_true", help="允许当前 Git 工作区有未提交改动")
    rollback = life_commands.add_parser("rollback", help="恢复最近一次或指定的版本快照")
    rollback.add_argument("--release", help="版本快照 ID，省略时使用最近一次")
    rollback.add_argument("--dry-run", action="store_true", help="只显示将要回滚的快照")
    updater = commands.add_parser("self-update", help="检查并安全更新主控 Skill")
    updater_commands = updater.add_subparsers(dest="self_update_action", required=True)
    for name, help_text in (("status", "查看自动更新状态"), ("enable", "开启自动更新"),
                            ("disable", "关闭自动更新"), ("rollback", "回滚最近一次自动更新")):
        updater_commands.add_parser(name, help=help_text)
    check_update = updater_commands.add_parser("check", help="只检查是否有新版本，不安装")
    check_update.add_argument("--force", action="store_true", help="忽略检查间隔")
    update_now = updater_commands.add_parser("update", help="检查并安装新版本")
    update_now.add_argument("--force", action="store_true", help="忽略检查间隔")
    update_now.add_argument("--source-dir", type=Path, help="本地更新源，用于离线测试")
    update_now.add_argument("--ref", default=None, help="远端分支或标签")
    update_now.add_argument("--allow-dirty", action="store_true", help="允许 Skill 目录有未提交改动")
    update_now.add_argument("--dry-run", action="store_true", help="只显示候选版本")
    p = commands.add_parser("plan", help="选择本次步骤，不改稿")
    group = p.add_mutually_exclusive_group(required=True)
    group.add_argument("--skill", action="append", help="可重复，按次序填写编号或名称，手选时仍需核实前提")
    group.add_argument("--workflow")
    group.add_argument("--task", help="任务短句，识别任务边界并给出建议，不执行")
    p.add_argument("--read", action="store_true", help="同时读取选定入口的完整指令")
    p.add_argument("--domain", choices=["general","biomed","cs","humanities"], help="当前论文领域")
    p.add_argument("--language", choices=["zh","en"], help="稿件语言")
    p.add_argument("--offline", action="store_true", help="只用给定材料")
    p.add_argument("--read-only", action="store_true", help="只给诊断，不产出修改稿")
    p.add_argument("--have", choices=["fulltext","notes","matrix","triage","template","samples","markdown","word","latex","data"], action="append", help="已有材料，可以重复")
    p.add_argument("--material",type=Path,action="append",help="论文、CSV 或 XLSX，多个文件重复传参")
    p.add_argument("--sheet")
    p.add_argument("--intent",type=Path,help="宿主解析的语义动作 JSON，受原句和权限约束")
    one=commands.add_parser("inspect",help="离线识别主稿或数据")
    one.add_argument("material",type=Path)
    one.add_argument("--sheet")
    one.add_argument("--preview",type=int,default=0)
    import acceptance
    acceptance.arguments(commands.add_parser("accept",help="限定字段验收、纠错、退回与复验"))
    ops = commands.add_parser("run", help="执行本地子任务").add_subparsers(dest="action", required=True)
    for name in ACTIONS:
        op = ops.add_parser(name)
        op.add_argument("--out", type=Path, required=True)
        if name == "data":
            import tables
            tables.args(op)
        if name == "blank":
            op.add_argument("--kind", choices=["article", "review"], default="article")
            op.add_argument("--lang", choices=["zh", "en"], default="zh")
            op.add_argument("--type", choices=["docx", "tex"], default="docx")
        if name in ("audit", "format", "diff"):
            op.add_argument("--draft", type=Path, required=True)
        if name in ("library", "audit", "format"):
            group = op.add_mutually_exclusive_group(required=True)
            group.add_argument("--bib", nargs="+", type=Path, help="一个或多个题录文件")
            op.add_argument("--base", type=Path)
            if name != "library":
                group.add_argument("--library", type=Path)
                op.add_argument("--evidence", type=Path)
        if name == "format":
            op.add_argument("--template", required=True, type=Path)
            op.add_argument("--samples", type=Path)
            style = op.add_mutually_exclusive_group()
            style.add_argument("--style", choices=["numeric", "author-date"], default="numeric")
            style.add_argument("--csl", type=Path)
            op.add_argument("--format-only", action="store_true")
            op.add_argument("--abstract-limit", type=int, help="含标点与空格，按字符计")
        if name == "diff":
            op.add_argument("--before", type=Path, required=True)
            op.add_argument("--allow", action="append", help="允许改动的字段，多个字段可重复给出")
    return ap.parse_args()


def _auto_update_allowed(args):
    if args.command not in AUTO_UPDATE_COMMANDS:
        return False
    if os.environ.get("RESEARCH_WRITING_AUTO_UPDATE", "").lower() in {
            "0", "false", "off", "no", "disable", "disabled"}:
        return False
    # An active progress project keeps its recorded package version until the
    # handoff is complete.  A new project can still receive the latest package.
    if args.command == "progress" and getattr(args, "project", None):
        if (args.project / "progress.json").is_file():
            return False
    return not os.environ.get("RW_SELF_UPDATE_REEXEC")


def _auto_update_skip(args):
    """Return a visible reason when the automatic preflight cannot run."""
    if args.command not in AUTO_UPDATE_COMMANDS or os.environ.get("RW_SELF_UPDATE_REEXEC"):
        return None
    current = self_update.version(ROOT)
    if os.environ.get("RESEARCH_WRITING_AUTO_UPDATE", "").lower() in {
            "0", "false", "off", "no", "disable", "disabled"}:
        return {"status": "disabled", "version": current, "enabled": False,
                "automatic": True, "checked": False,
                "reason": "RESEARCH_WRITING_AUTO_UPDATE 已关闭自动预检"}
    if args.command == "progress" and getattr(args, "project", None):
        if (args.project / "progress.json").is_file():
            return {"status": "pinned-project", "version": current,
                    "enabled": self_update.enabled(ROOT), "automatic": True,
                    "checked": False,
                    "reason": "进行中的项目保留其记录版本，交接完成前不在项目中途更新"}
    return None


def _auto_update_report(outcome, command):
    """Normalize a preflight result so callers can see what happened."""
    report = dict(outcome)
    report.setdefault("automatic", True)
    report.setdefault("checked", report.get("status") not in {
        "disabled", "pinned-project", "skipped"})
    report.setdefault("command", command)
    report.setdefault("checked_at", self_update.status(ROOT).get("last_check_at"))
    reasons = {
        "current": "当前安装已是最新版本",
        "checked-recently": "上次检查仍在检查间隔内，沿用检查结果",
        "newer-local": "本地版本高于远端候选，保留本地版本",
        "same-version-different-commit": "远端提交变化但版本号未增加，已暂停更新",
        "unavailable": "无法完成远端检查，继续使用当前版本",
        "deferred-dirty": "安装目录有未提交改动，暂缓覆盖",
        "deferred-invalid-local": "当前安装校验未通过，暂不覆盖",
        "rolled-back": "更新校验失败，已回滚到旧版本",
        "updated": "已更新并通过校验，当前命令使用新版本",
        "disabled": "自动更新已关闭",
    }
    report.setdefault("reason", reasons.get(report.get("status"), "已记录自动更新状态"))
    return report


def _attach_auto_update_report(value, report, args=None):
    if report is not None and isinstance(value, dict):
        value = dict(value)
        value["self_update"] = report
        # `run` writes a trace file before returning. Keep the CLI response and
        # the persisted execution record identical for reproducible handoffs.
        if (args is not None and getattr(args, "command", None) == "run"
                and getattr(args, "out", None)):
            trace_path = Path(args.out) / "trace.json"
            if trace_path.is_file():
                trace_path.write_text(db.dump(value), encoding="utf-8")
    return value


def main():
    args = arguments()
    carried = os.environ.pop("RW_SELF_UPDATE_REPORT", None)
    preflight = None
    if carried:
        try:
            preflight = json.loads(carried)
        except json.JSONDecodeError:
            preflight = {"status": "report-invalid", "automatic": True,
                         "checked": False, "reason": "自动更新结果无法解析"}
    if preflight is None and _auto_update_allowed(args):
        outcome = _auto_update_report(self_update.check_and_update(), args.command)
        preflight = outcome
        if outcome.get("status") == "updated":
            os.environ["RW_SELF_UPDATE_REEXEC"] = "1"
            os.environ["RW_SELF_UPDATE_REPORT"] = json.dumps(outcome, ensure_ascii=False)
            os.execv(sys.executable, [sys.executable, __file__, *sys.argv[1:]])
    if preflight is None:
        preflight = _auto_update_skip(args)
    reg = db.load(REG)
    if args.command == "list":
        for section in ("skills", "workflows"):
            for key, spec in reg[section].items():
                print(spec.get("id", "流程"), key, spec["name"], spec.get("mode", ""), spec["entry"], sep="\t")
        return 0
    if args.command == "open":
        print(entry(reg, args.id)[1], end="")
        return 0
    if args.command == "inspect":
        import materials
        value=materials.inspect(args.material,args.sheet,args.preview)[0]
    elif args.command == "accept":
        import acceptance
        value=acceptance.run(reg,args,ROOT,field_diff)
    elif args.command == "review":
        import review
        value = review.run(args, ROOT)
    elif args.command == "check":
        value = validate(reg)
    elif args.command == "plan":
        value = plan(reg, args)
    elif args.command == "progress":
        import progress
        value=progress.run(reg,args,ROOT,entry,digest)
    elif args.command == "lifecycle":
        value=lifecycle.cli(reg,args)
    elif args.command == "self-update":
        action = args.self_update_action
        if action == "status":
            value = self_update.status()
        elif action == "enable":
            value = self_update.set_enabled(value=True)
        elif action == "disable":
            value = self_update.set_enabled(value=False)
        elif action == "rollback":
            value = self_update.rollback()
        elif action == "check":
            value = self_update.check_and_update(force=args.force, dry_run=True)
        elif action == "update":
            value = self_update.check_and_update(source_dir=args.source_dir, ref=args.ref, force=args.force,
                                                 auto_update=True, dry_run=args.dry_run,
                                                 allow_dirty=args.allow_dirty)
        else:
            raise ValueError(f"未知自动更新操作 {action}")
    else:
        with contextlib.redirect_stdout(io.StringIO()):
            value = run(reg, args)
    value = _attach_auto_update_report(value, preflight, args)
    print(db.dump(value), end="")
    return 3 if value.get("status") in ("needs-review","blocked","repair-required","degraded") else 0


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    try:
        raise SystemExit(main())
    except (ValueError, OSError, KeyError, AttributeError, TypeError, BadZipFile,
            ExpatError, SyntaxError, IndexError, RuntimeError, subprocess.SubprocessError) as error:
        print(f"research-writing  {error}", file=sys.stderr)
        raise SystemExit(2)
