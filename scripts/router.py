"""Offline candidate selection. It never opens user files, contacts services or edits a draft."""
from __future__ import annotations
import re
import unicodedata

import intent
import editorial
import review_synthesis

def has(s, rx):
    return bool(re.search(rx, s, re.I))

PARTS = {"abstract":r"摘要|\babstract\b", "title":r"题名|标题|\btitle\b",
         "introduction":r"引言|绪论|\bintroduction\b","related_work":r"相关工作|related work",
         "methods":r"方法(?:章|部分|段)|\bmethods\b","results":r"结果(?:节|章|部分|段)|\bresults\b",
         "discussion":r"讨论|\bdiscussion\b","conclusion":r"结论|\bconclusions?\b",
         "figures":editorial.CAPTION,"references":r"参考文献|\breferences\b"}
EDIT = editorial.STYLE_EDIT + r"|润色|修改|修订|压到|压缩|缩短|删减|精简|限长|校对|优化措辞|语言编辑|改写|修正|调整措辞|proofread|polish|\bedit\b|改(?:下|一下|好|中文|英文|这|第|摘要|标题|正文|引言)"
RESTRUCTURE = r"重构|重组|重新组织|重写|重拟|没说清|突出.{0,6}贡献|重新写|rewrite"
AUDIT = r"核对|查验|核验|验证|核实|核查|核准|检查|审核|审查|复核|检测|查查|verify|audit|check|是否|能否"
SYSTEMATIC = r"系统(?:性)?(?:文献)?综述|系统评价|prisma|systematic review|meta[\s-]?分析"
REVIEW = r"综述|(?:literature|scoping|narrative|systematic) review"
STYLE_SAMPLE = r"样文|样刊|范文|代表性论文|\b(?:style sample|sample paper|writing sample)\b"
BIO = r"生物医学|医学|临床|患者|病例研究|biomedical|clinical"
CS = r"计算机|机器学习|深度学习|计算机视觉|自然语言处理|神经网络|(?:^|\W)(?:nlp|ml|cv|neurips|icml|iclr)\b|machine learning"
HUM = r"人文|哲学|文学|历史学|史料|文本细读|人文社科|humanities"
PROHIBIT = r"(?:请|暂时|暂|先|现在|也|都|还)?(?:不要|不用|不需要|不必|不允许|无需|禁止|不得|不能|别|勿|不再|不(?=写|改|动|查|修|搜|做|润色|回复|联网|上传|重写|外搜|检索|实际|检测|检查|核查|核对|分析|画|绘|导入|调整|生成|翻译|投稿|提取|输出|引用|排版|访问|执行|处理|应用|使用|代为|分类|转|重排|扩写))"

def prose_feedback(text):
    """A reader's concern authorizes diagnosis alone. A new draft needs a clear request."""
    return (has(text, editorial.STYLE + "|" + editorial.READER_QUESTION + r"|(?:表达|语言|文风|行文|语气|表述|措辞|写法|摘要|综述|正文|论文|稿件).{0,15}"
                      r"(?:不(?:够|太|怎么)?学术|不(?:够|太)?书面|太口语|像工作报告|很奇怪|很别扭|是否学术|是否口语)"
                      r"|(?:检查|分析|诊断|评价|评估|比较|看看|对照).{0,20}(?:语言风格|行文风格|文风|语言表达|学术表达|语言(?=\s*[,。;!?]|\s*$))")
            and not has(text, EDIT+"|"+RESTRUCTURE+r"|撰写|起草|写一|写成|写作要求|编写|按.+生成一|优化|润饰|改成"))


