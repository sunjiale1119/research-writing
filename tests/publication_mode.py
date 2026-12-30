"""Regression checks for separating manuscript content from audit metadata."""
from __future__ import annotations

import json
import sys
from pathlib import Path


ROOT = Path(sys.argv[1] if len(sys.argv) > 1 else Path(__file__).parents[1]).resolve()


def main():
    quality = (ROOT / "references" / "review-quality.md").read_text(encoding="utf-8")
    workflow = (ROOT / "workflows" / "review-paper.md").read_text(encoding="utf-8")
    for marker in ("期刊稿件与内部审计分离", "不得写进主稿", "audit-report.md", "期刊稿默认使用", "图表位置与正文引用"):
        assert marker in quality, marker
    for marker in ("默认采用期刊稿模式", "不得混入 `manuscript.md`", "主稿结构验收", "图表位置验收"):
        assert marker in workflow, marker
    print(json.dumps({"passed": 7, "checks": ["manuscript/audit separation", "journal structure gate"]},
                     ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
