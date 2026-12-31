"""Lifecycle management for bundled research-writing skills.

The manager is deliberately conservative. It keeps a pinned local snapshot,
checks its health before routing, records explicit failures, installs upstream
updates through a backup, and restores that backup when validation fails.
"""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CONFIG = ROOT / "shared" / "lifecycle.json"
STATE_DIR = ROOT / ".lifecycle"
STATE = STATE_DIR / "state.json"
RELEASES = STATE_DIR / "releases"


def now():
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def load(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def save(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name(path.name + ".tmp")
    temp.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temp.replace(path)


def sha(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1 << 18), b""):
            h.update(block)
    return h.hexdigest()


def git_blob(data):
    return hashlib.sha1(b"blob " + str(len(data)).encode("ascii") + b"\0" + data).hexdigest()


def rel(path):
    return Path(path).resolve().relative_to(ROOT).as_posix()


def safe(path):
    path = Path(path).resolve()
    if not path.is_relative_to(ROOT):
        raise ValueError(f"生命周期路径越界 {path}")
    return path


def cfg():
    return load(CONFIG)


def state():
    if not STATE.is_file():
        return {"schema_version": 1, "updated_at": now(), "skills": {}, "events": [], "releases": []}
    value = load(STATE)
    if value.get("schema_version") != 1:
        raise ValueError("生命周期状态版本不受支持")
    value.setdefault("skills", {})
    value.setdefault("events", [])
    value.setdefault("releases", [])
    return value


def write_state(value):
    value["updated_at"] = now()
    value["events"] = value.get("events", [])[-200:]
    save(STATE, value)


def key_for(reg, token):
    if token in reg["skills"]:
        return token
    if str(token).isdigit():
        for key, spec in reg["skills"].items():
            if spec["id"] == str(token).zfill(2):
                return key
    raise ValueError(f"未登记的 Skill {token}")


def validate_definition(reg):
    definition = cfg()
    if definition.get("schema_version") != 1:
        raise ValueError("生命周期配置版本不受支持")
    fallbacks = definition.get("fallbacks", {})
    for key, values in fallbacks.items():
        if key not in reg["skills"] or not isinstance(values, list) or key in values:
            raise ValueError(f"故障转移配置有误 {key}")
        if len(values) > int(definition.get("max_failover_hops", 1)):
            raise ValueError(f"故障转移链超过上限 {key}")
        for candidate in values:
            if candidate not in reg["skills"]:
                raise ValueError(f"故障转移目标未登记 {key} -> {candidate}")
    return definition


def _skill_health(reg, key, st=None):
    st = st or state()
    spec = reg["skills"][key]
    lock = load(ROOT / "shared" / "sources.lock.json").get(key)
    checks = []
    reasons = []
    if not lock:
        reasons.append("缺少来源锁定记录")
    else:
        entry_rel = lock.get("entry")
        if entry_rel != spec.get("entry"):
            reasons.append("注册表入口与来源锁定不一致")
        entry = ROOT / str(entry_rel)
        if not entry.is_file():
            reasons.append("入口文件缺失")
        else:
            checks.append("entry_exists")
            if sha(entry) != lock.get("entry_sha256"):
                reasons.append("入口文件指纹不一致")
            else:
                checks.append("entry_hash")
            raw = entry.read_text(encoding="utf-8-sig")
            if not raw.startswith("---\n") or f"name: {key}" not in raw.split("\n---\n", 1)[0].splitlines():
                reasons.append("入口元数据无效")
            else:
                checks.append("frontmatter")
        folder = ROOT / "skills" / key
        actual = [p for p in folder.rglob("*") if p.is_file() and "__pycache__" not in p.parts]
        if len(actual) != lock.get("files"):
            reasons.append(f"文件数不一致，登记 {lock.get('files')}，实际 {len(actual)}")
        else:
            checks.append("file_count")
        for source_doc in lock.get("source_docs", []):
            if not (ROOT / source_doc).is_file():
                reasons.append(f"来源文件缺失 {source_doc}")
    for dependency in spec.get("requires", []):
        if dependency not in reg["skills"]:
            reasons.append(f"依赖未登记 {dependency}")
    manual = st.get("skills", {}).get(key, {})
    if manual.get("status") in {"disabled", "failed"}:
        reasons.append(manual.get("reason") or "已手动停用")
    status = "active" if not reasons else (manual.get("status") if manual.get("status") in {"disabled", "failed"} else "degraded")
    return {
        "skill": key,
        "id": spec.get("id"),
        "status": status,
        "healthy": not reasons,
        "checks": checks,
        "reasons": reasons,
        "failures": int(manual.get("failures", 0)),
        "last_failure": manual.get("last_failure"),
        "last_update": manual.get("last_update"),
    }


def health(reg, skills=None):
    st = state()
    selected = [key_for(reg, x) for x in skills] if skills else list(reg["skills"])
    records = [_skill_health(reg, key, st) for key in selected]
    bad = [r for r in records if not r["healthy"]]
    return {
        "status": "ok" if not bad else "degraded",
        "checked_at": now(),
        "healthy": len(records) - len(bad),
        "degraded": len(bad),
        "skills": records,
    }


def _candidate(reg, key, source_dir=None, ref="main"):
    lock = load(ROOT / "shared" / "sources.lock.json")[key]
    temporary = None
    if source_dir:
        root = Path(source_dir).resolve()
        if not root.is_dir():
            raise ValueError(f"更新源目录不存在 {root}")
    else:
        temporary = tempfile.TemporaryDirectory(prefix="rw-lifecycle-")
        root = Path(temporary.name)
        url = "https://github.com/" + lock["repo"] + ".git"
        command = ["git", "clone", "--depth", "1", "--filter", "blob:none", "--no-checkout",
                   "--branch", ref, "--single-branch", url, str(root)]
        result = subprocess.run(command, capture_output=True, text=True, encoding="utf-8", timeout=180)
        if result.returncode:
            temporary.cleanup()
            raise RuntimeError("无法获取上游仓库 " + (result.stderr.strip() or result.stdout.strip()))
        sparse = [str(Path(lock["upstream_entry"]).parent)]
        sparse.extend(Path(p).name for p in lock.get("source_docs", []))
        checkout = subprocess.run(["git", "-C", str(root), "sparse-checkout", "init", "--cone"],
                                  capture_output=True, text=True, encoding="utf-8", timeout=30)
        if checkout.returncode:
            temporary.cleanup()
            raise RuntimeError("无法初始化上游稀疏检出 " + checkout.stderr.strip())
        checkout = subprocess.run(["git", "-C", str(root), "sparse-checkout", "set", *sparse],
                                  capture_output=True, text=True, encoding="utf-8", timeout=30)
        if checkout.returncode:
            temporary.cleanup()
            raise RuntimeError("无法选择上游入口 " + checkout.stderr.strip())
        checkout = subprocess.run(["git", "-C", str(root), "checkout"],
                                  capture_output=True, text=True, encoding="utf-8", timeout=60)
        if checkout.returncode:
            temporary.cleanup()
            raise RuntimeError("无法检出上游入口 " + checkout.stderr.strip())
    entry = (root / lock["upstream_entry"]).resolve()
    if not entry.is_file() or not entry.is_relative_to(root):
        if temporary:
            temporary.cleanup()
        raise ValueError(f"更新源缺少入口 {lock['upstream_entry']}")
    folder = entry.parent
    files = [p for p in folder.rglob("*") if p.is_file() and "__pycache__" not in p.parts]
    if not files:
        if temporary:
            temporary.cleanup()
        raise ValueError("更新源没有可安装文件")
    try:
        commit = subprocess.check_output(["git", "-C", str(root), "rev-parse", "HEAD"], text=True).strip()
    except (subprocess.CalledProcessError, FileNotFoundError):
        h = hashlib.sha256()
        for path in sorted(files):
            h.update(path.relative_to(folder).as_posix().encode())
            h.update(path.read_bytes())
        commit = "local-" + h.hexdigest()[:32]
    return temporary, root, entry, folder, files, commit


def _snapshot(paths, release_id):
    base = RELEASES / release_id
    files_dir = base / "files"
    base.mkdir(parents=True, exist_ok=False)
    roots = []
    file_list = []
    for item in paths:
        path = safe(item)
        relative = rel(path)
        roots.append(relative)
        if path.is_dir():
            for child in path.rglob("*"):
                if child.is_file():
                    target = files_dir / child.relative_to(ROOT)
                    target.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(child, target)
                    file_list.append(child.relative_to(ROOT).as_posix())
        elif path.is_file():
            target = files_dir / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(path, target)
            file_list.append(relative)
    save(base / "manifest.json", {"release": release_id, "created_at": now(), "roots": roots, "files": file_list})
    return base


def _remove_root(relative):
    path = safe(ROOT / relative)
    if path.is_dir():
        shutil.rmtree(path)
    elif path.exists():
        path.unlink()


def _restore(release_dir):
    manifest = load(release_dir / "manifest.json")
    for root in manifest["roots"]:
        _remove_root(root)
    for relative in manifest["files"]:
        source = release_dir / "files" / relative
        target = safe(ROOT / relative)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)