def recognize(c, domain, lang, have, full):
    """Dispatch one independent deliverable. More than one owner requires distinct outputs."""
    t=lambda pat:has(c,pat)
    edit=t(EDIT)
    audit=t(AUDIT)
    if t(r"怎么(?:使用|安装|用)|有哪些(?:功能|技能)|介绍一下|什么是|讲解一下|如何使用|(?:怎么|如何|怎样)(?:以|围绕|就).{1,120}写|what is|how (does|do i)|看看能做什么"):
        return []
    if t(r"(模拟|扮演|假装|以).{0,10}(审稿|评审)|同行评审|peer review|mock review|模拟评审"):
        return [41]
    if t(r"回复(?:信|审稿|编辑|评审|意见)|回答审稿|逐(?:条|点)(?:给出)?(?:答复|回复|回应)|回复草稿|返修(?:信|附信|包)|修回(?:材料|包|信)|回应审稿|rebuttal|response to reviewers|写回复|审稿意见.{0,8}(?:回复|回应)|返修$"):
        return [43]
    if t(r"审稿意见|评审意见|编辑意见|审稿人.{0,8}意见|审稿建议|意见分拣|意见.{0,6}优先级|triage|reviewer comments|处理表") and not t(r"精确替换|补丁|按.{0,6}改稿|应用.{0,5}修改"):
        return [42]
    if t(r"(?:latex|\.?tex).{0,12}(?:转|变成|导出|convert|to).{0,8}(?:word|docx)"):
        return [36]
    if t(r"双盲|匿名(?:化|稿|审稿|评审|检查|处理)|去除身份|anonymi|double.blind"):
        return [38]
    if t(r"latex|\.tex") and t(r"投稿包|编译|构建|缺文件|源文件检查|submission (?:check|package)"):
        return [37]
    if t(r"精确替换|补丁|已(?:经)?(?:确认|批准|同意).{0,8}(?:改动|修改|替换)|按处理表改稿|patch\b"):
        if t(r"word|docx") or "word" in have:return [22]
        return [44] if t(r"markdown|\.md\b") or "markdown" in have else [22]
    if t(r"(?:投稿|初投)(?:附信|信|函)|cover\s*letter|投稿介绍信"):
        return [39]
    if t(r"(?:投稿|初投|投递)(?:资料|文件|材料|清单|准备|包)|准备.{0,6}投稿|材料清单|提交清单|submission checklist"):
        return [40]
    if t(r"gb\s*/?\s*t?\s*7714|国标|中文著录|中文参考文献(?:格式|样式)|参考文献.{0,6}中文格式"):
        return [29]
    if t(r"(?:默认|通用|空白|基础).{0,20}模板|给.{0,20}模板|blank template|default template|通用.{0,9}(?:word|latex)") and not t(r"上传|附件|指定模板|该刊|期刊提供|这个期刊|目标刊") and "template" not in have:
        return [33]
    if prose_feedback(c) and prose_feedback(full):
        return [24] if lang=="en" else [22]
    if (t(r"样文|样刊|范文|代表性论文|参考.{0,5}论文风格") or "samples" in have) and t(r"风格|文风|表达偏好|表达方式|行文|仿写|语气"):
        return [35]
    if t(r"(?:引文|引用|参考文献|文末).{0,6}(?:样式|格式|apa|mla|vancouver)|(?:apa|mla|vancouver).{0,8}(?:引文|引用|参考文献)") and not t("期刊|模板|作者指南|版式|排版"):
        return [34] if "template" in have and audit else [27]
    if t(r"版式|排(?:个|一下)?版|格式(?:要求|合规|检查|适配|调整)|套版|换刊|套用|套模板|按.{0,20}模板|套进|journal formatting") or (audit and (t("模板|作者指南|投稿须知") or "template" in have)) or t(r"按.{0,14}(作者指南|投稿须知)"):
        return [34]
    if t(r"(?:翻译|译成|翻成|译为|中译英|译至|翻译为|译到).{0,8}(?:英文|英语)|中译英|英译稿|translate.{0,16}(?:english|chinese to english)"):
        return [25]
    if t(r"英译中|译成中文|翻成中文|译为中文"):
        return []
    special = review_synthesis.local_request(c)
    if special and not t(r"系统综述|系统性综述|meta[ -]?分析|prisma"):
        return [special]
    if t(r"证据矩阵|对照矩阵|比较矩阵|文献矩阵|横向(?:比较|对比)|(?:论文|文献|pdf).{0,12}(比较表|对照表)|evidence matrix") and not t(r"根据.{0,10}矩阵.{0,10}写"):
        return [12]
    if t(r"(?:论文|文献|研究|结论).{0,12}(?:相反|冲突|分歧|矛盾)|文献分歧|解释分歧|矛盾结论|相反结论|contradictory findings"):
        return [13]
    if t(r"阅读卡|全文精读|精读|读懂这篇|证据摘录|从.{0,20}(?:全文|论文|pdf).{0,10}(?:提取|摘录|抽取)|extract evidence"):
        return [11]
    if t(r"筛选记录|纳排标准|纳入排除|系统综述方案|prisma") and not edit:
        return [3]
    if t(r"研究空白|研究缺口|文献空白|证据缺口|research gap") and not (t(r"引言|摘要|introduction") or edit):
        return [8]
    if t(r"选题|研究方向|研究问题|research question") and t(r"界定|明确|缩小|收窄|确定|细化|凝练|可行性|帮.{0,4}选题|只有|选题$|narrow"):
        return [6]
    if t(r"检索式|检索策略|搜索策略|检索方案|search strateg|query string"):
        return [9]
    if t(r"知网|cnki") and t(r"openalex|arxiv|pubmed|semantic scholar|crossref") and t(r"检索|搜|查|找|search"):
        return [10,9] if t(r"(知网|cnki).*(openalex|arxiv|pubmed|semantic scholar|crossref)") else [9,10]
    if t(r"知网|cnki") and t(r"找|搜|查|检索|获取|search"):
        return [10]
    if t(r"(?:找|查找|搜索|搜集|搜|检索|查|搜寻|收集).{0,14}(?:论文|文献|研究进展|相关研究|题录|pubmed|openalex|arxiv|数据库)|(?:pubmed|openalex|arxiv|数据库).{0,10}(?:检索|搜|查询)|search.{0,16}(?:papers|literature|pubmed|openalex)") and not audit and not t(r"真实|真假|真伪|引用|参考文献|支持|是否"):
        return [9]
    if t(r"bibtex|\.bib\b|\bris\b|csl[ -]*json|zotero|endnote|文献库|题录") and t(r"转(?:换|成|为|到)|互转|迁移|导出为|convert|migrate"):
        return [28]
    if t(r"去重|合并.{0,5}(?:题录|书目|文献库|bib)|整理.{0,6}(?:文献|题录|书目|bib)|导入.{0,6}(?:题录|文献|bib|ris)|补全元数据|deduplicat"):
        return [27]
    support=t(r"原文(?:依据|支持|出处)|证据不足|证据支持|支持.{0,10}(?:论断|这句话|主张|论点|结论|讨论|说法|断言|观点|陈述)|(?:引用|文献|原文|证据).{0,12}(?:支持|支撑|足够|充分)|论断.{0,9}(?:证据|出处|来源|支持)|支持程度|claim audit|support.{0,12}claim")
    identity=t(r"真假|真伪|真实性|编造|是编的|虚构|是否真实|是否存在|能否查到|doi.{0,5}(?:正确|匹配|有效)|bibliograph.{0,12}verif")
    if support:return [30,31] if identity else [31]
    if t(r"(统计|样本量|数值|数字|单位|置信区间|p\s*值|数据一致性|statistic|sample size)") and (audit or t(r"一致|异常|冲突|不符|矛盾|比对|是否")):
        return [32]
    if t(r"doi|引用|参考文献|题录|引文|文献|references|citation") and (audit or identity or t(r"查.{0,4}(?:doi|引用|引文|文献真伪)|对照.{0,5}文献")):
        return [30]
    if t(r"论证结构|结构诊断|结构审查|逻辑(?:结构|问题|漏洞|检查|不通|诊断|连贯|是否)|章节衔接|前后矛盾|结构问题|structure audit|logic audit") or (audit and t("逻辑|篇章|结构|论证|段落衔接")):
        return [26]
    if t(editorial.CAPTION):
        return [20]
    if t(r"绘图|绘制|画图|画.{0,9}(?:折线图|数据图|柱状图|散点图)|数据图|配色|图稿导出|visuali[sz]|plot\b"):
        return [21]
    if editorial.notes_to_prose(c) and not t(r"摘要|关键词|标题|题名|结果(?:分析|段|节)|实验分析"):
        return [24] if lang=="en" else [22]
    if t(r"语法问题|语病|改表达|措辞问题|拼写问题|检查语法"):
        return [24] if lang=="en" else [22]
    if t(r"硕士论文|博士论文|学位论文|硕博论文|毕业论文") and not t(r"摘要|标题|关键词") and lang != "en" and domain!="humanities":
        return [23]
    if t(PARTS["abstract"]+"|"+PARTS["title"]+r"|关键词|highlights|亮点") and not t(r"提取.{0,4}(?:论文|文献)"):
        if t(RESTRUCTURE) or t(r"写|起草|拟定|生成|拟个|拟一|帮我拟|取个|设计|拟题|拟.{0,4}标题|拟.{0,4}题名|draft|write|字以内|限制在|压到|字数|词以内|限长"):
            return [14]
        if edit:
            return [24] if lang=="en" else [22]
        if t(r"题名|标题|关键词|highlights|亮点|摘要$") and not t(r"有一|上传|附件|给你"):
            return [14]
    if edit or (t(RESTRUCTURE) and (editorial.paragraph_only(c) or t(r"(?:这篇|现有|已有|这份).{0,12}综述(?:的)?正文"))):
        if t(r"回复|返修"):return [43]
        return [24] if lang=="en" and not t(r"实质|论证重构|重排结构") else [22]
    if t(r"引言|贡献段|introduction"):
        return [15] if domain=='cs' or t(r"技术|工程|贡献段|缺口|研究空白|强化贡献") else [1]
    if t(r"相关工作|related work"):
        return [16]
    if t(r"方法(?:段|节|章|部分)|实验方法|方法学|研究方法$|复现信息|methods\b"):
        return [17]
    if t(r"重构.{0,6}(?:贡献|故事)|研究主线|故事线|论文主线|创新点|核心贡献|(?:提炼|概括|梳理).{0,12}(?:贡献|主张|主线)|good story"):
        return [7]
    if t(SYSTEMATIC):return [3]
    if t(REVIEW) and (t(r"写|生成|完成|做|整理|起草|撰|draft|write|^.{0,4}综述$")):
        return [2] if lang!="en" else [22]
    if t(r"(?:写|起草|生成|撰写|整理成).{0,12}(?:消融实验分析|实验分析)") and editorial.paragraph_only(c):
        return [5] if domain=="cs" or t("消融实验") else [18] if domain=="biomed" else [1]
    if t(r"(?:写|拟|草拟|起草|撰写|整理|完成|生成|做|draft|write).{0,12}(?:讨论|结果(?:章|段|节|部分)?|结论|results|discussion|conclusion)") and not t(r"(?:整篇|完整).{0,10}论文"):
        if t(PARTS["discussion"]) and domain=="biomed":return [19]
        if t(r"结果|results") and domain=="biomed":return [18]
        return [5] if domain=="cs" else [1]
    if t(r"(?:写|起草|做|完成|生成|撰|构思|设计|拟|规划).{0,25}(?:论文|整篇|全稿|全文|初稿|文章|稿件|提纲|大纲)|(?:论文|全文).{0,7}(?:撰写|起草|大纲|初稿|写作)|(?:write|draft).{0,30}(?:paper|manuscript)|原创研究论文|实证论文|写一篇$"):
        return [{"cs":5,"humanities":4}.get(domain,1)]
    if t(r"修改前后|改前改后|前后稿|两个版本|两版|两份稿|逐句对照|逐项对比|compare drafts"):
        return ["diff"]
    return []


