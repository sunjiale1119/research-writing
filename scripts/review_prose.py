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
# Preserve paragraph offsets for the reviewer. A bare question is not a
# problem: distinguish an academic question from an invented reader exercise.
INTRO = re.compile(r'^(?:(?:第?[0-9一二三四五六七八九十零〇]+(?:[.．][0-9]+)*[章节.、．)）]?|[（(][一二三四五六七八九十0-9]+[）)]))?'
                   r'(?:引言|绪论|前言|引论|研究背景|问题的提出|研究缘起|背景与意义)'
                   r'(?:$|[：:（(]|与|及|和|[Ii]ntroduction)')
SCENARIO = re.compile(r'^(?:[“「"『]*)(?:假设(?!检验)|假如|设想|想象|试想|不妨|试问|给定一|'
                      r'若有一|如果一|如果你|当你|某(?:个|家|位|名|地|市|所|企业|公司|学校|医院|研究者|患者|用户|学生|城市|年)|'
                      r'一(?:家|名|位|所|座|家公司|个用户|个学生|个病人|个读者|份年报)|你会|你能|你有)')
QUERY = re.compile(r'[?？]|你(?:认为|能否|觉得)|请(?:你|判断|回答)|试问')
CITED = re.compile(r'\[(?:@[^]\n]+|\d+(?:[-~–—、,，\s]+\d+)*)\]|[（(][^（）()\n]{0,45}(?:19|20)\d\d[a-z]?[)）]')
MEASURE = re.compile(r'\d+(?:\.\d+)?\s*(?:[%％]|个百分点|个基点)')
CONTEXT = re.compile(r'实验|任务|基准|场景|研究中|数据集|测试集|问答|样本中|调查中|试验|队列|评测')
# Scan adjacent statements in the abstract only. Retain legitimate numerical
# summaries, including single studies and multiple results from the same line.
ROADMAP = re.compile(r'(?:本文|本综述|本研究)(?:以|沿|按|从|围绕|依据|根据)[^。！？\n]{0,80}、[^。！？\n]{1,55}[、和及与]'
                     r'[^。！？\n]{1,55}(?:方面|阶段|环节|维度|层次|部分|角度|层面|方向|类别)[，,]?'
                     r'(?:考察|讨论|探讨|综述|比较|梳理|分析|归纳|总结|介绍|阐述)')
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
    "opening_quiz": "首句要求读者先解一个情景题。中文期刊综述应先写研究对象与困难，删去或后移自拟例子。保留有出处的研究实例须给首段 case_source。",
    "abstract_outline": "分类名和写作动作能否改为方法间的实质联系？保留时用 synthesis_excerpt 引用另一句综合判断。",
    "abstract_results": "多项任务的局部实验读数连续进入摘要。把次要比较及条件移入正文，保留时用 synthesis_excerpt 引用另一句综合判断。",
    "catalogue": "连续按作者报告单篇结果。复核这些研究共同改变了什么判断，能否按概念、条件或争议组织。确需沿用研究史顺序时说明理由。",
    "workflow": "复核稿型、选文数量、分组或写作动作是否堆叠。说明这些研究之间的关系，保留有解释作用或必须报告的方法信息。",
    "checklist": "复读连续的检验或操作指令。区分观察结果、机制解释和待验证建议，补明对象和条件。",
    "reader_aside": "判断对读者的提示是否有必要。优先直接陈述研究对象与具体发现。",
}
REVIEW = {
    "abstract": "单独阅读摘要，能否解释领域问题、方法之间的关系与综合认识？恢复理解关键结论所需的条件。",
    "opening": "只读引言首段。逐字引用 opening.excerpt，在 assessment 中说明研究对象、核心困难和首句的作用。需要读者猜测例子与主题关系时退修。",
    "prose": "通读正文，重点复核代表性方法段和结论。叙述研究关系，避免把选文和排查步骤写成论文。",
}


def _introduction(label):
    return bool(INTRO.match(re.sub(r'[\s*_#]', '', label)))