def _clean_repo(allow_dirty):
    if allow_dirty or not (ROOT / ".git").is_dir():
        return
    result = subprocess.run(["git", "-C", str(ROOT), "status", "--porcelain"], capture_output=True, text=True, encoding="utf-8")
    if result.returncode == 0 and result.stdout.strip():
        raise ValueError("更新前工作区有未提交改动。请先提交、使用独立副本，或显式传入 --allow-dirty")


def _bump(version):
    parts = version.split(".")
    if len(parts) != 3 or not all(x.isdigit() for x in parts):
        raise ValueError(f"版本号不是三段数字 {version}")
    parts[-1] = str(int(parts[-1]) + 1)
    return ".".join(parts)


def update(reg, skills=None, source_dir=None, ref="main", dry_run=False, allow_dirty=False):
    validate_definition(reg)
    _clean_repo(allow_dirty)
    selected = [key_for(reg, x) for x in skills] if skills else list(reg["skills"])
    results = []
    for key in selected:
        temporary, root, source_entry, source_folder, source_files, commit = _candidate(reg, key, source_dir, ref)
        try:
            current = load(ROOT / "shared" / "sources.lock.json")[key]
            old_hash = current.get("entry_sha256")
            new_hash = sha(source_entry)
            changed = old_hash != new_hash or current.get("commit") != commit
            item = {"skill": key, "old_commit": current.get("commit"), "new_commit": commit,
                    "old_entry_sha256": old_hash, "new_entry_sha256": new_hash,
                    "changed": changed, "files": len(source_files)}
            if dry_run or not changed:
                results.append(item)
                continue
            version_before = reg["version"]
            version_after = _bump(version_before)
            lock_path = ROOT / "shared" / "sources.lock.json"
            files_path = ROOT / "shared" / "files.json"
            registry_path = ROOT / "registry.yaml"
            package_path = ROOT / "shared" / "package.json"
            lock = load(lock_path)
            files = load(files_path)
            source = dict(lock[key])
            source.update({"commit": commit if len(commit) == 40 else source.get("commit"),
                           "commit_date": dt.datetime.now(dt.timezone.utc).date().isoformat(),
                           "files": len(source_files), "entry_sha256": new_hash,
                           "entry_git_oid": git_blob(source_entry.read_bytes())})
            target = ROOT / "skills" / key
            release_id = f"{version_before}-before-{key}-{dt.datetime.now(dt.timezone.utc).strftime('%Y%m%dT%H%M%SZ')}"
            source_docs = list(source.get("source_docs", []))
            roots = [target, registry_path, lock_path, files_path, package_path, *[ROOT / p for p in source_docs]]
            release_dir = _snapshot(roots, release_id)
            try:
                temporary_target = ROOT / ".lifecycle" / ("install-" + key)
                if temporary_target.exists():
                    shutil.rmtree(temporary_target)
                shutil.copytree(source_folder, temporary_target)
                if target.exists():
                    shutil.rmtree(target)
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.move(str(temporary_target), str(target))
                for old in list(files):
                    if old == f"skills/{key}" or old.startswith(f"skills/{key}/"):
                        files.pop(old)
                for path in [p for p in target.rglob("*") if p.is_file() and "__pycache__" not in p.parts]:
                    data = path.read_bytes()
                    files[path.relative_to(ROOT).as_posix()] = [git_blob(data), hashlib.sha256(data).hexdigest()]
                for dest_rel in source_docs:
                    candidate_doc = root / Path(dest_rel).name
                    if candidate_doc.is_file():
                        destination = safe(ROOT / dest_rel)
                        destination.parent.mkdir(parents=True, exist_ok=True)
                        shutil.copy2(candidate_doc, destination)
                        data = destination.read_bytes()
                        files[dest_rel] = [git_blob(data), hashlib.sha256(data).hexdigest()]
                lock[key] = source
                registry = load(registry_path)
                registry["version"] = version_after
                save(registry_path, registry)
                package = load(package_path)
                package["registry.yaml"] = sha(registry_path)
                save(lock_path, lock)
                save(files_path, files)
                package["shared/files.json"] = sha(files_path)
                package["shared/sources.lock.json"] = sha(lock_path)
                save(package_path, package)
                check = subprocess.run([os.fspath(Path(os.sys.executable)), "-B", os.fspath(ROOT / "scripts" / "dispatch.py"), "check"],
                                       capture_output=True, text=True, encoding="utf-8", cwd=ROOT)
                if check.returncode:
                    raise RuntimeError(check.stderr.strip() or check.stdout.strip() or "更新后检查失败")
                st = state()
                st["skills"][key] = {"status": "active", "failures": 0, "last_update": now(), "reason": "更新后健康检查通过"}
                st["releases"].append({"id": release_id, "version_before": version_before, "version_after": version_after,
                                       "skill": key, "created_at": now(), "path": rel(release_dir)})
                st["events"].append({"at": now(), "action": "update", "skill": key, "release": release_id})
                write_state(st)
                item.update({"status": "updated", "version_before": version_before, "version_after": version_after,
                             "release": release_id})
            except Exception:
                _restore(release_dir)
                st = state()
                st["skills"][key] = {"status": "failed", "failures": int(st.get("skills", {}).get(key, {}).get("failures", 0)) + 1,
                                     "last_failure": now(), "reason": "更新失败，已回滚"}
                st["events"].append({"at": now(), "action": "update-rollback", "skill": key, "release": release_id})
                write_state(st)
                raise
            results.append(item)
        finally:
            if temporary:
                temporary.cleanup()
    changed = [x for x in results if x.get("changed")]
    return {"status": "dry-run" if dry_run else "updated" if changed else "current", "skills": results,
            "updated": len([x for x in changed if x.get("status") == "updated"]), "checked_at": now()}


