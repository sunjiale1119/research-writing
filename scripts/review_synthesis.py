"""Question-led review synthesis. Validate links, not the author's scholarly judgment."""
from __future__ import annotations

import csv
import re
import library as db
from depth import many, require

GUIDE = 'references/critical-review.md'
IDS = ('46', '47', '48')
_METHODS = (r'研究方法比较|方法论比较|(?:比较|对比).{0,12}(?:研究方法|研究设计|方法与结论边界)|研究方法对照|方法(?:选择|适用边界|能回答|各自能)|'
            r'不同研究设计|(?:定量|定性|访谈|问卷|实验研究).{0,15}(?:定量|定性|访谈|问卷|实验研究)|'
            r'compare (?:the )?(?:study designs|research methods)|methodological (?:review|comparison)')
_TECH = (r'机器人|机器学习|深度学习|人工智能|神经网络|大(?:语言|视觉|多模态)?模型|检索增强生成|'
         r'知识图谱|计算机视觉|自然语言处理|强化学习|语言模型|'
         r'\b(?:rag|ai|llms?|robotics?|machine learning|language models?|deep learning|retrieval.augmented generation)\b')
_OUTLINE = (r'(?:综述|述评)(?:的|章节|论文|写作|部分|列|写|做|拟|设计|规划|列出|一个|一份){0,3}(?:提纲|大纲|分组|章节划分|章节安排|结构设计|子问题|模块)|'
            r'(?:设计|组织|规划|梳理|整理).{0,6}综述(?:的)?(?:结构|框架)|'
            r'(?:拆分|分解|拆解).{0,9}综述(?:问题|主题|结构)|综述.{0,9}(?:拆成|拆分为|划分为).{0,10}(?:子问题|模块)|'
            r'(?:outline|plan) (?:a |the )?(?:literature |narrative )?review|review outline')
_TAXONOMY = r'技术综述(?:的)?框架|技术路线(?:的)?(?:分类|演进|演化|综合|比较)|方法谱系|分类(?:体系|框架|方案)|taxonomy|method families'


def specialist(text):
    """One analytical task between the matrix and gap assessment."""
    if re.search(_METHODS, text, re.I):
        return 47
    return 48 if re.search(_TECH, text, re.I) else 46


def local_request(text):
    """A plan or appraisal alone must not launch a full survey."""
    if re.search(r'(?:写|完成|起草|撰写|生成|做)(?:一篇|一份|整篇|完整)|(?:撰写|生成|写出)全文', text) and not re.search(
            r'(?:只|仅)(?:要|写|做|给|列)|(?:综述|述评)(?:的)?(?:提纲|大纲)$', text):
        return None
    if re.search(r'结构诊断|结构检查|评审|核查|只润色|仅润色|润色|翻译|改写摘要|检查.{0,12}(?:逻辑|提纲|结构)', text):
        return None
    if re.search(_OUTLINE, text, re.I):
        return 46
    if re.search(_METHODS, text, re.I) and re.search(r'比较|能回答|能解释|对照|对比|评估|选择理由|适用边界|compare', text, re.I):
        return 47
    if re.search(_TECH, text, re.I) and re.search(_TAXONOMY, text, re.I):
        return 48
    return None


FOCUS = {
    '13': '围绕同一问题核对概念、测量、对象和设计。标明真正冲突、条件差异、互补结果和无法判定之处，保留所有来源。',
    '46': '围绕总问题划分概念和子问题。交代分类边界、跨组文献的不同作用以及各节之间的逻辑。无材料时只做提纲。',
    '47': '核对定义、测量与推论单位，分别评价不同设计能回答什么及其限制。不要以同一套样本量标准评价访谈与调查。',
    '48': '以快速模式完成技术分类和综合。分类未定时比较可行方案，解释边界案例和性能取舍。留给原主笔写全文。',
}
PHASE = {
    '06': '说明要参与的学术讨论、关键概念的暂定含义，以及哪种证据会改变回答。',
    '09': '在允许的范围内追踪奠基工作、后续引用与相邻术语。检索到题录与取得全文分别记录。',
    '10': '在指定库和时间范围内复查近义词、相关概念及后续研究。未覆盖的来源如实记录。',
    '11': '区分原文、转引、摘要和自己的推断。保留原文位置、版本与研究单位。',
    '12': '同一研究可给多个主题提供不同证据。先交能逐行定位 key、原文位置与发现的文本矩阵，保留版本和研究群组。',
    '08': '先读综合记录的 coverage。空格或未获全文不证明领域空白。问题已有答案时更新定位，结论不明时只写边界。',
    '07': '以文献中的实质分歧或技术难点建立主线。避免把论证设计改写成读者问答或虚构故事。用最有力的反例复核综合判断。说明和最接近的既有解释相比，需要保留、收窄或修正什么。',
    '02': '首段直接说明研究对象和已有工作的不足。按问题写出跨研究的判断，让不同研究支撑、限制或修正该判断。在引言给出工作定义和范围，用实质性分歧承接下一节。',
    '26': '在现稿正文定位一个核心综合判断，核对来源、比较条件和限制。把 synthesis_check 写入同一结构复核报告。',
    '41': '检查同名指标是否同义、证据贡献是否公平、单篇是否被写成共识、研究议程能否由证据推出。',
}


