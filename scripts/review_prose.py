"""Locate Chinese review prose for a host's editorial reading. Never rewrite or score it."""
from __future__ import annotations

import re
from collections import Counter

# Work on the Markdown source. Keep original offsets for the reviewer and ignore
# non-prose fields, including English front matter and the bibliography.
ABSTRACT = re.compile(r"^(?:【|\[)?(?:中文|内容)?摘\s*要(?:】|\]|[：:\s]|$)")
END = re.compile(r"^(?:【|\[)?(?:关\s*键\s*[词字]|关键词|中图分类号|English title|Abstract\b|Key\s*words\b)", re.I)
REFERENCES = re.compile(r"^(?:\d+[.、]?\s*)?(?:参考文献|主要参考文献|引用文献|References|Bibliography)[：:]?$", re.I)
SECTION = re.compile(r"^(?:(?:\d+(?:\.\d+)*[.、]?|[一二三四五六七八九十]+[、.])\s+|(?:引言|前言|绪论|背景|正文)$)")
COUNT = r"[0-9零〇一二三四五六七八九十百千万两余多]{1,12}"
PROCESS = (
    re.compile(r"(?:采用|运用|使用|开展|进行|基于|通过|属于|为|以).{0,12}(?:叙述|叙事|描述|整合|传统|系统|范围|结构)性?(?:文献)?综述"),
    re.compile(COUNT + r"(?:篇|项|份)(?:相关|中英[文语]|中文|英文|学术|代表性|国内外|核心|原始|同行评议的|的){0,4}(?:文献|研究|论文|文章|报告)"),
    re.compile(COUNT + r"个?(?:方面|类别|环节|层面|方向|维度|阶段|部分|模块|领域|视角|主题|层次|大?类)"),
    re.compile(r"(?:本文|本研究|本综述|该文|重点|着重|分别|依次|主要|系统|进而|进一步|并|综述|环节|方面|维度|阶段).{0,6}(?:梳理|探讨|归纳|比较|分析|总结|考察|对比|评述)"),
)
# Triage only. A historical review may legitimately follow several authors.
AUTHOR_RESULT = re.compile(
    r'^(?:[\u3400-\u9fff]{2,4}|[A-Z][A-Za-zÀ-ÿ\-]{1,28})'
    r'(?:等(?:人)?|\s+et\s+al\.?)?\s*'
    r'(?:\[(?:@\S+?|\d+)(?:[,，;、\-–\s]+\d+)*\]|[（(](?:19|20)\d{2}[a-z]?[）)])'
    r'[^。！？]{0,22}?(?:提出|发现|表明|认为|指出|构建|报道|分析|探讨|设计|开发|采用|研究|验证|利用|使用|观察)')
TIPS = {
    "catalogue": "连续按作者报告单篇结果。复核这些研究共同改变了什么判断，能否按概念、条件或争议组织。确需沿用研究史顺序时说明理由。",
    "workflow": "复核稿型、选文数量、分组或写作动作是否堆叠。说明这些研究之间的关系，保留有解释作用或必须报告的方法信息。",
    "checklist": "复读连续的检验或操作指令。区分观察结果、机制解释和待验证建议，补明对象和条件。",
    "reader_aside": "判断对读者的提示是否有必要。优先直接陈述研究对象与具体发现。",
}
REVIEW = {
    "abstract": "单独阅读摘要，能否解释领域问题、方法之间的关系与综合认识？恢复理解关键结论所需的条件。",
    "prose": "通读正文，重点复核引言、代表性方法段和结论。叙述研究关系，避免把选文和排查步骤写成论文。",
}


def passages(text):
    """Return (section, line, raw paragraph) tuples with exact, usable evidence spans."""
    part, fence = "prose", None
    buf = []
    for number, line in enumerate(text.splitlines(keepends=True) + [""], 1):
        raw = line.strip()
        if re.match(r"^(```|~~~)", raw):
            if not fence or raw.startswith(fence):
                fence = None if fence else raw[:3]
            raw = ""
        elif fence:
            continue
        label = re.sub(r"^#{1,6}\s*", "", raw).replace("**", "").replace("__", "").strip()
        heading = raw.startswith("#")
        refs = bool(REFERENCES.fullmatch(re.sub(r"\s+", "", label)))
        abstract = bool(ABSTRACT.match(label))
        other = bool(END.match(label))
        body = heading or bool(SECTION.match(label))
        skip = not raw or raw.startswith(("|", ">", "![", "<!--", "$$"))
        if skip or refs or abstract or other or body:
            if buf:
                yield part, start, "".join(buf).strip()
                buf.clear()
            if refs:
                return
            if abstract:
                part = "abstract"
                if not ABSTRACT.sub("", label, count=1).strip(" ：:"):
                    continue
                line = line[line.index("摘"):]
                line = re.sub(r"^摘\s*要[＊*_\s：:】\]]*", "", line)
            elif other:
                part = "prose"
                continue
            elif body:
                part = "prose"
                continue
            elif skip:
                continue
        if not buf:
            start = number
        buf.append(line)


