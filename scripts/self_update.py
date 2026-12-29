"""Safe self-update management for the bundled research-writing Skill.

The package is checked before and after an update.  A local snapshot is kept
under ``.lifecycle`` and is used for rollback when the candidate or the
installed package fails validation.  Network failures leave the current
version in place so ordinary writing can continue.
"""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import os
import shutil
import subprocess
import tempfile
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CONFIG_NAME = "shared/self-update.json"
STATE_NAME = ".lifecycle/self-update.json"
RELEASE_DIR = ".lifecycle/self-updates"

MANAGED_ROOT_FILES = (
    ".gitattributes",
    ".gitignore",
    "README.md",
    "SKILL.md",
    "registry.yaml",
)
MANAGED_DIRS = ("agents", "assets", "docs", "references", "scripts", "shared", "skills", "workflows")
SKIP_PARTS = {".git", ".lifecycle", "__pycache__", ".venv", "venv"}


def now():
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def load_json(path, default=None):
    path = Path(path)
    if not path.is_file():
        return {} if default is None else default
    return json.loads(path.read_text(encoding="utf-8-sig"))


def save_json(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temporary.replace(path)


def sha(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1 << 18), b""):
            digest.update(block)
    return digest.hexdigest()


def version_tuple(value):
    parts = str(value).lstrip("v").split(".")
    if len(parts) != 3 or not all(part.isdigit() for part in parts):
        raise ValueError(f"版本号不是三段数字 {value}")
    return tuple(int(part) for part in parts)


def version(root=ROOT):
    return str(load_json(Path(root) / "registry.yaml").get("version", "0.0.0"))


def config(root=ROOT):
    path = Path(root) / CONFIG_NAME
    value = load_json(path)
    if value.get("schema_version") != 1:
        raise ValueError("自动更新配置版本不受支持")
    if not value.get("repository") or not value.get("ref"):
        raise ValueError("自动更新配置缺少 repository 或 ref")
    return value


def state(root=ROOT):
    value = load_json(Path(root) / STATE_NAME, {})
    value.setdefault("schema_version", 1)
    value.setdefault("enabled", None)
    value.setdefault("last_check_at", None)
    value.setdefault("last_update_at", None)
    value.setdefault("last_error", None)
    value.setdefault("releases", [])
    return value


def write_state(root, value):
    value["schema_version"] = 1
    value["updated_at"] = now()
    value["releases"] = value.get("releases", [])[-20:]
    save_json(Path(root) / STATE_NAME, value)


def enabled(root=ROOT, override=None):
    if override is not None:
        return bool(override)
    value = state(root)
    if value.get("enabled") is not None:
        return bool(value["enabled"])
    value = config(root)
    return bool(value.get("auto_update", True))


def set_enabled(root=ROOT, value=True):
    record = state(root)
    record["enabled"] = bool(value)
    record["last_error"] = None
    write_state(root, record)
    return {"status": "ok", "enabled": bool(value)}


def _skip(path):
    return any(part in SKIP_PARTS for part in Path(path).parts)


def managed_files(root):
    root = Path(root).resolve()
    found = set()
    for name in MANAGED_ROOT_FILES:
        path = root / name
        if path.is_file():
            found.add(path.relative_to(root).as_posix())
    for directory in MANAGED_DIRS:
        base = root / directory
        if not base.is_dir():
            continue
        for path in base.rglob("*"):
            if path.is_file() and not _skip(path.relative_to(root)):
                found.add(path.relative_to(root).as_posix())
    return sorted(found)


def _snapshot(root, release_id):
    root = Path(root).resolve()
    base = root / RELEASE_DIR / release_id
    files_dir = base / "files"
    base.mkdir(parents=True, exist_ok=False)
    records = []
    for relative in managed_files(root):
        source = root / relative
        target = files_dir / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)
        records.append(relative)
    save_json(base / "manifest.json", {"release": release_id, "created_at": now(), "files": records,
                                       "version": version(root), "git_commit": _git_commit(root)})
    return base


def _remove_managed(root, relative):
    path = Path(root) / relative
    if path.is_file() or path.is_symlink():
        path.unlink()


