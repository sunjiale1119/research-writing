"""Offline CLI coverage for review briefs, exemplars and read-only guidance."""
import contextlib
import io
import json
import os
from pathlib import Path
import sys
import tempfile
from unittest.mock import patch

ROOT = Path(sys.argv[1] if len(sys.argv) > 1 else Path(__file__).parents[1]).resolve()
sys.path.insert(0, str(ROOT / "scripts"))
import dispatch

TASK = ("围绕医保欺诈识别的机器学习方法与核查证据，写一篇中文结构化叙述性文献综述，"
        "近五年，允许检索公开网络和CNKI，面向博士生，8000字，需要比较表")
GUIDE = "references/review-quality.md"
QUALITY = (ROOT / GUIDE).read_text(encoding="utf-8-sig")
EDITOR = "academic-writing-skills-zh-cn"


def cli(*args):
    stream = io.StringIO()
    with patch.object(sys, "argv", ["dispatch.py", *map(str, args)]), contextlib.redirect_stdout(stream):
        assert dispatch.main() == 0
    return json.loads(stream.getvalue())


def plans():
    example = cli("plan", "--task", "请综述近五年检索增强生成中检索范围对答案可靠性的影响，"
                  "面向计算机方向研究生，中文约 8000 字，允许公开检索，优先同行评议文献，写成叙述性综述")
    assert example["status"] == "plan" and example["topic_plan"]["writer"] == "02"
    assert example["topic_plan"]["topic"] == "检索增强生成中检索范围对答案可靠性的影响"
    comparative = cli("plan", "--read", "--have", "samples", "--task", "请用同样的题目《城市交通网络时空特征建模方法综述》写一篇中文期刊叙述性综述，"
                      "面向交通研究者，约22000字，截至2025年9月22日，允许公开检索中英文论文，交Word和PDF")
    assert comparative["topic_plan"]["writer"] == "02" and comparative["constraints"]["language"] == "zh"
    assert "不利结果" in comparative["academic_style_guide"] and "同题样文对照" in comparative["review_guide"]
    assert "分类图" in comparative["review_guide"]
    assert "academic_style_guide" not in cli("plan", "--task", "只查文献的 DOI", "--read")
    # Exercise the published prompt. Restricting the tool must preserve both
    # explicit permission to search and an independent restriction on sources.
    prompt = next(line.removeprefix("> ") for line in
                  (ROOT / "README.md").read_text(encoding="utf-8").splitlines()
                  if line.startswith("> $research-writing 请以《大语言模型检索增强生成算法综述》"))
    planned = cli("plan", "--task", prompt)
    assert planned["constraints"]["available"] == ["samples"]
    assert "style_reference" in planned["steps"][0]
    assert planned["topic_plan"]["source"] == "public" and not planned["constraints"]["offline"]
    assert planned["topic_plan"]["writer"] == "02" and not planned["topic_plan"]["conditional"]
    assert [s["id"] for s in planned["steps"]] == "06 09 27 30 11 12 48 08 07 21 20 02 41 26 32 31".split()
    for rule in ("不联网", "只用我给的材料", "仅用附件中的文献", "只用样文", "只用 Research Writing 中已有的文献"):
        limited = cli("plan", "--task", prompt + rule + "。", "--have", "samples")
        assert limited["constraints"]["offline"] and limited["topic_plan"]["source"] == "provided_only"
        assert not {"09","10"} & {s["id"] for s in limited["steps"]}
    switched = prompt.replace("中文叙述性综述", "英文叙述性综述").replace("中英文研究", "中文论文")
    assert cli("plan", "--task", switched, "--have", "samples")["topic_plan"]["writer"] == "22"
    base = cli("plan", "--task", TASK)
    assert "review_guide" not in base and GUIDE in base["guides"]
    assert base["topic_plan"]["topic"] == "医保欺诈识别的机器学习方法与核查证据"
    for task, flag, writer in [
        (TASK, ["--have", "samples"], "02"),
        (TASK + "，参考附件 PDF 样文的行文风格", [], "02"),
        ("参考样文《城市交通网络建模方法综述》的行文风格，" + TASK, [], "02"),
        (TASK.replace("结构化叙述性", "系统性"), [], "03"),
    ]:
        result = cli("plan", "--task", task, "--read", *flag)
        assert result["review_guide"] == QUALITY
        assert result["topic_plan"]["writer"] == writer
        ids = [step["id"] for step in result["steps"]]
        assert ids[ids.index(writer) + 1] == "41" and "35" not in ids and "22" not in ids
        assert len(result["routing"]["owners"]) == 1
        assert result["reference_instructions"][EDITOR].startswith("---")
        assert EDITOR not in result["instructions"] and not result["skill_usage"]["used"]
        if writer == "02":
            assert result["topic_plan"] == base["topic_plan"]
            assert result["constraints"]["available"] == ["samples"]
            assert "style_reference" in result["steps"][0]
    en = cli("plan", "--task", "Write a narrative review on knowledge graphs in medical question answering, "
             "PubMed, 2020-2025, 6000 words in English. Use my writing sample.", "--read")
    assert en["topic_plan"]["writer"] == "22" and en["review_guide"] == QUALITY
    assert EDITOR in en["instructions"] and "reference_instructions" not in en
    for task in ["只写这篇综述的摘要，参考样文的风格", "只润色这篇综述的摘要", "Write only the abstract of my literature review"]:
        local = cli("plan", "--task", task, "--read")
        assert local["review_guide"] == QUALITY and "topic_plan" not in local
        assert local["constraints"]["scope"] == ["abstract"] and local["constraints"]["protect_body"]
        assert not local["figure_policy"]["required"]
    assert "review_guide" not in cli("plan", "--task", "只润色摘要", "--read")
    assert cli("plan", "--task", TASK, "--have", "samples", "--offline")["topic_plan"]["source"] == "provided_only"


