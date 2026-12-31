"""Synthetic sentences only. No manuscripts, external models, or network calls."""
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT = Path(sys.argv[1] if len(sys.argv) > 1 else Path(__file__).parents[1]).resolve()
sys.path.insert(0, str(ROOT / "scripts"))
import review_prose as prose
import router


def reject(text, rows, reason):
    try:
        prose.validate(text, rows, prose.inspect(text))
    except ValueError as exc:
        assert reason in str(exc), (reason, str(exc))
    else:
        raise AssertionError(f"Expected rejection: {reason}")


def check_text():
    chain = "本研究采用叙述性综述方法，纳入３６篇中英文论文，从三个方面总结相关研究，重点比较各项实验。"
    instructions = "若缺少高峰期记录，应先检查采样间隔。若记录完整，应核实设备时间。"
    normal = "通勤需求随时段变化，固定权重可能低估高峰时段的拥堵程度。"
    for heading in ("摘要　", "摘 要：", "【摘要】", "### 摘要\n\n", "**摘要**：", "中文摘要："):
        text = ("# 演示\n\n" + heading + chain + "\n\n关键词　测试\n\n"
                "English title　Example\nAbstract　Example\nKeywords　Test\n"
                "## 一、引言\n\n" + instructions + "\n\n" + normal +
                "\n\n> " + chain + "\n\n|文本|" + chain + "|\n\n```\n" + chain +
                "\n```\n\n## 参 考 文 献\n[1] " + chain)
        result = prose.inspect(text)
        assert result["required_axes"] == ["abstract", "opening", "prose"]
        assert result["counts"] == {"workflow": 1, "checklist": 1}, result
        assert [item["excerpt"] for item in result["findings"]] == [chain, instructions]
        for f in result["findings"]:
            assert f["excerpt"].splitlines()[0] in text.splitlines()[f["line"] - 1]
        a = dict(axis="abstract", excerpt=chain, action="revise")
        b = dict(axis="prose", excerpt=instructions, action="addressed")
        first = dict(axis="opening", excerpt=instructions.split("。")[0]+"。", action="addressed")
        prose.validate(text, [a,first,b], result)
        reject(text, [a,b], "opening")
        reject(text, [b], "abstract")
        reject(text, [a,first], "prose")
        reject(text, [dict(a, excerpt=normal), b], "对应段落")
        reject(text, [a, first, dict(b, action="limit")], "研究局限")
        reject(text, [a, first, dict(b, excerpt=normal)], "提示")
    for specimen in (chain, chain.replace("，纳入", "。纳入"), chain.replace("纳入", "纳\n入\n")):
        for slot in ("摘要：", "## 研究范围\n", "## 结论\n"):
            assert prose.inspect(slot + specimen)["findings"][0]["code"] == "workflow"
    assert prose.signal("本文采用叙述性综述方法，选取二十篇研究。") == "workflow"
    assert prose.signal("按年龄检验差异、按收入检验差异、按地区检验差异。") == "checklist"
    assert prose.signal("设想读者需要选择交通工具。") == "reader_aside"
    for item in [normal, "本文纳入了二十一篇文献。", "共纳入12项研究，其中两项报告负结果。",
                 "本研究采用系统综述方法，最终纳入24项研究。", "本文从三个角度分析这一现象。",
                 "若干研究显示，改道会改变车流分布。", "若抽样仅覆盖工作日，周末出行的估计可能有偏。"]:
        assert not prose.inspect("摘要：" + item)["findings"], item
    assert not prose.inspect("Abstract: No Chinese text.")["required_axes"]
    assert prose.inspect("## 讨论\n" + normal)["required_axes"] == ["prose"]
    assert prose.inspect("摘要：" + normal)["required_axes"] == ["abstract"]


def routing():
    reg = json.loads((ROOT / "registry.yaml").read_text("utf-8"))
    for task in ("这篇综述的摘要不够学术", "只分析这篇综述摘要的语言，不改稿",
                 "检查这篇文献综述摘要的语言是否学术", "这份稿件的语言风格很奇怪，也不学术化"):
        plan = router.suggest(reg, task)
        assert [s["id"] for s in plan["steps"]] == ["22"], (task, plan)
        assert plan["constraints"]["read_only"] and not plan["constraints"]["editable_fields"]
        assert "topic_plan" not in plan
    for task in ("为这篇中文综述重写摘要，正文不动", "中文叙述性综述，修改摘要", "只写这篇综述的摘要"):
        plan = router.suggest(reg, task)
        assert len(plan["steps"]) == 1 and plan["steps"][0]["prose_focus"]
        assert plan["constraints"]["scope"] == ["abstract"] and plan["constraints"]["protect_body"]
    for task in ("只检查中文论文的 DOI", "只润色这篇综述的英文摘要", "只改系统综述的摘要", "只润色论文的摘要"):
        assert all("prose_focus" not in s for s in router.suggest(reg, task)["steps"]), task


def cli():
    with TemporaryDirectory() as td:
        draft, trace = Path(td) / "fixture.md", Path(td) / "note.json"
        draft.write_text("摘要：设想读者想知道某条线路的客流量。", encoding="utf-8-sig")
        before = draft.read_bytes()
        cmd = [sys.executable, "-B", "-X", "utf8", "scripts/dispatch.py", "review", "prose",
               str(draft), "--trace", str(trace)]
        result = subprocess.run(cmd, cwd=ROOT, capture_output=True, encoding="utf8", check=True)
        data = json.loads(result.stdout)
        assert data["operation"] == "review.prose" and data["status"] == "needs-inspection"
        assert data == json.loads(trace.read_text("utf8"))
        assert draft.read_bytes() == before
        assert subprocess.run(cmd, cwd=ROOT, capture_output=True).returncode != 0


if __name__ == "__main__":
    check_text()
    routing()
    cli()
    print("passed prose matching, anchored decisions, routing, and read-only CLI")