def _restore(root, snapshot):
    root = Path(root).resolve()
    snapshot = Path(snapshot).resolve()
    manifest = load_json(snapshot / "manifest.json")
    previous = set(manifest.get("files", []))
    for relative in managed_files(root):
        if relative not in previous:
            _remove_managed(root, relative)
    for relative in previous:
        source = snapshot / "files" / relative
        target = root / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)
    old_commit = manifest.get("git_commit")
    if old_commit and (root / ".git").is_dir():
        result = subprocess.run(["git", "-C", str(root), "reset", "--hard", old_commit],
                                capture_output=True, text=True, encoding="utf-8", timeout=60)
        if result.returncode:
            raise RuntimeError("无法恢复 Skill 的 Git 版本 " + (result.stderr.strip() or result.stdout.strip()))


def _candidate_files(root):
    return managed_files(root)


def _copy_candidate(root, candidate):
    root = Path(root).resolve()
    candidate = Path(candidate).resolve()
    old = set(managed_files(root))
    new = set(_candidate_files(candidate))
    for relative in sorted(old - new):
        _remove_managed(root, relative)
    for relative in sorted(new):
        source = candidate / relative
        target = root / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)


def _git_commit(path):
    try:
        return subprocess.check_output(["git", "-C", str(path), "rev-parse", "HEAD"],
                                      text=True, encoding="utf-8", stderr=subprocess.DEVNULL).strip()
    except (subprocess.CalledProcessError, FileNotFoundError):
        return None


def _candidate(root, source_dir=None, ref=None):
    root = Path(root).resolve()
    settings = config(root)
    temporary = None
    if source_dir:
        candidate = Path(source_dir).resolve()
        if not candidate.is_dir():
            raise ValueError(f"更新源目录不存在 {candidate}")
        if candidate == root:
            raise ValueError("更新源不能是当前 Skill 目录")
    else:
        temporary = tempfile.TemporaryDirectory(prefix="rw-self-update-")
        candidate = Path(temporary.name)
        repository = settings["repository"]
        target = f"https://github.com/{repository}.git"
        branch = ref or settings["ref"]
        result = subprocess.run(
            ["git", "clone", "--depth", "1", "--branch", branch, "--single-branch", target, str(candidate)],
            capture_output=True, text=True, encoding="utf-8",
            timeout=int(settings.get("timeout_seconds", 180)),
        )
        if result.returncode:
            temporary.cleanup()
            raise RuntimeError("无法获取 Skill 更新 " + (result.stderr.strip() or result.stdout.strip()))
    entry = candidate / "SKILL.md"
    registry = candidate / "registry.yaml"
    check = candidate / "scripts" / "dispatch.py"
    if not entry.is_file() or not registry.is_file() or not check.is_file():
        if temporary:
            temporary.cleanup()
        raise ValueError("更新源缺少主控入口或校验程序")
    return temporary, candidate, _git_commit(candidate)


def _remote_version(root, ref=None):
    settings = config(root)
    branch = ref or settings["ref"]
    repository = settings["repository"]
    url = f"https://raw.githubusercontent.com/{repository}/{branch}/registry.yaml"
    request = urllib.request.Request(url, headers={"User-Agent": "research-writing-self-update"})
    timeout = min(int(settings.get("timeout_seconds", 180)), 5)
    with urllib.request.urlopen(request, timeout=timeout) as response:
        data = response.read(1 << 20).decode("utf-8-sig")
    value = json.loads(data)
    if not value.get("version"):
        raise ValueError("远端 registry.yaml 缺少版本号")
    return str(value["version"])


def _run_check(root):
    root = Path(root).resolve()
    command = [os.fspath(Path(os.sys.executable)), "-B", os.fspath(root / "scripts" / "dispatch.py"), "check"]
    result = subprocess.run(command, cwd=root, capture_output=True, text=True, encoding="utf-8", timeout=120)
    return result.returncode == 0, (result.stdout.strip() or result.stderr.strip())


def _git_dirty(root):
    if not (Path(root) / ".git").is_dir():
        return False
    result = subprocess.run(["git", "-C", str(root), "status", "--porcelain", "--untracked-files=all"],
                            capture_output=True, text=True, encoding="utf-8", timeout=30)
    if result.returncode:
        raise RuntimeError("无法读取 Skill 工作区状态")
    return bool(result.stdout.strip())


def _normalise_remote(value):
    value = value.strip()
    if value.endswith(".git"):
        value = value[:-4]
    if value.startswith("git@github.com:"):
        value = "https://github.com/" + value.split(":", 1)[1]
    elif value.startswith("ssh://git@github.com/"):
        value = "https://github.com/" + value.split("github.com/", 1)[1]
    elif value.startswith("git://github.com/"):
        value = "https://github.com/" + value.split("github.com/", 1)[1]
    return value.rstrip("/")