def guide(plan):
    """Also used by a local, no-network request for an outline or comparison."""
    full = plan.get('workflow') == 'review-paper'
    if not any(s['id'] in IDS or s['id'] == '13' for s in plan['steps']):
        return
    if GUIDE not in plan['guides']:
        plan['guides'].append(GUIDE)
    for step in plan['steps']:
        sid = step['id']
        focus = FOCUS.get(sid) or (PHASE.get('02' if sid == '22' else sid) if full else None)
        if focus:
            step['synthesis_guide'] = GUIDE
            step['synthesis_focus'] = focus
        if full and sid in IDS:
            step['mode'] = '在原有矩阵上形成概念分组与综合判断，交给主笔，不另写一篇稿件'
            if plan.get('topic_plan'):
                step['output'] = 'synthesis.json，问题、定义、主题判断、原文依据和覆盖边界。附加材料另列。'


def _structured_row(row):
    """Keep identity and location fields out of the evidence text."""
    text = ' '.join(str(value) for field, value in row.items()
                    if field and field not in ('key','study','locator') and value is not None)
    return row['key'].strip(), row.get('study'), row.get('locator'), text


def _rows(path):
    """Compare anchors within the same evidence row. Do not pool the entire matrix."""
    ext = path.suffix.lower()
    if ext == '.json':
        data = db.load(path)
        if isinstance(data, dict):
            data = next((data[k] for k in ('rows','records','studies','evidence') if isinstance(data.get(k),list)), [data])
        if not isinstance(data,list):
            raise ValueError('12 的 JSON 矩阵应提供逐行记录')
        for row in data:
            if isinstance(row,dict) and isinstance(row.get('key'),str):
                yield _structured_row(row)
    elif ext in ('.csv','.tsv'):
        with path.open(encoding='utf-8-sig', newline='') as f:
            for row in csv.DictReader(f, delimiter='\t' if ext=='.tsv' else ','):
                if row.get('key'):
                    yield _structured_row(row)
    elif ext in ('.md','.txt'):
        header = []
        for row in db.read(path).splitlines():
            if not row.strip():
                header = []
                continue
            cells = [cell.strip().strip('`') for cell in row.strip(' |\t').split('|')]
            if cells[0] == 'key':
                header = cells
            elif header and len(header) == len(cells):
                yield _structured_row(dict(zip(header,cells)))
            else:
                yield cells[0], None, None, '|'.join(cells[1:])
    else:
        raise ValueError('12 先交 UTF-8 CSV、TSV、Markdown 或 JSON 矩阵。图表或工作簿可另附。')


def matrix_index(path, keys):
    rows = {}
    for key, study, locator, row in _rows(path):
        if key in keys:
            rows.setdefault(key,[]).append((row, str(study or '').strip(), str(locator or '').strip()))
    if not rows:
        raise ValueError('12 矩阵没有可回连 27 文献库的 key。表格须有 key 列，Markdown 首列写文献键。')
    return rows


def verify(record, question, rows):
    require(record,'question','definition')
    if record['question'] != question:
        raise ValueError('综合记录应回连 06 的原问题')
    coverage = record.get('coverage')
    require(coverage,'status','check','implication')
    if coverage['status'] not in ('bounded','unresolved','addressed'):
        raise ValueError('coverage.status 应区分限定范围内的空白、覆盖待查和已有回答')
    grouped, by_key = {}, {}
    for group in many(record,'groups'):
        require(group,'concept','subquestion','finding','basis','limit','relation')
        name = group['concept'].strip()
        if name in grouped:
            raise ValueError('请区分概念分组，合并重复主题 '+name)
        grouped[name] = []
        studies = set()
        for item in many(group,'evidence'):
            require(item,'key','locator','excerpt')
            key = item['key']
            if key not in rows:
                raise ValueError('综合引用的文献键未见于已登记矩阵 '+key)
            locator = item['locator'].strip()
            matches = {sid for row,sid,location in rows[key]
                       if (locator == location if location else locator in row) and item['excerpt'] in row}
            if not matches:
                raise ValueError('文献键、位置和证据摘录应来自 12 矩阵的同一行 '+key)
            if 'study' in item:
                require(item,'study')
            supplied = item.get('study','').strip()
            known = matches - {''}
            if len(known)>1 or (known and supplied and supplied not in known):
                raise ValueError('研究标识与矩阵不一致，请核对版本 '+key)
            study = next(iter(known),supplied or key)
            if key in by_key and by_key[key] != study:
                raise ValueError('同一文献键在综合记录中的研究标识冲突 '+key)
            by_key[key] = study
            studies.add(study)
            if key not in grouped[name]:
                grouped[name].append(key)
        if group['relation'] not in ('single','consistent','conditional','conflicting','complementary'):
            raise ValueError('需说明组内研究关系 '+name)
        if (group['relation']=='single') != (len(studies)==1):
            raise ValueError('单项研究用 single 标记。同一研究的多个版本不能当成独立证据。')
    return dict(concepts=sorted(grouped),keys=sorted(by_key),sources=grouped,coverage=coverage['status'])


def verify_structure(report, text, checks):
    """An author-side audit must point to current prose, not just a concept in a table."""
    import citations
    import review_prose
    item = report.get('synthesis_check')
    require(item,'concept','excerpt','assessment')
    if item['concept'].strip() not in checks['concepts']:
        raise ValueError('26 需回连综合记录中的一个实际概念')
    paragraphs = [raw for part,_,raw in review_prose.passages(text)
                  if part=='prose' and item['excerpt'] in raw]
    if not paragraphs:
        raise ValueError('26 需定位当前正文中的综合判断，不能仅引用摘要或表格')
    keys = set(checks['sources'][item['concept'].strip()])
    if not any(keys.intersection(citations.keylist(m,False))
               for para in paragraphs for m in citations.MD.finditer(para)):
        raise ValueError('26 选取的正文段落应含该主题至少一项实际引文键，不能用无关来源代替')
