"""Routing tests for broad research-report and literature-review requests."""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(sys.argv[1] if len(sys.argv) > 1 else Path(__file__).parents[1]).resolve()
sys.path.insert(0, str(ROOT / "scripts"))
import router

REG = json.loads((ROOT / "registry.yaml").read_text(encoding="utf-8"))


def check(condition, message):
    if not condition:
        raise AssertionError(message)


def main():
    broad = router.suggest(REG, "帮我做一个关于知识图谱的深度研究/文献综述")
    check(broad["status"] == "clarify", "宽泛主题应暂停并提问")
    check(broad["steps"] == [], "澄清前不能生成执行步骤")
    ids = {item["id"] for item in broad["clarification"]["questions"]}
    check({"focus", "deliverable", "depth_length", "time_range", "sources"} <= ids,
          "宽泛综述应询问范围、稿型、深度、时间和来源")

    report = router.suggest(
        REG,
        "围绕知识图谱在医疗问答中的应用，写一份中文调研报告，覆盖2019-2025，"
        "允许检索公开网络和CNKI，面向项目立项，8000字，需要比较表和建议清单",
    )
    report_ids = [item["id"] for item in report["steps"]]
    check(report["status"] == "plan" and report["workflow"] == "research-report",
          "完整调研报告应进入专用流程")
    check(report_ids.index("06") < report_ids.index("11") < report_ids.index("12") < report_ids.index("01"),
          "调研报告应先界定问题再检索、精读、综合和成稿")

    review = router.suggest(
        REG,
        "围绕知识图谱在医疗问答中的应用，写一篇中文叙述性文献综述，覆盖2019-2025，"
        "允许检索公开网络和CNKI，面向博士生，8000字，需要比较表",
    )
    check(review["status"] == "plan" and review["workflow"] == "review-paper",
          "完整综述应进入综述流程")

    print(json.dumps({"passed": 3, "checks": ["broad clarification", "research report", "literature review"]},
                     ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
