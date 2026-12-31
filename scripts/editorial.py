"""Identify local writing jobs and give their existing owners a bounded editorial brief."""
from __future__ import annotations

import re

# Canonicalize the object before field extraction. A caption must never grant
# permission to edit the article title. Preserve verbs, language and negation.
_CAPTION_TITLE = re.compile(
    r'(?P<object>(?<![发代])[图表])(?P<between>(?:片|格)?(?:\s*[\d一二三四五六七八九十]+(?:[.-]\d+)*)?'
    r'(?:的|拟|写|起|取|改|加|补|制作|生成|配上|配|一|个|句|条|中文|英文|\s){0,10})(?:标题|题名|题目)')
CAPTION = r'图注|图题|表注|表题|图例|图表说明|\b(?:figure|table)\s+(?:captions?|legends?)\b'
STYLE = r'翻译腔|欧化长句|机器味|翻译味|(?:ai|机器)\s*(?:感|味|腔)|像(?:在写)?(?:工作汇报|流水账)|逐篇罗列|文献堆砌|堆砌(?:了)?(?:太多)?文献|逐篇堆砌'
READER_QUESTION = (r'(?:看不懂|读不懂|解释(?:一下)?).{0,10}(?:这句|这段|原句|首句|首段|开头|引言|这个例子)'
                   r'|(?:这句|这段|原句|首句|首段|开头|引言|举例|例子).{0,16}(?:看不懂|读不懂|什么意思|像科普|有什么关系|有什么用|有何必要|为什么要)'
                   r'|为什么.{0,16}(?:要加|要讲|要写|要用|要举|举了|放入|放在|加入|插入).{0,8}(?:这句|这段|例子|案例|设问|故事)'
                   r'|(?:看看|检查|分析|评价).{0,12}(?:综述|论文)(?:的)?(?:开头|首段|首句)'
                   r'|(?:为什么|为何).{0,12}摘要.{0,12}(?:这么多|堆砌|罗列).{0,10}(?:数据|数字|实验|读数)')
STYLE_EDIT = (r'(?:去掉|去除|消除|减少|改掉|淡化|去)(?:这段(?:话)?的?|文中(?:的)?|摘要(?:中|里)?的?|明显的?|一下|点|\s){0,4}(?:' + STYLE + ')'
              r'|(?:' + STYLE + r')(?:去掉|去除|消除|改掉)|改得(?:更)?(?:学术|自然|书面|流畅)|改成(?:自然|学术|书面)')
_NOTES = re.compile(r'笔记|要点|提纲|(?:零散|这些|下面的?|以下的?|现有)(?:材料|记录|想法)|口语(?:化)?草稿|草稿片段|bullet points?|notes\b', re.I)
_PARAGRAPH = re.compile(r'(?:[这那该一两几数多\d]|下面的?|以下的?)段(?:落)?|段落|成段|段话|(?:this|a|one|these)\s+paragraphs?\b',re.I)
_FULL = re.compile(r'(?:写|完成|生成|扩|整理|改|做|交付|输出)(?:成|出|为)?(?:一篇|一份|整篇|完整|全篇|全文)|(?:润色|修改|改写|编辑|校对)(?:一下)?(?:全文|全稿|整篇)|'
                   r'(?:完整|整篇|全篇)(?:的|中文|英文|研究|学术|叙述性|文献)*(?:论文|综述|报告|文章|稿件)|'
                   r'\b(?:write|draft)\s+(?:a\s+)?(?:full|complete|entire)\b',re.I)
_RESULTS = re.compile(r'消融实验|实验(?:分析|结果|数据)|对照组|结果(?:描述|分析|段|小节)|ablation|experimental results',re.I)


def caption_targets(text):
    text = _CAPTION_TITLE.sub(lambda m: (m[0][:-2] if m['between'] else '') + m['object'] + '题', text)
    text = re.sub(r'\b(figure|table)\s+titles?\b', r'\1 caption', text, flags=re.I)
    return re.sub(r'\btitle (?:for|of) (?:the )?(table|figure)\b', r'\1 caption', text, flags=re.I)


def paragraph_only(text):
    return bool(_PARAGRAPH.search(text) and not _FULL.search(text))


def notes_to_prose(text):
    return bool(_NOTES.search(text) and paragraph_only(text)
                and re.search(r'写成|整理成|组织成|扩写|撰写|改写|串成|连成|写一段|写段|变成|融入|转成|turn .+ into', text, re.I))


# Guidance lives in the handoff itself, so a host can use it with plan or
# progress. These modes never add a skill, authorize editing or claim execution.
_FOCUS = {
    'diagnose': '引用所查原句，用平实的话解释含义及其在段落中的作用。指出哪里需要读者自行补足推理，例子删去后有何影响。原句准确时说明保留理由，勿交改写稿。',
    'paragraph': '从笔记辨认研究对象和可支持的判断，按证据、差异或条件组织成段。把引文留在对应事实旁，不补造因果或转折。只交指定段落。',
    'polish': '先判明具体问题。准确顺畅的句子保留原样。修复长定语或指代时核对主语、否定、比较对象、数字与限定，保留公式和引文。不为显得正式而强化结论。',
    'synthesis': '以研究对象和已有工作直接引入问题。段落独立阅读时应能说清例子怎样支持判断，删去无助于理解的设问。把笔记还原为文献间可解释的关系。用差异出现的条件连接段落。复读时保留已准确的句子，检查改写是否改变比较口径、结论强度或引文归属。',
    'results': '只在数据可比时概括趋势和代价。用同一基线说明变化方向及幅度，保留无改善和反向结果。未报告检验时不称统计显著，缺少对照时不归因。',
    'caption': '图题或表题点明对象和比较维度。若还要图注或表注，按材料解释单位、组别和符号。只要标题时只给题文，不改论文标题。期刊体例优先。',
    'translate': '用目标语言表达原论断，反向核对主客体、比较方向、数字、否定与限定。保留 LaTeX 公式、标签与引文键。图表标题遵循目标期刊格式。',
}


def attach(plan, request):
    """Apply after scope resolution, including read-only and deferred requests."""
    c = plan['constraints']
    for step in plan['steps']:
        sid = step['id']
        if (sid == '26' and not plan.get('workflow')) or (c['read_only'] and sid in {'14','20','22','23','24','25'}):
            mode = 'diagnose'
        elif c['read_only']:
            continue
        elif sid == '20':
            mode = 'caption'
        elif sid == '25':
            mode = 'translate'
        elif sid == '02' or (sid in {'22','24'} and '综述' in request and c['scope'] == ['body']
                             and re.search('重组|重新组织|重构|按概念',request)):
            mode = 'synthesis'
        elif sid in {'01','05','18'} and (_RESULTS.search(request) or plan.get('workflow') == 'data-paper'):
            mode = 'results'
        elif sid in {'01','04','05','15','16','22','23','24'} and notes_to_prose(request):
            mode = 'paragraph'
        elif sid in {'22','23','24'} and not (sid == '22' and plan.get('workflow') == 'review-paper'):
            mode = 'polish'
        else:
            continue
        step['editorial_mode'] = mode
        step['editorial_focus'] = _FOCUS[mode]