def _candidates(reg, task, requested=(), offline=False, read_only=False, domain=None, language=None, have=None):
    """Suggest a minimal ordered plan. Conditions never stand for user consent."""
    have=set(have or ())
    s=unicodedata.normalize("NFKC",task).strip().lower()
    s=re.split(r"等(?:我|作者)?(?:确认|同意|批准)(?:后)?再|待(?:我|作者)?确认后|after (?:my )?approval",s)[0]
    offline=offline or has(intent.source_scope_text(s),r"不(?:要|许|可|用|再|能)?(?:联网|上网|外搜|在网上搜|访问外网|使用外网|检索网络|查外网|使用网络|再查数据库|向外发送|检索外部|外查)|离线|只(?:能)?(?:用|依据|根据|参考)(?!.{0,2}(?:知网|cnki|pubmed|openalex|网上|网络))|仅(?:限|用|依据|根据|参考).{0,14}(?:文献|附件|材料|pdf|本地)|offline|no internet|without (?:internet|web)")
    read_only=read_only or has(s,r"只读|只(?:需|要)?(?:列|检查|查验|核对|核查|诊断|查找|给建议|分析|看|提建议|指出|审查|标记)|仅(?:检查|核对|列|诊断)|read.only|do not edit(?! (the )?(body|main text))|不改(?:稿|文件|原稿)|只查(?!.*(?:再写|再改|再排))")
    protect=read_only or has(s,r"(?:不|别|勿)(?:要|用|必)?(?:改(?:写|动)?|动|修改|重写|润色)(?:论文|正文|全文|原文|文字|文稿|内容|主稿)|(?:正文|文字|主稿|原稿)(?:都)?(?:不|别|勿)(?:要)?(?:改|动)|保留原句|只(?:做)?排版|仅排版|不更改措辞|keep (?:the )?body|do not (?:edit|change) (?:the )?(body|main text)")
    comparison=has(s,r"对比|改前改后|修改前后|逐(?:句|项|条).{0,8}(?:对照|理由|原因|说明|改动)|修改理由|修改说明|前后稿|两版|两个版本|compare drafts|show changes") and not has(s,r"不(?:用|要|必)?(?:对比|对照|逐句|列出理由)")
    if has(s,"已有.{0,8}(?:处理表|分拣表)|上次的处理表"):have.add("triage")
    if has(s,r"已(?:经)?有.{0,4}(?:证据矩阵|矩阵)"):have.add("matrix")
    if has(s,r"已(?:经)?有.{0,6}(?:阅读卡|摘录|笔记)"):have.add("notes")
    for clause in re.split(r"[,。;!?\n]",s):
        if has(clause,STYLE_SAMPLE):
            have.add("samples")
        elif has(clause,r"提供.{0,6}(?:全文|pdf)|附件.{0,5}pdf|\d+\s*篇\s*pdf"):
            have.add("fulltext")
    if has(s,r"(?:上传|提供|附件|附带|我的|已有).{0,12}模板"):have.add("template")
    if has(s,r"markdown|\.md\b"):have.add("markdown")
    # Keep subject matter as context. A forbidden operation must not activate an entry.
    active=re.sub(PROHIBIT+r"[^,。;!?，；\n]*"," ",s)
    active=re.sub(r"(?:do not|don't|without|no)\s+(?:change|edit|rewrite|draft|write|modify|search)[^,.;\n]*"," ",active)
    if domain is None:
        domain="biomed" if has(active,BIO) else "cs" if has(active,CS) else "humanities" if has(active,HUM) else "general"
    if read_only and has(active,r"排版|套版|只调整版式|只改格式") and not has(active,r"只读|只列|只检查|只查|只给|仅检查|核对|检查|列出问题"):
        read_only=False
    if not has(active,EDIT+"|"+RESTRUCTURE+r"|起草|套用|改成|撰写|生成|写一|给出回复|写回复|逐条回复|整理成|并回复|转.{0,4}word|查询") and has(active,r"(?:检查|核查|对照|核对|诊断|只比较|只对比|查下|查验|仅审核|审查|列出问题|列问题)"):
        read_only=protect=True
    if not requested and (prose_feedback(active) or
                          (has(active,editorial.STYLE) and has(active,r"怎么|如何|怎样|是否需要|有必要")) or
                          (has(active,editorial.CAPTION) and has(active,AUDIT) and not has(active,EDIT))):
        read_only=protect=True
    if language is None:
        language_text=intent.writing_language_text(active)
        language="en" if has(language_text,r"英文|英语|english|proofread|polish|edit (?:the )?abstract") else "zh" if "中文" in language_text else "en" if has(s,r"英文|英语|english") and "语法" in active else "unknown"
    num={int(v["id"]):k for k,v in reg["skills"].items()}
    tasks=[]
    gaps=[]
    ops=[]
    parts=[]
    def note(msg):
        if msg not in gaps:gaps.append(msg)
    def add(n):
        if n=="diff":
            if "diff" not in ops:ops.append("diff")
            return
        if n not in tasks:tasks.append(n)
    if requested:
        for key in requested:
            if reg["skills"][key]["mode"]=="dependency":
                raise ValueError(f"{key} 是共享依赖，不能作为用户任务")
            add(int(reg["skills"][key]["id"]))
    else:
        # An exclusive local request outranks a description of the paper.
        limited=re.search(r"(?:^|[,;。\n])\s*(?:(?:请|现在|我|这次|本次|先|你|目前|但|所以)\s*)*(?:只|仅)(?:需要|需|要)?(?=改|重写|重构|重组|重新|润色|修|写|做|列|给|看|核|查|排版|诊断|检查|处理|压缩|提取|整理|翻译|生成|输出)",active)
        focus=active
        if has(active,r"\b(?:write|draft)\b") and has(active,r"\babstract only\b"):
            focus="write abstract only"
        if limited and not has(active[:limited.start()],r"检查|(?:核查|核对)|版式|排版|按.{0,10}模板|把.{0,22}做成|查.{0,6}doi|分类|优先级"):
            tail=active[limited.end():]
            if not has(tail,r"^(?:列|给|输出|看|做|检查)(?:出)?(?:问题|差异|建议|清单|诊断|表格|对照|格式)|^改(?:表达|语法|措辞)$"):
                focus=tail
        split=r"[,;。\n]|(?:然后|接着|之后再|并且|同时|随后|并|再|以及|和)(?=再?按|再?查|再?核|检查|撰写|起草|写|做|整理|输出|生成|给|改|翻译|润色|提交|准备|列出|复核|评估|套用|排版|确认|补充|导出|转换)"
        for c in re.split(split,focus):
            c=c.strip()
            if not c:continue
            if 20 in tasks and re.fullmatch(r"(?:只|仅)(?:给|要|输出|需)(?:英文|中文)?标题",c):continue
            if 22 in tasks and editorial.notes_to_prose(focus) and re.fullmatch(r"(?:适合|准备)?(?:放在|用于|用在|放进)(?:综述|论文)?的?(?:引言|正文|讨论|结论)",c):continue
            if has(focus,r"综述|分类框架|技术路线") and re.fullmatch(r"(?:请|根据|基于|用)?(?:现有的?|已核实的?|这批|这些|已有的?|给定的?|所附的?)*(?:阅读卡|阅读笔记)",c):continue
            ids=recognize(c,domain,language,have,focus)
            if not ids:continue
            for n in ids:add(n)
            if any(n in (1,5,14,15,16,17,18,19,20,22,23,24,25,44) for n in ids):
                for name,pat in PARTS.items():
                    if has(c,pat) and name not in parts:parts.append(name)
        if not tasks and not ops:
            for n in recognize(focus,domain,language,have,focus):add(n)
        if 27 in tasks and 34 in tasks and has(focus,"期刊|格式|模板") and not has(focus,"去重|题录|合并|文献库|导入"):
            tasks.remove(27)
        if 43 in tasks and 42 in tasks and ("triage" in have or not has(active,r"分类|分拣|排.{0,5}优先级|整理成.{0,5}处理表")):
            tasks.remove(42)
        if 3 in tasks and 2 in tasks:tasks.remove(2)
        if 14 in tasks and 22 in tasks and parts==["abstract"] and not has(focus,r"再润色|再修改"):tasks.remove(22)
        if 3 in tasks and 27 in tasks and not has(active,r"单独|另.{0,2}给"):tasks.remove(27)
        if 12 in tasks and 2 in tasks and not has(active,r"单独|另.{0,2}给|再写|再用|先.{0,12}矩阵|同时交"):
            tasks.remove(12)
        if 43 in tasks and "triage" in have:note("复用已有处理表，回复中区分已改、拟改和未采纳。")
        if not parts and tasks and all(n in (14,22,23,24,25) for n in tasks):
            parts=[k for k,pat in PARTS.items() if has(focus,pat)]
        if language=="en" and 22 in tasks and has(focus,REVIEW):
            note("英文叙述性综述按分节方式组织。02 面向中文综述，不强套其语言要求。")
    strategy=has(active,r"检索式|检索策略|检索方案|查询式|search strateg|query string") and not has(active,r"实际(?:访问|查|检索)|执行检索")
    steps=[]
    if comparison and (ops or any(n in (1,5,14,15,16,17,18,19,20,22,23,24,25,35,44) for n in tasks)):
        add("diff")
    if has(s,r"逐句|逐项|逐条") and "diff" in ops:
        note("交逐项原句、改句和理由。字段比较只能辅助检查修改范围。")
    if has(task,r"等(?:我|作者)?(?:确认|同意)|待确认|after (?:my )?approval"):
        note("按要求在确认点停下，不提前执行后续操作。")
    for n in tasks:
        key=num[n];v=reg["skills"][key]
        if n in (9,10) and offline and not strategy:
            note("当前仅用指定材料，跳过外部数据库查询。")
            continue
        if n in (18,19) and domain!="biomed":
            note("生物医学章节入口需明确研究领域。通用论文可用 01 的局部章节模式。")
            continue
        if n==44 and ("markdown" not in have or read_only or protect or "word" in have):
            note("精确补丁仅限作者已批准、可唯一定位的 Markdown 原文。当前仅给出待核项。")
            continue
        if n==35 and (protect or "samples" not in have):
            note("期刊文风改写需要有样文且允许修改内容。仅检查版式时用 34。")
            continue
        if n==33 and "template" in have and not has(s,r"另.{0,6}通用|仍用默认|只用默认"):
            note("已有模板，按用户指定的格式任务使用 34，避免覆盖原模板。")
            continue
        if n in (9,10) and not strategy:
            note("执行检索前确认数据库与访问条件。只发送必要且允许公开的检索词。")
        if n==30 and offline:note("仅比对本地题录及已有核验记录，未独立确认出版状态。")
        if n==31:note("必须对照原文位置。缺少可读原文的论断保留待核。")
        if n==12 and "notes" not in have:note("缺阅读记录时，用 11 按缺失字段补读全文。题录不能代替方法与结果。")
        if n in (2,3) and ("matrix" in have or "notes" in have):note("复用现有阅读卡或矩阵，只补与本次问题有关的空缺。")
        if n==43 and protect:note("只处理回复所需材料，未实施的改动不能写成已完成。")
        if n==34 and "template" not in have:note("先核对指定指南或模板。缺少官方要求时仅做通用检查。")
        mode="按指定范围交付"
        out=v["output"]
        if n==27 and has(active,r"参考文献格式|引用格式|引文样式|apa|mla|vancouver"):
            mode="仅处理引文样式";out="按约定样式生成参考文献与正文引用副本，保留原库"
        if n in (9,10) and strategy:
            mode="仅准备检索式";out="检索式与记录表，不执行外部查询"
        elif n==34:
            mode="只读对照" if read_only else "只改版式"
            out="格式问题、依据和位置" if read_only else "排版副本与无法满足的要求，保留措辞"
        elif n==43 and protect:
            mode="只处理回复，主稿只读";out="回复草案，分开列出已完成和拟改事项"
        elif n==42:mode="只做意见处理表"
        elif n in (26,30,31,32,37,41):mode="只交核查报告"
        elif n in (1,5) and parts:mode="只执行指定章节"
        if read_only and n not in (9,10,12,26,30,31,32,34,37,40,41,42):
            mode="只读诊断";out="只列位置、问题和建议，不生成修改稿"
        steps.append(dict(id=v["id"],skill=key,name=v["name"],mode=mode,entry=v["entry"],
                          input=v["input"],output=out,reason=v["use"],boundary=v["boundary"],requires=v["requires"]))
    if not steps and not ops and not gaps:
        note("没有明确对应的交付物。结合对话确认目标和范围，不默认启动全文写作。")
    limit=re.search(r"(\d+)\s*(个?字符|个?字|个?词|words?)\s*(?:以内|之内|以下|内|上限)?",s)
    guides=[]
    for step in steps:
        for wf in reg["workflows"].values():
            if step["skill"] in [wf["primary"],*wf["alternatives"]]:
                if wf["entry"] not in guides:guides.append(wf["entry"])
    return dict(guides=guides,status="plan" if (steps or ops) else "clarify",executed=False,
                constraints=dict(offline=offline,read_only=read_only,protect_body=protect,
                    scope=parts,comparison="diff" in ops,language=language,domain=domain,
                    length_limit=limit.group(0).strip() if limit else None,
                    search_strategy_only=strategy,available=sorted(have)),
                steps=steps,local_operations=ops,notes=gaps)


