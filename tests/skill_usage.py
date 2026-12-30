"""Tests for the mandatory actual-Skill disclosure manifest."""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(sys.argv[1] if len(sys.argv) > 1 else Path(__file__).parents[1]).resolve()
sys.path.insert(0, str(ROOT / "scripts"))
import dispatch
import progress

REG = json.loads((ROOT / "registry.yaml").read_text(encoding="utf-8"))


def check(condition, message):
    if not condition:
        raise AssertionError(message)


def main():
    steps = [
        {"id": "06", "skill": "rw-research-question", "requires": []},
        {"id": "43", "skill": "nature-response", "requires": ["nature-shared"]},
    ]
    planned = dispatch.planned_skill_manifest(REG, steps)
    check(planned["used"] == [], "plan 不能把候选入口标成已使用")
    check([item["id"] for item in planned["planned_not_run"]] == ["06", "43", "45"],
          "计划清单应包含主责入口和共享依赖")

    history = [{"id": "06", "skill": "rw-research-question",
                "files": [{"path": "question.json"}]}]
    manifest = progress.skill_manifest(REG, {"steps": steps}, history, skipped=["43"])
    check(manifest["controller"]["skill"] == "research-writing", "应记录主控入口")
    check(manifest["used"][0]["id"] == "06" and manifest["used"][0]["evidence"] == ["question.json"],
          "实际使用入口应带交接依据")
    check([item["id"] for item in manifest["skipped"]] == ["43", "45"],
          "条件跳过应包含共享依赖")
    check(manifest["planned_not_run"] == [], "没有剩余步骤时不应保留计划入口")
    print(json.dumps({"passed": 3, "checks": ["plan disclosure", "completed evidence", "skipped dependency"]},
                     ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