def _git_remote_matches(root, repository):
    if not (Path(root) / ".git").is_dir():
        return False
    try:
        remote = subprocess.check_output(["git", "-C", str(root), "remote", "get-url", "origin"],
                                         text=True, encoding="utf-8", stderr=subprocess.DEVNULL).strip()
    except (subprocess.CalledProcessError, FileNotFoundError):
        return False
    return _normalise_remote(remote) == _normalise_remote("https://github.com/" + repository)


def _apply_candidate(root, candidate, settings, source_dir=None):
    """Apply a checked candidate while preserving a Git checkout when possible."""
    root = Path(root).resolve()
    if (root / ".git").is_dir() and source_dir is None:
        if not _git_remote_matches(root, settings["repository"]):
            raise RuntimeError("当前 Skill 的 origin 与自动更新仓库不一致")
        result = subprocess.run(["git", "-C", str(root), "fetch", "--depth", "1", "origin", settings["ref"]],
                                capture_output=True, text=True, encoding="utf-8", timeout=180)
        if result.returncode:
            raise RuntimeError("无法获取 Git 更新 " + (result.stderr.strip() or result.stdout.strip()))
        result = subprocess.run(["git", "-C", str(root), "reset", "--hard", "FETCH_HEAD"],
                                capture_output=True, text=True, encoding="utf-8", timeout=60)
        if result.returncode:
            raise RuntimeError("无法切换到新版本 " + (result.stderr.strip() or result.stdout.strip()))
        return
    _copy_candidate(root, candidate)


def _within_interval(record, settings, force):
    if force:
        return False
    stamp = record.get("last_check_at")
    if not stamp:
        return False
    try:
        checked = dt.datetime.fromisoformat(stamp.replace("Z", "+00:00"))
    except ValueError:
        return False
    age = (dt.datetime.now(dt.timezone.utc) - checked).total_seconds()
    return age < max(0, int(settings.get("check_interval_seconds", 86400)))