def suggest(reg,task,requested=(),offline=False,read_only=False,domain=None,language=None,
            have=None,profile=None,semantic=None,workflow=None):
    """Resolve the active request and permissions first, then propose registered owners."""
    ctx=intent.analyze(task,profile,language,domain,read_only,semantic)
    available=set(have or ()) | set((profile or {}).get("available",[]))
    lk={int(v['id']):key for key,v in reg['skills'].items()}
    picked=[lk[i] for i in ctx["host_ids"]] if semantic is not None else requested
    plan=_candidates(reg,ctx["normalized"],picked,offline,ctx["read_only"],ctx["domain"],ctx["language"],available)
    import scheduling
    if semantic is None and (not requested or workflow in ("full-paper","review-paper","research-report","data-paper")):
        scheduling.refine(reg,ctx,profile,available,plan,lk,workflow)
    c=plan["constraints"]
    ids=[int(x["id"]) for x in plan["steps"]]
    if (plan.get("workflow",workflow)=="review-paper" or {2,3,46,47,48}.intersection(ids)
            or (not plan.get("workflow") and has(ctx["effective"],REVIEW))):
        scheduling.review_context(plan,lk,ctx['effective'])
    writers=[n for n in ids if n in (1,2,3,4,5,14,15,16,17,18,19,20,22,23,24,25,35,44)]
    if (plan.get('analysis_plan',{}).get('assemble') or plan.get('topic_plan')) and 20 in writers and len(writers)>1:
        writers.remove(20)
    if plan.get('topic_plan'):
        ctx['write_targets']=[]
        ctx['checks']=[v for i,v in ((30,'题录身份'),(41,'模拟同行评审'),(26,'稿件结构'),(32,'数值与统计'),(31,'主张与证据')) if i in ids]
    if ctx["read_only"] or (ids and all(n in (13,26,30,31,32,37,41,42,46,47,48) for n in ids)):
        c["read_only"]=True
    if ctx["write_targets"] and writers and not ctx["read_only"] and not has(ctx['effective'],r"只读|仅检查|只检查|只核查|只查|只列"):
        c['read_only']=False
    # A passage in the body is not authorization to replace a manuscript field.
    excerpt = (not workflow and not plan.get('workflow') and editorial.paragraph_only(ctx["effective"])
               and len(writers) == 1 and writers[0] in (1,4,5,15,16,17,18,19,22,23,24,25)
               and not set(ctx["write_targets"]).intersection({"abstract","title"}))
    captions = (not workflow and not plan.get('workflow') and (writers == [20] or
                 (writers == [25] and c['scope']==['figures'])))
    if captions:
        ctx['write_targets'] = []
        c['scope'] = ['figures']
        c['protect_body'] = True
    elif excerpt:
        if set(ctx['write_targets']) & set(ctx['protected']):
            c['read_only'] = True
        ctx["write_targets"] = []
        c["scope"] = ["paragraph"]
        c["protect_body"] = True
    elif not writers and ctx["check_targets"]:
        c["scope"]=ctx["check_targets"]
    elif ctx['write_targets'] and writers:
        c["scope"]=ctx["write_targets"]
    locks=ctx["protected"]
    if "body" in locks or c["read_only"] or (c["scope"] and "body" not in c["scope"]):
        c["protect_body"]=True
    # A plan cannot grant general write access. Automatic acceptance requires
    # a positive edit target, a matching owner and no conflicting prohibition.
    allowed=[k for k in ctx["write_targets"] if k not in locks and not (k=="body" and c["protect_body"])]
    if c['read_only'] or not writers:
        allowed=[]
    if ctx['write_targets'] and not allowed and writers:
        c["read_only"]=True
        plan["notes"].append("没有同时满足修改授权与保护条件的字段，只提供诊断。")
    if c["read_only"]:
        for step in plan["steps"]:
            if int(step["id"]) in writers:
                step.update(mode="只读诊断",output="检查范围、问题和建议，不写稿")
    c.update(editable_fields=allowed,locked_fields=locks,check_scope=ctx["check_targets"],
             wait_for_confirmation=bool(ctx["deferred"]),deferred=ctx["deferred"],
             language_basis=ctx["language_basis"])
    review_synthesis.guide(plan)
    editorial.attach(plan, ctx['effective'])
    if ctx['deferred']:
        plan["notes"].append("在确认点停止。后续指令未获授权，不在本轮执行。")
    if profile:
        plan["material"]=profile
        plan["notes"].extend(profile["warnings"])
    plan["routing"]={"basis":"host_intent" if semantic else "manual" if requested else "topic" if plan.get("topic_plan") else "local",
                     "active":ctx["effective"],"checks":ctx["checks"],"owners":[lk[n] for n in writers]}
    return plan
