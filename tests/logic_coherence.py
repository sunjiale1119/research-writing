"""Regression checks for the mainline and logical-coherence writing gate."""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(sys.argv[1] if len(sys.argv) > 1 else Path(__file__).parents[1]).resolve()


def require_all(text: str, markers: tuple[str, ...], label: str) -> None:
    missing = [marker for marker in markers if marker not in text]
    assert not missing, f"{label}: missing {missing}"


def main() -> None:
    skill = (ROOT / "SKILL.md").read_text(encoding="utf-8")
    writing = (ROOT / "references" / "writing.md").read_text(encoding="utf-8")
    depth = (ROOT / "references" / "depth.md").read_text(encoding="utf-8")
    review = (ROOT / "references" / "review-quality.md").read_text(encoding="utf-8")
    full = (ROOT / "workflows" / "full-paper.md").read_text(encoding="utf-8")
    review_workflow = (ROOT / "workflows" / "review-paper.md").read_text(encoding="utf-8")
    report = (ROOT / "workflows" / "research-report.md").read_text(encoding="utf-8")

    require_all(writing, (
        "主线先行与章节推导", "argument-map.json", "中心研究问题",
        "判断—依据—解释—边界—衔接", "相邻章节之间必须存在明确的承接句",
    ), "writing mainline contract")
    require_all(depth, (
        "主线与论证图", "3—5 个子主张", "证据支持", "竞争解释",
        "下一步推论",
    ), "depth argument map")
    require_all(review, (
        "综述主线与证据递进", "现有研究沿哪些路径回答",
        "逐节标注该节的子问题、核心判断、证据和下一节承接点",
        "主线断裂、章节跳跃", "结论逐项回答研究问题",
    ), "review coherence gate")
    # The main controller must link the coherence contract to a complete-paper
    # handoff, while each long-form workflow carries the same obligation.
    require_all(skill, ("主线与逻辑硬约束", "argument-map.json", "逻辑审查", "主线断裂"), "controller coherence routing")
    workflow_markers = {
        "full-paper": ("主线", "章节", "结论"),
        "review-paper": ("综合必须回到问题", "研究空白", "结论"),
        "research-report": ("研究问题", "研究空白", "结论"),
    }
    for name, text in (("full-paper", full), ("review-paper", review_workflow), ("research-report", report)):
        require_all(text, workflow_markers[name], f"{name} coherence handoff")
    print(json.dumps({
        "passed": 6,
        "checks": ["argument map", "claim-evidence-conclusion chain", "chapter transitions", "question-to-conclusion closure"],
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