def mark(reg, token, status, reason=""):
    key = key_for(reg, token)
    st = state()
    old = st["skills"].get(key, {})
    if status == "disabled":
        st["skills"][key] = {**old, "status": "disabled", "failures": int(old.get("failures", 0)) + 1,
                              "last_failure": now(), "reason": reason or "手动停用"}
        action = "disable"
    else:
        st["skills"][key] = {"status": "active", "failures": 0, "reason": "手动恢复", "recovered_at": now()}
        action = "recover"
    st["events"].append({"at": now(), "action": action, "skill": key, "reason": reason})
    write_state(st)
    return {"status": "ok", "skill": key, "state": st["skills"][key], "next": "plan 将尝试健康备用入口" if status == "disabled" else "入口已恢复"}


def apply_failover(plan, reg):
    definition = validate_definition(reg)
    changed = []
    for step in plan.get("steps", []):
        key = step["skill"]
        report = _skill_health(reg, key)
        if report["healthy"]:
            continue
        fallback = None
        for candidate in definition.get("fallbacks", {}).get(key, []):
            if _skill_health(reg, candidate)["healthy"]:
                fallback = candidate
                break
        if fallback is None:
            raise ValueError(f"Skill {key} 健康检查失败，且没有可用备用入口")
        original = step.copy()
        info = reg["skills"][fallback]
        for field in ("id", "skill", "name", "entry", "input", "output", "reason", "boundary", "requires"):
            if field in info:
                step[field] = info[field]
        step["reason"] = info.get("use", step.get("reason", ""))
        if step.get('synthesis_guide') and info['id'] == '46':
            import review_synthesis
            step['synthesis_focus'] = review_synthesis.FOCUS['46']
            if original['id'] in review_synthesis.IDS and plan.get('topic_plan'):
                step['output'] = original['output']
        step["failover_from"] = key
        step["failover_reason"] = report["reasons"]
        if plan.get("topic_plan", {}).get("writer") == reg["skills"][key].get("id"):
            plan["topic_plan"]["writer"] = info.get("id")
        changed.append({"from": key, "to": fallback, "reasons": report["reasons"]})
    if changed:
        plan.setdefault("notes", []).append("部分入口健康检查失败，已按生命周期策略切换备用入口。")
        plan["failover"] = changed
        routing = plan.setdefault("routing", {})
        routing["owners"] = [
            next((item["to"] for item in changed if item["from"] == owner), owner)
            for owner in routing.get("owners", [])
        ]
    return plan