def signal(raw):
    s = re.sub(r"\s+|[*_]", "", raw)
    features = [bool(rx.search(s)) for rx in PROCESS]
    recipe = features[0] and features[1] and re.search(r"(?:叙述|叙事|描述)性(?:文献)?综述", s)
    if recipe or (sum(features) >= 3 and (features[0] or features[1])):
        return "workflow"
    if (len(re.findall(r"按[^，。；、]{1,18}(?:检验|检查|核查|核对|验证)", s)) >= 3
            or (len(re.findall(r"(?:若(?!干)|如果)", s)) >= 2
                and len(re.findall(r"检查|核对|核实|应当|应先|需要|应补|应改|应回", s)) >= 2)):
        return "checklist"
    if re.search(r"设想读者|请读者|读者不妨|这个结果提醒人们|这里还有一个容易忽略", s):
        return "reader_aside"
    return None


def inspect(text):
    """Offer at most one example per signal and section. Counts describe the text, not quality."""
    counts, examples, sections = Counter(), {}, set()
    streak, last_end = 0, 0
    for part, line, raw in passages(text):
        if part != 'prose' or line > last_end + 2:
            streak = 0
        last_end = line + raw.count('\n')
        if not re.search(r"[\u3400-\u9fff]", raw):
            continue
        sections.add(part)
        # Keep flags local. A method in one sentence and an unrelated finding
        # later in the paragraph do not imply that the author listed tasks.
        units = list(re.finditer(r"[^。！？]+[。！？]?", raw))
        for i, match in enumerate(units):
            excerpt = match.group().strip()
            # Anchor a single sentence, even when the run spans paragraphs.
            if part == 'prose' and AUTHOR_RESULT.search(excerpt):
                streak += 1
            else:
                streak = 0
            if streak == 3:
                counts["catalogue"] += 1
                examples.setdefault((part, "catalogue"), dict(
                    axis=part, code="catalogue", line=line + raw.count("\n",0,match.start()),
                    excerpt=excerpt[:160], check=TIPS["catalogue"]))
            code = signal(excerpt)
            if not code and i and len(excerpt) < 110:
                pair = raw[units[i-1].start():match.end()].strip()
                if len(pair) < 170 and not signal(units[i-1].group()):
                    code = signal(pair)
                    if code == "reader_aside":
                        code = None
                    if code:
                        excerpt = pair
            if code:
                counts[code] += 1
                examples.setdefault((part, code), dict(
                    axis=part, code=code, line=line + raw.count("\n", 0, raw.index(excerpt)),
                    excerpt=excerpt[:160], check=TIPS[code]))
    return dict(status="needs-inspection" if counts else "no-patterns",
                required_axes=[k for k in REVIEW if k in sections],
                counts=dict(counts), findings=list(examples.values()),
                note="只定位中文摘要与正文中的部分句式。未命中也要复读。未识别的章节请人工核对。")


def validate(text, issues, report):
    """Check the location of host judgments, never infer that prose is good."""
    sections = {key: [] for key in report["required_axes"]}
    for key, _, para in passages(text):
        if key in sections:
            sections[key].append(para)
    for key, paragraphs in sections.items():
        rows = [row for row in issues if row["axis"] == key]
        if not rows:
            raise ValueError(f"中文叙述性综述缺少 {key} 复核。{REVIEW[key]}")
        for row in rows:
            if not re.search(r"[一-鿿]", row["excerpt"]) or not any(
                    row["excerpt"] in para for para in paragraphs):
                raise ValueError(f"{key} 原句须定位到当前稿件的对应段落")
            if row["action"] == "limit":
                raise ValueError("文体问题应退修或说明保留依据，不能作为研究局限放行")
        for item in report["findings"]:
            if item["axis"] != key:
                continue
            if not any(item["excerpt"] in row["excerpt"] for row in rows):
                raise ValueError(f'请在 {key} 中复核第 {item["line"]} 行提示的原句，说明改写或保留依据')
