"""Check that automatic-update decisions are visible to callers."""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace


PACKAGE = Path(sys.argv[1] if len(sys.argv) > 1 else Path(__file__).parents[1]).resolve()


def call(root, *args):
    env = os.environ.copy()
    env["RESEARCH_WRITING_AUTO_UPDATE"] = "0"
    result = subprocess.run([sys.executable, "-B", "scripts/dispatch.py", *args], cwd=root,
                            capture_output=True, text=True, encoding="utf-8", env=env)
    assert result.returncode == 0, (args, result.returncode, result.stdout, result.stderr)
    return json.loads(result.stdout)


def main():
    sys.path.insert(0, str(PACKAGE / "scripts"))
    import dispatch

    plan = call(PACKAGE, "plan", "--task", "写一篇关于知识图谱的中文文献综述")
    assert plan["self_update"]["status"] == "disabled"
    assert plan["self_update"]["checked"] is False

    with tempfile.TemporaryDirectory(prefix="rw-auto-update-visibility-") as directory:
        project = Path(directory) / "project"
        project.mkdir()
        (project / "progress.json").write_text("{}", encoding="utf-8")
        os.environ.pop("RESEARCH_WRITING_AUTO_UPDATE", None)
        skipped = dispatch._auto_update_skip(SimpleNamespace(command="progress", project=project))
        assert skipped["status"] == "pinned-project"
        assert skipped["checked"] is False

    print(json.dumps({"passed": 3, "checks": [
        "disabled status is visible", "checked flag is explicit", "active project pin is visible"
    ]}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
