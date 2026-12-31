"""Interpret requested actions separately from protected content, timing and context."""
from __future__ import annotations
import re
import unicodedata

import editorial

WAIT = re.compile(r"(?:等(?:到)?|待|如果|只有|经|在|待到)(?:我|作者|用户|本人|我们)?(?:看过并|明确|先|已经|最终)?(?:确认|同意|审核通过|批准|点头|看完|审完)(?:了|后|之后|通过|同意)?(?:才|再)?|(?:确认|批准|同意)后再|(?:wait for|after|once|until|if)\s+(?:i\s+(?:agree|approve|confirm)|(?:my|author)\s+(?:approval|confirmation))",re.I)
DENY = r"不能|不可|不得|不要|不用|不许|不允许|不准|莫|严禁|禁止|无需|别|勿|不再|不必|暂不|先不|不(?=改|动|写|修|润|碰|编|调整|处理|重)"
ACTION = r"改动|改写|修改|润色|动|改|碰|修订|重写|编辑|调整|重构|重组|压缩|替换|重排|写|删|加|变更"
EN_DENY = r"do not|don't|never|must not|cannot|without|no changes? to|leave|keep"
BODY = r"正文|主稿|全文|其余部分|其他部分|其他章节|其它部分|其他内容|其他段落|原稿|主体|body|main text|rest of (?:the )?(?:paper|manuscript)"
FIELDS = {"abstract": r"摘要|内容提要|abstract\b|summary paragraph",
          "title":r"标题|题目|题名|\btitle\b","introduction":r"引言|绪论|introduction",
          "methods":r"方法(?:章|段|节|部分)|研究方法|\bmethods\b",
          "results":r"结果(?:章|段|节|部分)|\bresults\b",
          "discussion":r"讨论|\bdiscussion\b","conclusion":r"结论|\bconclusions?\b",
          "references":r"参考文献|文献表|\breferences\b","body":BODY}
WRITE = re.compile(editorial.STYLE_EDIT + r"|润色|修订|调整|改写|重构|重新组织|重写|重组|修改|改好|压到|压缩|精简|缩短|凝练|打磨|说得更清楚|改一改|完善|修正|更新|重拟|优化|改下|编辑|改(?:一?下|动|成|为|第|中|英|正文|摘要|标题|这|引言|全|论|讨|方)|翻译|起草|拟写|撰写|写(?:一|个|英|中|摘|新|完|讨|结|正)|\b(?:polish|rewrite|edit|revise|proofread|shorten|rephrase|draft)\b",re.I)
CHECK = re.compile(r"核对|核查|查验|核验|确认|帮.{0,3}看看|检查|对照|审查|比对|复核|有没有|有无|是否|一致|相符|夸大|过头|说得太满|说得这么绝对|讲重|判断|凭据|依据|证据|check|verify|validate|audit|backed by|consistent with",re.I)
EVIDENCE = re.compile(r"事实|结论|论断|说法|主张|推论|发现|陈述|夸大|过头|支持|证据|依据|说得太满|说得这么绝对|讲重|claim|conclusion|assertion|support|evidence",re.I)
COUNT = re.compile(r"数字|数值|数据(?!库|集)|统计|样本(?:数|量)|单位|分母|计数|数量|数目|[pn]\s*值|人数|percentages?|sample sizes?|numbers?|statistics",re.I)
SPLIT=r"[,;。!?\n]|(?<!\d)\.(?=\s|$)|(?:然后|并且|再|之后|接着|同时|还要|并|最后|以及|和|and then |then )(?=请|改|核|检|润|重|写|复|验|确|整理|修|对照|只|仅|polish|edit|check|verify)"
# These slots may be supplied by the host language model. No file text is a slot.
ALIASES={"verify_identity":30,"check_support":31,"audit_statistics":32,"structure_review":26,
         "compare_evidence":12,"triage_reviews":42,"response":43,"journal_format":34,
         "restructure_abstract":14,"copyedit":0,"translate_zh_en":25}

def fields_for(s):
    s = editorial.caption_targets(s)
    return [k for k,pattern in FIELDS.items() if re.search(pattern,s,re.I)]

def normalize(s):
    return unicodedata.normalize("NFKC",s).replace("’","'").strip().lower()

