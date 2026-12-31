"""Detect missing scope decisions before broad review and research-report work."""
from __future__ import annotations

import re


def _has(text, pattern):
    return bool(re.search(pattern, text, re.I))


def is_report_request(text):
    return _has(text, r"调研报告|研究报告|技术报告|行业报告|专题报告|深度研究|deep research|research report|survey report")


def is_review_request(text):
    return _has(text, r"文献综述|叙述性综述|范围综述|系统(?:性)?综述|综述|系统评价|meta[ -]?分析|literature review|scoping review|systematic review|review")


def is_systematic_request(text):
    return _has(text, r"系统(?:性)?(?:文献)?综述|系统评价|meta[ -]?分析|prisma|systematic review")


def _broad_topic(topic, text):
    """Return true when the subject lacks a usable object or application context."""
    subject = (topic or "").strip()
    if len(subject) <= 12:
        return True
    if _has(subject, r"(?:在|用于|面向|针对|应用于|服务于|基于).{2,}|(?:应用|任务|场景|领域|机制|影响|比较|评价|方法|模型|算法|构建|推理|问答|推荐|治理|政策)|中.{2,18}的(?:演进|演变|适用条件|局限|变化)|\b(?:in|for|among|versus|using)\s+\w+"):
        return False
    context = text.lower()
    return not _has(context, r"(?:聚焦|侧重|重点研究|研究其|面向|针对).{2,}(?:方向|领域|场景|任务|问题)|在.{2,}(?:场景|领域|任务)中|应用于|用于.{2,}(?:任务|场景|领域)")


def questions(text, topic, *, review=False, report=False, systematic=False):
    """Return blocking questions for an under-specified review/report request."""
    text = text or ""
    result = []
    if _broad_topic(topic, text):
        result.append({
            "id": "focus",
            "question": "这项工作要聚焦哪个研究方向、应用场景或核心问题？例如知识图谱可以聚焦构建、推理、问答、推荐、医疗应用或其他方向。",
            "why": "当前主题过宽，研究对象和比较维度尚未确定。",
        })
    if report and review:
        result.append({
            "id": "deliverable",
            "question": "这次以文献综述为主，还是以调研报告为主？是否需要给出面向实践或决策的建议？",
            "why": "两种交付物的综合重点和建议部分不同。",
        })
    elif report and not review and _has(text, r"深度研究|deep research") and not _has(text, r"调研报告|研究报告|技术报告|行业报告|专题报告|research report|survey report"):
        result.append({
            "id": "deliverable",
            "question": "你说的“深度研究”希望最终形成文献综述、专题调研报告，还是技术路线评估报告？",
            "why": "深度研究是工作范围，最终稿型仍需要明确。",
        })
    elif review and not systematic and not _has(text, r"叙述性|范围|scoping|narrative"):
        result.append({
            "id": "deliverable",
            "question": "你希望产出叙述性综述、范围综述、系统综述，还是面向决策的调研报告？",
            "why": "不同稿型的检索记录、筛选要求和正文结构不同。",
        })
    if not _has(text, r"\d{4}\s*(?:年|(?:[-–—]|to)\s*\d{4})|近[一两三四五六七八九十百\d]+年|最近(?:几年|三年|五年)|不限(?:年份|时间)|截至|\b(?:last|past) (?:\d+|three|five|ten) years\b"):
        result.append({
            "id": "time_range",
            "question": "文献时间范围如何设定？可以指定起止年份、近三到五年、截至某个日期，或纳入经典文献且更新到最新日期。",
            "why": "时间窗口会影响检索结果、趋势判断和结论范围。",
        })
    if not _has(text, r"\d+\s*(?:字|词|页|[- ]?(?:words?|pages?)\b)|字数|页数|篇幅|概览|简要|简短|短报告|一般综述|一般深度|系统性证据综合|长篇|extended|brief|concise"):
        result.append({
            "id": "depth_length",
            "question": "希望达到什么深度和篇幅？请说明概览、一般综述、深度综合或系统性证据综合，以及字数或页数要求。",
            "why": "“深度研究”仍可能对应不同的证据覆盖量和成稿长度。",
        })
    if not _has(text, r"知网|cnki|web of science|wos|scopus|pubmed|openalex|crossref|arxiv|google scholar|数据库|公开网络|公开检索|外部检索|仅用(?:我|用户|附件|已有)|只用(?:我|用户|附件|已有)|不(?:要|允许|能|可)?联网|离线"):
        result.append({
            "id": "sources",
            "question": "允许使用哪些文献来源和数据库？是否允许公开网络检索，是否有必须纳入或排除的数据库、语言、预印本或开放获取限制？",
            "why": "来源范围决定结果的可复查性和代表性。",
        })
    if not _has(text, r"中文|英文|中英文|面向|读者|课程|开题|立项|决策|咨询|汇报|english|chinese|word(?![a-z])|markdown|latex|docx|pdf"):
        result.append({
            "id": "audience_format",
            "question": "报告面向谁使用，输出语言和格式是什么？是否需要比较表、时间线、研究地图或建议清单？",
            "why": "目标读者会影响术语、解释层次和交付结构。",
        })
    return result


def build(topic, text, *, review=False, report=False, systematic=False):
    items = questions(text, topic, review=review, report=report, systematic=systematic)
    if not items:
        return None
    return {
        "status": "awaiting_user_clarification",
        "blocking": True,
        "topic": topic,
        "questions": items,
        "guide": "references/research-brief.md",
        "instruction": "回答这些问题后，再建立 research-brief.json 并开始检索、证据整理和写作。",
    }