def rollback(reg, release_id=None, dry_run=False):
    st = state()
    releases = st.get("releases", [])
    if not releases:
        raise ValueError("没有可回滚的版本快照")
    record = next((x for x in releases if x["id"] == release_id), releases[-1]) if release_id else releases[-1]
    directory = ROOT / record["path"]
    if not directory.is_dir():
        raise ValueError(f"回滚快照缺失 {record['path']}")
    if dry_run:
        return {"status": "dry-run", "release": record}
    _restore(directory)
    check = subprocess.run([os.fspath(Path(os.sys.executable)), "-B", os.fspath(ROOT / "scripts" / "dispatch.py"), "check"],
                           capture_output=True, text=True, encoding="utf-8", cwd=ROOT)
    if check.returncode:
        raise RuntimeError(check.stderr.strip() or check.stdout.strip() or "回滚后检查失败")
    st["events"].append({"at": now(), "action": "rollback", "release": record["id"]})
    write_state(st)
    return {"status": "rolled-back", "release": record, "check": load_json_text(check.stdout)}


def load_json_text(text):
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        return {"output": text.strip()}


def cli(reg, args):
    action = args.lifecycle_action
    if action == "status":
        report = health(reg, getattr(args, "skill", None))
        report["state"] = state()
        return report
    if action == "health":
        report = health(reg, getattr(args, "skill", None))
        if getattr(args, "record", False):
            st = state()
            for item in report["skills"]:
                if item["healthy"]:
                    old = st["skills"].get(item["skill"], {})
                    st["skills"][item["skill"]] = {**old, "status": "active", "last_health": report["checked_at"]}
            st["events"].append({"at": now(), "action": "health", "status": report["status"]})
            write_state(st)
        return report
    if action == "fail":
        return mark(reg, args.skill, "disabled", args.reason)
    if action == "recover":
        return mark(reg, args.skill, "active")
    if action == "update":
        return update(reg, getattr(args, "skill", None), getattr(args, "source_dir", None), args.ref, args.dry_run, args.allow_dirty)
    if action == "rollback":
        return rollback(reg, args.release, args.dry_run)
    raise ValueError(f"未知生命周期操作 {action}")