def _opening(text, blocks):
    """Prefer an explicit introduction. For unlabelled papers use the first
    substantive body paragraph after the abstract/keywords, not author lines."""
    lines = text.splitlines()
    heading, front, fence = None, None, None
    for n, raw in enumerate(lines, 1):
        s = raw.strip()
        if re.match(r'^(?:```|~~~)',s):
            fence = None if fence == s[:3] else (fence or s[:3])
            continue
        if fence or s.startswith(('>','|','<!--')):
            continue
        label = s.lstrip('#').replace('**','').replace('__','').strip()
        if _introduction(label) and len(label) < 75 and not re.search('[。！？]',label):
            heading = n
            break
        if END.match(label) or ABSTRACT.match(label):
            front = n
        if REFERENCES.fullmatch(label):
            break
    # A user may paste just the questionable opening, without its heading.
    if not (heading or front):
        if not blocks or blocks[0][0]!='prose':
            return
        line,raw = blocks[0][1:]
        before = [s for s in lines[:line-1] if s.strip()]
        if before and not (len(before)==1 and before[0].startswith('# ')):
            return
        if not (SCENARIO.search(raw) and QUERY.search(raw)):
            return
        front = 0
    for part, line, raw in blocks:
        if part != 'prose' or line <= (heading or front):
            continue
        if not re.search('[一-鿿]',raw) or re.match(r'^(?:图|表)\s*[0-9一二三四五六七八九十]',raw):
            continue
        if not heading and not re.search('[。！？?]',raw):
            continue
        sentence = re.split(r'(?<=[。！？?])',raw,1)[0].strip()
        return dict(line=line, excerpt=sentence, basis='heading' if heading else ('front_matter' if front else 'excerpt'))


def _add(counts, examples, axis, code, line, excerpt):
    counts[code] += 1
    examples.setdefault((axis,code),dict(axis=axis, code=code, line=line,
                                        excerpt=excerpt[:160], check=TIPS[code]))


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
        body = heading or bool(SECTION.match(label)) or (
            len(label) < 75 and _introduction(label) and not re.search('[。！？]',label))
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
    blocks = list(passages(text))
    opening = _opening(text, blocks)
    if opening:
        sections.add('opening')
        lead = re.sub(r'\s+|[*_]', '', opening['excerpt'])
        if SCENARIO.search(lead) and QUERY.search(lead):
            _add(counts,examples,'opening','opening_quiz',opening['line'],opening['excerpt'])
    result_sentences = 0
    for part, line, raw in blocks:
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
            if part == 'abstract':
                number = line + raw.count('\n',0,match.start())
                if ROADMAP.search(re.sub(r'\s+', '', excerpt)):
                    _add(counts,examples,part,'abstract_outline',number,excerpt)
                if MEASURE.search(excerpt) and CONTEXT.search(excerpt):
                    result_sentences += 1
                    if result_sentences == 2:
                        _add(counts,examples,part,'abstract_results',number,excerpt)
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
                counts=dict(counts), findings=list(examples.values()), opening=opening,
                note="只定位中文摘要与正文中的部分句式。未命中也要复读。未识别的章节请人工核对。")


def _keep_evidence(row, code, paragraphs):
    """An 'addressed' decision must point back to evidence in this draft."""
    if row['action'] == 'revise':
        return
    if code not in ('opening_quiz','abstract_results','abstract_outline'):
        return
    sentences = {s.strip() for para in paragraphs for s in re.split(r'(?<=[。！？?])',para) if s.strip()}
    if code == 'opening_quiz':
        quote = str(row.get('case_source') or '').strip()
        if not (quote in sentences and CITED.search(quote) and re.search('[一-鿿]',quote)):
            raise ValueError('无出处的情景设问须退修。保留研究实例时以 case_source 引用首段含出处的原句')
    if code in ('abstract_results','abstract_outline'):
        quote = str(row.get('synthesis_excerpt') or '').strip()
        if not (quote in sentences and re.search('[一-鿿]',quote) and quote not in row['excerpt']
                and not ROADMAP.search(re.sub(r'\s+', '',quote))):
            raise ValueError('保留摘要中的分组或多项实验读数须用 synthesis_excerpt 指向另一句综合判断，否则退修')


def validate(text, issues, report):
    """Check the location of host judgments, never infer that prose is good."""
    sections = {key: [] for key in report["required_axes"]}
    opening = report.get('opening')
    for key, line, para in passages(text):
        if key in sections:
            sections[key].append(para)
        if opening and key == 'prose' and line == opening['line']:
            sections['opening'].append(para)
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
        if key == 'opening' and not any(opening['excerpt'] in row['excerpt'] for row in rows):
            raise ValueError('opening 需引用引言首句，不能用后文代替')
        for item in report["findings"]:
            if item["axis"] != key:
                continue
            matches = [row for row in rows if item['excerpt'] in row['excerpt']]
            if not matches:
                raise ValueError(f'请在 {key} 中复核第 {item["line"]} 行提示的原句，说明改写或保留依据')
            for row in matches:
                _keep_evidence(row,item['code'],paragraphs)
