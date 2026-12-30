"""Regression checks for the structured review-writing quality gate."""
from __future__ import annotations

import json
import sys
from pathlib import Path


ROOT = Path(sys.argv[1] if len(sys.argv) > 1 else Path(__file__).parents[1]).resolve()


def main():
    quality = (ROOT / "references" / "review-quality.md").read_text(encoding="utf-8")
    workflow = (ROOT / "workflows" / "review-paper.md").read_text(encoding="utf-8")
    required_quality = [
        "literature-evidence-matrix", "四项条件", "适用任务与数据条件",
        "横向可比性与证据强度", "证据缺口 → 对当前结论的影响 → 可执行的研究设计",
        "学术表达门槛", "不得把完整综述标为已交付", "图表位置与正文引用",
    ]
    for marker in required_quality:
        assert marker in quality, marker
    for marker in ("综述质量门槛", "分路径必须同构", "综合必须回到问题"):
        assert marker in workflow, marker
    registry = json.loads((ROOT / "registry.yaml").read_text(encoding="utf-8"))
    assert registry["version"] == "0.12.10"
    print(json.dumps({"passed": len(required_quality) + 3,
                      "checks": ["review quality reference", "review workflow routing", "version"]},
                     ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