def source_scope_text(text):
    """Keep tool and exemplar roles separate from restrictions on evidence."""
    text = re.sub(r'(样文|范文|样刊|参考论文)\s*(?:只|仅)用于(?=对照|比较|参考|排版|风格|格式)',
                  r'\1用于', text)
    # Match a complete tool phrase only. A following source qualifier such as
    # "只用 Research Writing 中已有的文献" must still trigger offline handling.
    return re.sub(
        r'(?:只(?:能)?|仅)(?:使用|用|调用)\s*\$?research[ _-]+writing(?:\s*skill)?'
        r'(?:\s*(?:和|及|与)?\s*(?:它自带|包内|内置|自带)(?:的)?\s*子\s*skills?)?'
        r'(?=\s*(?:$|[,，。;；!！?？\n]))',
        'research-writing', text, flags=re.I)


def writing_language_text(text):
    """Only the target language determines who writes a review."""
    text=re.sub(r'(检索|搜集|搜寻|查阅|参考|纳入|引用|整合|优先|阅读|使用|筛选)'
                r'(?:(?:截至|截止到?)\s*\d{4}[\d年月日 ./\-]{0,18}(?:之前|以前|前)?)?'
                r'(?:公开|发表的|的|已发表的|国内外)*'
                r'(?:中英文|中英双语|中文和英文|英文和中文|中文|英文|英语)(?=期刊|文献|论文|研究|资料|报告|来源)',r'\1',text)
    return re.sub(r'中英文(?=文献|来源|资料|数据库)', '', text)

def paper_topic(text):
    """Find an explicit subject and a request for a new manuscript, not a chapter."""
    if re.search(r'只(?:要|需|改|润|检查|查|给|列|看|讲|说|解释|讨论|演示)|仅(?:需|改|给|讲|检查|润色)|先(?:给|列|拟|做|讨论)|'
                 r'不(?:要|用|必|能|许|得)?(?:直接|实际|再)?(?:写|撰写|起草|生成|动笔)|别写|禁止写|'
                 r'(?:不要|不必|不用|禁止|别|勿|无需|不允许|暂不|不想)(?:再|你|帮我)?(?:以|围绕|就|关于|针对)|'
                 r'(?:怎么|如何|怎样)(?:以|用|围绕|根据|就|把)|怎么写|如何写|怎么用|如何使用|能做什么|提纲|大纲|写作思路|设计思路|写作计划|开题报告|示例提示|'
                 r'只读|只(?:写|做|生成)(?!一?篇)|仅写(?!一?篇)|(?:论文|文章|稿件)(?:的)?(?:摘要|题[目名]|标题|引言|方法|结果|讨论|结论|某章)|'
                 r'\b(?:outline|abstract only|only the|do not (?:draft|write)|how (?:to|do i|can i|would i) (?:write|draft)|proposal)\b',text):
        return ''
    paper=r'(?:论文|文章|稿件|综述|全文|调研报告|研究报告|技术报告|专题报告|报告|研究)'
    write=r'(?:撰写|起草|写|生成|完成|做|开展)(?:一?篇|一份|一个|一项|个)?(?:完整|有深度|有一定深度|更有深度|深入|高质量|深度|整篇|中英文|中文|英文|期刊|原创|机器学习|计算机|工程|人文社科|研究型?|学术|科学|科研|实证|结构化|叙述性|范围|系统性?|文献|综述|性|的)*'
    review = re.search(r'(?:^|[,;。\n])\s*(?:请|帮我|请帮我)?综述(?:一下)?(?:近[一二两三四五六七八九十\d]+年)?([^,;。!?\n]{2,160})', text)
    if review and re.search(r'(?:写成|撰写|写一篇|生成).{0,12}综述',text):
        return review[1].strip()
    if not re.search(write+r'(?:(?:关于|题为|有关)[^,;。\n]{2,160}|《[^》]+》)?'+paper+r'|\b(?:write|draft)\b.{0,36}\b(?:paper|manuscript|review)\b',text):
        return ''
    for pattern in (
        r'(?:以|就)?[《“"]([^》”"\n]{2,160})[》”"]',
        r'(?:(?<!可)以|就)([^,;。!?！？\n]{2,160}?)(?:这个|这[一项]?)?(?:为题|为主题|为研究对象|为选题)',
        # "研究" may be part of the subject, as in "……的研究与应用的中文综述".
        r'(?:围绕|关于|有关|针对|就)([^,;。!?！？\n]{2,160}?)的(?:深度|中文|英文|结构化|叙述性|系统性?|范围|文献|学术|期刊)*综述',
        r'(?:题为|(?:题目|主题|标题)(?:是|为|:)|围绕|关于|有关|针对|就)([^,;。!?！？\n]{2,160}?)(?=的?(?:'+write+r')?'+paper+r'|[,;。!?！？\n]|$)',
        r'\b(?:paper|manuscript|review)\s+(?:about|on|titled)\s+([^,;!?\n]{2,180}?)(?=\.(?:\s|$)|[,;!?\n]|$)',
    ):
        hit=re.search(pattern,text)
        if hit:
            subject=hit[1].strip(' 。.')
            subject=re.sub(r'(?:的)?(?:深度|深入|高质量|系统性|叙述性|文献|研究|综述|调研报告|研究报告|技术报告|专题报告|报告)$','',subject).strip(' 的')
            if len(subject)>=2 and not re.fullmatch(r'这个|那个|相关|这批|这些|上述|该题|这篇|此题|.{0,6}(?:附件|材料|数据表|原稿|手稿)',subject):
                return subject
    return ''

