"""Lifecycle update, health, failover and rollback tests in an isolated copy."""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path


PACKAGE = Path(sys.argv[1] if len(sys.argv) > 1 else Path(__file__).parents[1]).resolve()


def call(root, *args, expect=0):
    result = subprocess.run([sys.executable, "-B", "scripts/dispatch.py", *args], cwd=root,
                            capture_output=True, text=True, encoding="utf-8")
    assert result.returncode == expect, (args, result.returncode, result.stdout, result.stderr)
    return json.loads(result.stdout) if result.stdout.strip() else {}


def main():
    passed = []
    with tempfile.TemporaryDirectory(prefix="rw-lifecycle-") as directory:
        root = Path(directory) / "research-writing"
        shutil.copytree(PACKAGE, root, ignore=shutil.ignore_patterns(".git", ".lifecycle", "__pycache__", "*.pyc"))
        checked = call(root, "check")
        assert checked["version"] == "0.13.1" and checked["lifecycle"]["healthy"] == 48
        passed.append("baseline health")

        call(root, "lifecycle", "fail", "--skill", "01", "--reason", "test primary unavailable")
        plan = call(root, "plan", "--task", "以城市热岛为题写一篇中文论文")
        assert plan["failover"][0]["from"] == "science-research-writing"
        assert plan["failover"][0]["to"] == "research-paper-writing"
        assert plan["routing"]["owners"] == ["research-paper-writing"]
        assert plan["topic_plan"]["writer"] == "05"
        passed.append("automatic failover")
        call(root, "lifecycle", "recover", "--skill", "01")
        assert call(root, "lifecycle", "health")["status"] == "ok"
        passed.append("manual recovery")

        source = Path(directory) / "upstream"
        target = source / "skills" / "science-research-writing"
        shutil.copytree(root / "skills" / "science-research-writing", target)
        entry = target / "SKILL.md"
        entry.write_text(entry.read_text(encoding="utf-8") + "\nLifecycle update fixture.\n", encoding="utf-8")
        preview = call(root, "lifecycle", "update", "--skill", "01", "--source-dir", source, "--dry-run")
        assert preview["status"] == "dry-run" and preview["skills"][0]["changed"]
        applied = call(root, "lifecycle", "update", "--skill", "01", "--source-dir", source)
        assert applied["status"] == "updated" and applied["updated"] == 1
        series, patch = checked["version"].rsplit(".", 1)
        next_version = f"{series}.{int(patch)+1}"
        assert applied["skills"][0]["version_before"] == checked["version"]
        assert applied["skills"][0]["version_after"] == next_version
        assert call(root, "check")["version"] == next_version
        release = call(root, "lifecycle", "status")["state"]["releases"][-1]["id"]
        passed.append("offline update")
        rolled = call(root, "lifecycle", "rollback", "--release", release)
        assert rolled["status"] == "rolled-back" and call(root, "check")["version"] == "0.13.1"
        passed.append("rollback")

        bad = Path(directory) / "bad-upstream"
        shutil.copytree(root / "skills" / "science-research-writing", bad / "skills" / "science-research-writing")
        bad_entry = bad / "skills" / "science-research-writing" / "SKILL.md"
        bad_entry.write_text(bad_entry.read_text(encoding="utf-8").replace("name: science-research-writing", "name: invalid-skill"), encoding="utf-8")
        call(root, "lifecycle", "update", "--skill", "01", "--source-dir", bad, expect=2)
        assert call(root, "check")["version"] == "0.13.1"
        assert call(root, "lifecycle", "health", "--skill", "01", expect=3)["status"] == "degraded"
        call(root, "lifecycle", "recover", "--skill", "01")
        passed.append("failed update auto-rollback")
    print(json.dumps({"passed": len(passed), "cases": passed}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