def check_and_update(root=ROOT, *, source_dir=None, ref=None, force=False, auto_update=None,
                     dry_run=False, allow_dirty=False):
    """Check the package and safely install a newer released version.

    The function is intentionally non-fatal for unavailable network checks.
    It returns a record so callers can continue using the pinned local version.
    """
    root = Path(root).resolve()
    settings = config(root)
    record = state(root)
    current = version(root)
    if auto_update is None:
        auto_update = enabled(root)
    if not auto_update:
        result = {"status": "disabled", "version": current, "enabled": False}
        record["last_status"] = result["status"]
        write_state(root, record)
        return result
    if _within_interval(record, settings, force) and source_dir is None:
        return {"status": "checked-recently", "version": current, "enabled": True,
                "last_check_at": record.get("last_check_at")}
    record["last_check_at"] = now()
    record["last_error"] = None
    if source_dir is None:
        try:
            advertised = _remote_version(root, ref)
            current_tuple = version_tuple(current)
            advertised_tuple = version_tuple(advertised)
            record["latest_version"] = advertised
            if advertised_tuple < current_tuple:
                result = {"status": "newer-local", "version": current, "latest_version": advertised}
                record["last_status"] = result["status"]
                write_state(root, record)
                return result
            if advertised_tuple == current_tuple:
                result = {"status": "current", "version": current, "latest_version": advertised}
                record["last_status"] = result["status"]
                write_state(root, record)
                return result
        except (OSError, ValueError, TypeError, urllib.error.URLError, urllib.error.HTTPError) as error:
            record["last_error"] = str(error)
            record["last_status"] = "unavailable"
            write_state(root, record)
            return {"status": "unavailable", "version": current, "error": str(error)}
    try:
        temporary, candidate, commit = _candidate(root, source_dir, ref)
    except (OSError, RuntimeError, ValueError, subprocess.SubprocessError) as error:
        record["last_error"] = str(error)
        record["last_status"] = "unavailable"
        write_state(root, record)
        return {"status": "unavailable", "version": current, "error": str(error)}
    try:
        candidate_version = version(candidate)
        version_tuple(candidate_version)
        if not settings.get("allow_prerelease", False) and "-" in candidate_version:
            raise ValueError("候选版本含预发行标记")
        valid, detail = _run_check(candidate)
        if not valid:
            raise ValueError("候选版本校验失败 " + detail)
        current_tuple = version_tuple(current)
        candidate_tuple = version_tuple(candidate_version)
        record.update({"latest_version": candidate_version, "latest_commit": commit})
        if candidate_tuple < current_tuple:
            result = {"status": "newer-local", "version": current, "latest_version": candidate_version}
            record["last_status"] = result["status"]
            write_state(root, record)
            return result
        if candidate_tuple == current_tuple:
            if commit and record.get("current_commit") and commit != record.get("current_commit"):
                result = {"status": "same-version-different-commit", "version": current,
                          "latest_version": candidate_version}
                record["last_status"] = result["status"]
                record["last_error"] = "远端提交变化但版本号未增加，已停止自动更新"
                write_state(root, record)
                return result
            result = {"status": "current", "version": current, "latest_version": candidate_version}
            record["current_commit"] = commit or record.get("current_commit")
            record["last_status"] = result["status"]
            write_state(root, record)
            return result
        if dry_run:
            result = {"status": "available", "version": current, "latest_version": candidate_version,
                      "commit": commit}
            record["last_status"] = result["status"]
            write_state(root, record)
            return result
        if _git_dirty(root) and not allow_dirty:
            result = {"status": "deferred-dirty", "version": current, "latest_version": candidate_version,
                      "reason": "Skill 目录有未提交改动"}
            record["last_status"] = result["status"]
            record["last_error"] = result["reason"]
            write_state(root, record)
            return result
        old_check, old_detail = _run_check(root)
        if not old_check:
            result = {"status": "deferred-invalid-local", "version": current, "reason": old_detail}
            record["last_status"] = result["status"]
            record["last_error"] = "本地版本校验失败，未覆盖旧文件"
            write_state(root, record)
            return result
        release_id = f"{current}-before-{candidate_version}-{dt.datetime.now(dt.timezone.utc).strftime('%Y%m%dT%H%M%SZ')}"
        snapshot = _snapshot(root, release_id)
        try:
            _apply_candidate(root, candidate, settings, source_dir=source_dir)
            checked, detail = _run_check(root)
            if not checked:
                raise RuntimeError("更新后校验失败 " + detail)
        except Exception:
            _restore(root, snapshot)
            restored, detail = _run_check(root)
            if not restored:
                raise RuntimeError("更新失败且回滚后校验失败 " + detail)
            result = {"status": "rolled-back", "version": version(root), "latest_version": candidate_version,
                      "release": release_id}
            record["last_status"] = result["status"]
            record["last_error"] = "更新后校验失败，已恢复原版本"
            record.setdefault("releases", []).append({"id": release_id, "version": current,
                                                        "candidate": candidate_version, "status": "rolled-back"})
            write_state(root, record)
            return result
        record.update({"current_commit": commit, "last_update_at": now(), "last_status": "updated"})
        record.setdefault("releases", []).append({"id": release_id, "version": current,
                                                    "candidate": candidate_version, "status": "updated"})
        write_state(root, record)
        return {"status": "updated", "version": candidate_version, "previous_version": current,
                "commit": commit, "release": release_id}
    except (OSError, RuntimeError, ValueError, subprocess.SubprocessError) as error:
        record["last_error"] = str(error)
        record["last_status"] = "unavailable"
        write_state(root, record)
        return {"status": "unavailable", "version": current, "error": str(error)}
    finally:
        if temporary:
            temporary.cleanup()


def rollback(root=ROOT, release_id=None):
    root = Path(root).resolve()
    record = state(root)
    releases = [item for item in record.get("releases", []) if item.get("status") in ("updated", "rolled-back")]
    if release_id:
        selected = next((item for item in releases if item.get("id") == release_id), None)
    else:
        selected = next((item for item in reversed(releases) if item.get("status") == "updated"), None)
    if not selected:
        raise ValueError("没有可回滚的自动更新快照")
    snapshot = root / RELEASE_DIR / selected["id"]
    if not (snapshot / "manifest.json").is_file():
        raise ValueError(f"自动更新快照缺失 {selected['id']}")
    _restore(root, snapshot)
    checked, detail = _run_check(root)
    if not checked:
        raise RuntimeError("回滚后校验失败 " + detail)
    record["last_status"] = "rolled-back-manually"
    record["last_rollback_at"] = now()
    write_state(root, record)
    return {"status": "rolled-back", "version": version(root), "release": selected["id"]}


def status(root=ROOT):
    settings = config(root)
    record = state(root)
    return {"status": record.get("last_status", "never-checked"), "version": version(root),
            "enabled": enabled(root), "repository": settings["repository"], "ref": settings["ref"],
            "last_check_at": record.get("last_check_at"), "last_update_at": record.get("last_update_at"),
            "latest_version": record.get("latest_version"), "last_error": record.get("last_error"),
            "releases": record.get("releases", [])}