def protected(c,pattern):
    f="(?:"+pattern+")"
    return bool(re.search(r"(?:(?:"+DENY+r").{0,7}(?:"+ACTION+r").{0,7}"+f+
        "|"+f+r".{0,5}(?:"+DENY+r").{0,4}(?:"+ACTION+r")|"+f+
        r".{0,6}(?:不变|保持|原样|保留|只读|不做改动|不作调整|untouched|unchanged)|(?:保持|保留|锁定).{0,3}"+f+
        r"|(?:"+EN_DENY+r").{0,26}"+f+r")", c,re.I))

def analyze(task, profile=None, lang=None, domain=None, read_only=False, semantic=None):
    raw=normalize(task)
    raw=re.sub(r"((?:修改|润色|调整|重写|改)(?:英文|中文)?(?:正文|摘要|标题|引言|结论))(?=(?:不能|不要|禁止|别|不得|不可)(?:改|动|修改|润色))",r"\1,",raw)
    prefix = re.search(r"(?:在|等)?(?:我|作者)?(?:确认|同意|批准)前(?:请|先)?(?:不要|不能|别|禁止|不许)(?:动|改|写|润色|修改)[^,。;]*[,。;]",raw)
    boundary=WAIT.search(raw) if not prefix else None
    active=raw[:boundary.start()] if boundary else raw
    later=raw[boundary.start():] if boundary else ""
    if prefix:
        later=prefix[0].strip(",;。")
        active=raw[:prefix.start()]+raw[prefix.end():]
        read_only=True
    # Preserve a negative directive before matching a downstream approval.
    if re.search(r"(?:未经|尚未|没有)(?:我|作者)?(?:确认|同意|授权)",raw) and not re.search("只(?:润|改|修)",raw):
        read_only=True
    clauses=[x.strip() for x in re.split(SPLIT,active) if x.strip()]
    locked=set()
    written=[]
    reads=[]
    evidence=[]
    chunks=[]
    full_deny=False
    intent_map=[]
    for c in clauses:
        c = editorial.caption_targets(c)
        if re.fullmatch(r"(?:再|然后|最后|同时)?(?:标注|附上|解释|给出|列出|说明|写明)(?:每处|各处)?(?:修改|改动)(?:原因|理由|说明|依据)",c):
            chunks.append("逐句列出理由")
            continue
        locks={k for k,p in FIELDS.items() if protected(c,p)}
        locked.update(locks)
        if re.fullmatch(r"(?:请|现在|暂时|先|也|都|还)*(?:"+DENY+r")(?:直接)?(?:改稿|动笔|改写|修改|润色|改|重写|写入|改文件|改原稿|改动原文|动原文)(?:了|哦)?",c):
            full_deny=True
        if re.search(r"(?:只能|仅供|全程|本轮)?只读|只给建议|只提建议|只列问题|review only",c):
            full_deny=True
        fields=[k for k,p in FIELDS.items() if re.search(p,c,re.I)]
        denied=bool(re.search(r"(?:"+DENY+r").{0,4}(?:"+ACTION+r")|(?:do not|never|don't|must not|without)\s+(?:edit|modify|rewrite|change|writing|revising)",c,re.I))
        if c.startswith(("不需要","无需","不要","不用","别","禁止","勿","不检查","不核","不做","不再","不查","不分析","不搜","不验证","不处理","不评估","不看")) and not CHECK.search(c[:2]):
            chunks.append(c)
            continue
        check=CHECK.search(c)
        writing=WRITE.search(c)
        write=bool(writing and not denied and not (check and check.start()<writing.start()))
        if write:
            # Keep read-only context before a directive out of the write list.
            tail = c[writing.end():] if writing else ""
            after = [k for k in fields if re.search(FIELDS[k],tail,re.I)]
            targets = after or fields
            if re.search(r"参考|根据|依据|对照|结合|照着|based on|using",c[:writing.start()]):
                targets = [k for k in fields if re.search(FIELDS[k],c[writing.start():],re.I)]
            if "abstract" in targets and "body" in targets and not re.search("摘要[和及与、]正文|正文[和及与、]摘要|abstract and (?:the )?body",c):
                targets.remove("body")
            for f in targets:
                if f not in written and f not in locks:
                    written.append(f)
        if check:
            reads.extend(k for k in fields if k not in reads)
        is_fact=check and EVIDENCE.search(c) and not COUNT.search(c) and not write and not re.search("真实性|真假|真伪|论文结构|结构审|逻辑|文献分歧|结论冲突|矛盾|议题|分拣|机构",c)
        if check and "abstract" in fields and re.search("依据|原文|对照正文|根据正文",c) and not write and not COUNT.search(c):
            is_fact=True
        if is_fact and not re.search(r"引用格式|检索式|作者指南|版式|题录|doi|回复|模拟|审稿|研究空白|证据矩阵|提取",c):
            c="核查论断是否有原文支持"
            evidence.append("主张与证据")
        elif check and COUNT.search(c) and not write and not re.search(r"长度|字数|篇幅|数据库|题录|数据声明|模板|可用性|抽取",c):
            c="核对统计数字"
            evidence.append("数值与统计")
        elif write and "abstract" in fields:
            c=re.sub(r"内容提要|summary paragraph","摘要",c)
            c=re.sub("打磨|调整|说得更清楚|改一改|改善措辞|优化措辞|优化表达|修饰","润色",c)
        if locks and not check and not write:
            continue
        chunks.append(c)
    if re.search("不(?:要|用)?(?:动笔|改稿|修改原文)|不做任何修改|read.only",active):
        full_deny=True
    if semantic is not None:
        if not isinstance(semantic,dict) or semantic.get("task")!=task or not isinstance(semantic.get('actions'),list) or not semantic['actions']:
            raise ValueError("语义计划必须逐字对应本轮请求，且有 actions")
        for action in semantic["actions"]:
            if not isinstance(action,dict):raise ValueError("无效语义动作")
            source=normalize(action.get('source',''))
            goal=action.get('intent')
            if not source or goal not in ALIASES or not any(source==c for c in clauses):
                raise ValueError("语义动作必须引用确认点前的完整有效分句")
            if re.search(r"(?:"+DENY+r"|"+EN_DENY+r")",source):
                raise ValueError("不把禁止项作为动作")
            n=ALIASES[goal]
            if n in (0,14,25,43) and not WRITE.search(source) and not re.search("回复|翻成|英译|更流畅",source):
                raise ValueError("原句未授权写入，语义计划不能新增修改权")
            if n in (0,14,25) and not any(t in written for t in fields_for(source)):
                raise ValueError("语义动作缺少明确可修改的字段")
            intent_map.append((active.index(source),n))
    profile=profile or {}
    output_text=writing_language_text(active)
    specified="en" if re.search("英文|英语|english",output_text) else "zh" if re.search("中文",output_text) else None
    auto=profile.get('abstract_language') if re.search(FIELDS['abstract'],active) else None
    if auto not in ('en','zh'):auto=profile.get("language")
    language=lang or specified or (auto if auto in ('zh','en') else None)
    if not domain and profile.get("domain") in ("biomed","cs","humanities") and not re.search("工程|生物医学|计算机|人文|临床|机器学习|通用论文",active):
        domain=profile['domain']
    context={"effective":active,"deferred":later,"normalized":",".join(chunks),"write_targets":written,
             "protected":sorted(locked),"check_targets":reads,"checks":evidence,
             "read_only":bool(read_only or full_deny),"language":language,"domain":domain,
             "language_basis":"argument" if lang else "request" if specified else "material" if language else "unspecified",
             "host_ids":[n or (24 if language=="en" else 22) for _,n in sorted(intent_map)]}
    return context