def handoffs(project):
    cmd = ["progress", "--project", project, "--read"]
    blocked = cli(*cmd, "--task", "写一篇知识图谱综述", "--have", "samples")
    assert blocked["status"] == "clarify" and blocked["clarification"]["blocking"] and not project.exists()
    start = cli(*cmd, "--task", TASK, "--have", "samples")
    assert start["next"]["id"] == "06" and start["review_guide"] == QUALITY
    assert "style_reference" in cli(*cmd)["next"] and "reference_instructions" not in start

    def submit(expected, **files):
        for name, data in files.items():
            text = data if isinstance(data, str) else json.dumps(data)
            (project / name).write_text(text, encoding="utf-8")
        out = cli(*cmd, "--submit", *files)
        assert out["next"]["id"] == expected
        if expected in ("12", "48", "08", "07", "21", "20", "02", "41", "26"):
            assert out["review_guide"] == QUALITY and "style_reference" in out["next"]
        else:
            assert "review_guide" not in out
        assert ("reference_instructions" in out) == (expected == "02")
        assert all(row["id"] != "22" for row in out["skill_usage"]["used"])
        return out

    submit("10", **{"question.json": dict(question="标签能否解释差异", unit="样本", comparison="不同标签",
                                         explanation="标签", rival="构成", falsifier="同标签", limit="示例")})
    submit("27", **{"refs.bib": "@article{test,title={Offline fixture},author={Test},year={2024}}"})
    submit("30", **{"library.json": {"records": [{"key": "test"}]}})
    submit("11", **{"identity.md": "示例"})
    submit("12", **{"reading.md": "示例"})
    stage = submit("48", **{"matrix.csv": "key,study,locator,finding\ntest,cohort,p1,原始标签"})
    assert "synthesis_guide" in stage and "survey-synthesis-builder" in stage["instructions"]
    assert not any(item["id"]=="48" for item in stage["skill_usage"]["used"])
    group = dict(concept="标签", subquestion="标签的来源是否一致", finding="缺少标签对照",
                 basis="同一资料", limit="仅一个样本", relation="single",
                 evidence=[dict(key="test", locator="p1", excerpt="原始标签")])
    record = dict(question="标签能否解释差异",definition="经核实的类别", groups=[group],
                  coverage=dict(status="unresolved", check="只见示例资料", implication="尚需核对标签"))
    next_step = submit("08", **{"synthesis.json":record})
    assert next_step["synthesis_context"]["coverage"]=="unresolved"
    assert any(item["id"]=="48" for item in next_step["skill_usage"]["used"])
    submit("07", **{"gap.json": dict(question="标签能否解释差异", gap="标签不详", test="替换标签",
                                      weakens_if="结果相同", closest=[dict(key="test", locator="p1",
                                                                       known="原始标签", missing="替换结果")])})
    submit("21", **{"contribution.json": dict(
        gap="标签不详", test="替换标签", baseline="原始", alternative="替代", impact="条件不同",
        contribution="比较", limit="仅为示例", verdict="narrowed", mode="counterexample",
        baseline_source=dict(path="comparison.md", excerpt="原始条件"),
        alternative_source=dict(path="comparison.md", excerpt="替代条件")), "comparison.md": "原始条件与替代条件"})
    submit("20", **{"figure.svg": "<svg/>"})
    writer = submit("02", **{"legend.md": "测试图注"})
    assert EDITOR in writer["reference_instructions"] and EDITOR not in writer["instructions"]
    assert "review prose" in writer["next"]["prose_focus"]
    opening = "本文采用叙述性综述方法，选取十二篇研究，从三个方面梳理有关方法。"
    body = "方法的适用边界取决于证据来源 [@test]。"
    quiz = "某位学生考试得了九十分，这个班的教学质量就提高了吗？"
    intro = "样本的选取方式会影响评价结果。"
    text = "# 示例\n\n摘要　" + opening + "\n\n关键词　示例\n\n## 引言\n\n" + quiz + "\n\n" + body
    review = submit("41", **{"paper.md": text})
    report = review["prose_review"]
    assert report["required_axes"] == ["abstract", "opening", "prose"]
    assert {i["excerpt"] for i in report["findings"]} == {quiz,opening}
    assert report["opening"]["excerpt"] == quiz
    assert cli("progress", "--project", project)["prose_review"] == report
    digest = dispatch.digest(project / "paper.md")
    findings = [dict(id=axis, axis=axis, excerpt=word, objection="示例异议", assessment="范围限定", action="limit")
                for axis, word in (("method", "方法"), ("evidence", "证据"), ("scope", "边界"))]
    assessment = dict(document_hash=digest, markdown_hash=digest, decision="pass", findings=findings)
    try:
        submit("26", **{"missing.json": assessment})
    except ValueError as exc:
        assert "abstract" in str(exc)
    else:
        raise AssertionError("An unreviewed abstract was accepted")
    findings.extend([
        dict(id="a", axis="abstract", excerpt=opening, objection="仅列选文和分类步骤",
             assessment="缺少方法间的关系", action="revise"),
        dict(id="b", axis="prose", excerpt=body, objection="方法边界是否清楚",
             assessment="已交代证据来源的制约", action="addressed")])
    assessment.update(decision="revise")
    try:
        submit("26", **{"no-intro.json": assessment})
    except ValueError as exc:
        assert "opening" in str(exc)
    else:
        raise AssertionError("Reading the second paragraph bypassed the lead")
    findings.append(dict(id="lead",axis="opening",excerpt=quiz,objection="无关情景",
                         assessment="先说明研究对象",action="revise"))
    back = submit("02", **{"review.json": assessment})
    assert back["revision"]["pending"] == ["a","lead"]
    corrected = "样本的覆盖范围影响估计结果的适用性。"
    fresh = submit("41", **{"new.md": text.replace(opening, corrected).replace(quiz,intro)})
    assert not fresh["prose_review"]["findings"]
    assert fresh["prose_review"]["required_axes"] == ["abstract", "opening", "prose"]
    findings[-1].update(excerpt=intro, action="addressed", assessment="先陈述抽样问题")
    findings[-3].update(excerpt=corrected, action="addressed", assessment="已明确样本覆盖的作用")
    new = dispatch.digest(project / "new.md")
    structure = submit("26", **{"review2.json": dict(document_hash=new, markdown_hash=new, decision="pass", findings=findings,
                                         responses=[dict(id="a", excerpt=corrected, change="删去流程并明确条件"),
                                                    dict(id="lead", excerpt=intro, change="直接交代样本选取问题")])})

    assert structure["synthesis_context"]["concepts"]==["标签"]
    report = dict(document_hash=new,findings=[dict(detail="结构示例")],status="pass",
                  synthesis_check=dict(concept="标签",excerpt=corrected,assessment="不能只定位摘要"))
    try:
        submit("31", **{"summary-only.json":report})
    except ValueError as exc:
        assert "当前正文" in str(exc)
    else:
        raise AssertionError("Abstract-only synthesis passed as a body claim")
    report["synthesis_check"].update(excerpt=body,assessment="明确资料来源限制了方法的适用范围")
    submit("31", **{"structure.json":report})


if __name__ == "__main__":
    with patch.dict(os.environ, {"RESEARCH_WRITING_AUTO_UPDATE": "0"}), tempfile.TemporaryDirectory() as tmp:
        plans()
        handoffs(Path(tmp) / "review")
    print("passed review routing and handoffs through structural review")
