"""Regression tests for the default figure requirement on complete manuscripts."""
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
    review = router.suggest(
        REG,
        "围绕知识图谱在医疗问答中的应用，写一篇中文叙述性文献综述，覆盖2019-2025，"
        "允许检索公开网络和CNKI，面向博士生，8000字，需要比较表",
    )
    ids = [item["id"] for item in review["steps"]]
    check(review["figure_policy"]["required"], "完整综述默认应要求图表")
    check(ids.index("21") < ids.index("20") and ids.index("20") < ids.index("02"),
          "综述应在主笔前调用科研绘图和图注入口")
    check(all("when" not in item for item in review["steps"] if item["id"] in ("20", "21")),
          "默认图表不能因为没有观测数据而被条件跳过")

    plain = router.suggest(REG, "写一篇机器学习论文")
    plain_ids = [item["id"] for item in plain["steps"]]
    check(plain_ids[-2:] == ["21", "20"], "没有附件的完整论文也应保留图表交接")

    denied = router.suggest(REG, "写一篇机器学习论文，纯文字")
    check(not denied["figure_policy"]["required"], "用户明确要求纯文字时应记录图表例外")
    check(not {"20", "21"}.intersection(item["id"] for item in denied["steps"]),
          "明确禁图时不应调用图表入口")

    print(json.dumps({"passed": 3, "checks": ["review figure gate", "paper figure gate", "explicit no-figure exception"]},
                     ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
