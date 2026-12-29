"""Offline tests for safe self-update, disablement and rollback."""
from __future__ import annotations

import hashlib
import json
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(sys.argv[1] if len(sys.argv) > 1 else Path(__file__).parents[1]).resolve()
sys.path.insert(0, str(ROOT / "scripts"))
import self_update


def copy_package(source, target):
    shutil.copytree(source, target, ignore=shutil.ignore_patterns(".git", ".lifecycle", "__pycache__", "*.pyc"))


def bump(root, new_version):
    registry_path = root / "registry.yaml"
    registry = json.loads(registry_path.read_text(encoding="utf-8"))
    registry["version"] = new_version
    registry_path.write_text(json.dumps(registry, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    package_path = root / "shared" / "package.json"
    package = json.loads(package_path.read_text(encoding="utf-8"))
    package["registry.yaml"] = hashlib.sha256(registry_path.read_bytes()).hexdigest()
    package_path.write_text(json.dumps(package, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def main():
    base_version = self_update.version(ROOT)
    with tempfile.TemporaryDirectory(prefix="rw-self-update-test-") as directory:
        base = Path(directory)
        old = base / "old"
        candidate = base / "candidate"
        copy_package(ROOT, old)
        copy_package(ROOT, candidate)
        bump(candidate, "99.0.0")

        disabled = self_update.set_enabled(old, value=False)
        assert disabled["enabled"] is False
        result = self_update.check_and_update(old, source_dir=candidate, force=True)
        assert result["status"] == "disabled" and self_update.version(old) == base_version

        self_update.set_enabled(old, value=True)
        result = self_update.check_and_update(old, source_dir=candidate, force=True)
        assert result["status"] == "updated" and self_update.version(old) == "99.0.0"
        rolled = self_update.rollback(old)
        assert rolled["status"] == "rolled-back" and self_update.version(old) == base_version

        failing = base / "failing"
        copy_package(ROOT, failing)
        calls = {"failed": False}
        original_check = self_update._run_check

        def one_failed_check(path):
            path = Path(path).resolve()
            if path == failing.resolve() and self_update.version(path) == "99.0.0" and not calls["failed"]:
                calls["failed"] = True
                return False, "forced post-install failure"
            return original_check(path)

        self_update._run_check = one_failed_check
        try:
            result = self_update.check_and_update(failing, source_dir=candidate, force=True)
        finally:
            self_update._run_check = original_check
        assert result["status"] == "rolled-back" and self_update.version(failing) == base_version

    print(json.dumps({"passed": 4, "checks": ["disable", "update", "manual rollback", "failed update rollback"]},
                     ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
