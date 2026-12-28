# 文献、证据和引用格式

把三件事分别记录。题录核对回答“是哪一篇、哪个版本”，阅读记录回答“原文在什么条件下支持这句话”，格式规则回答“期刊希望怎样显示”。文献库可以比文末表大。一条文献可以支持多处表述，每处分别判断。

## 1　选择材料

- **只用作者材料**。读取已给的题录、论文原文、标注和手稿。限定本地时全程不联网。若只有原文，先读首页及出版信息，手动整理可核对的题录。若只有题录，可以去重、整理和排版，支持程度保持待核。
- **先用现有库，再补缺口**。用户允许补检时，列出确实缺证的句子，按研究问题、对象和方法检索。只用可公开的关键词、题名或 DOI。优先读原始研究和纠正记录，保留不同结果。新候选先单列。
- **从主题开始**。记录数据库、日期、关键词、纳入理由和版本。说明覆盖范围。对系统综述另保存完整策略和筛选过程。一次检索不能证明没有其他研究。

Zotero、EndNote 可经已有授权连接读取或使用作者导出文件。不要直接改动个人库。PDF 需要实际阅读，扫描版核对 OCR、页码与表注。检索不到、只有摘要、订阅受限或版本不明时如实降级。

下文命令中的 `scripts/` 和 `assets/` 相对于本 Skill，实际调用时换成绝对路径。其余路径在作者项目中。使用 Python 3.10+ 和 UTF-8，每次 `--out` 指定新的目录。基础流程使用标准库。Windows 终端出现乱码时可在当前进程中设置 `PYTHONIOENCODING=utf-8`，再以 UTF-8 读取结果文件。

## 2　导入与去重

```sh
python -B scripts/library.py build assets/example/papers.bib --out refs
python -B scripts/library.py build more.ris zotero.json --base refs/library.json --out refs-v2
```

[导入脚本](../scripts/library.py)支持常规 BibTeX、RIS、EndNote Tagged（.enw 或 .txt）、CSL JSON 和经 Pandoc 读取的 EndNote XML。复杂 BibTeX 宏先用相应解析器转成 CSL JSON。保留源文件用于核对姓名、重音、机构作者、大小写、页码和自定义字段。导出格式的字段可能有损失。

- `library.json` 是项目库，保留来源、主键、别名和冲突。`library.bib`、`library.csl.json` 用于交换。`import.md` 汇报去重和待核项。增量导入传入上次的 `library.json`。
- 同一 DOI 或完全一致的 arXiv 标识归组，保留优先输入的主键和后续别名。标题相同、版本不同或标识缺失时分别保存。核查同键异文、同一标识下作者、年份、标题或页码冲突，保留原件，在确认过的工作副本修正后重建。仅有标识匹配仍要核对版本。
- 需要联网时可运行以下两个独立示例。每个只发送给定的公开标识或关键词到 [Crossref](https://www.crossref.org/documentation/retrieve-metadata/rest-api/)。从 `candidates.json` 选出已确认的项存入单独的 CSL JSON 再导入。`crossref.json` 保留查询和结果。检查出版者页面及版本、更正和撤稿情况，脚本的风险提示不完整。

```sh
python -B scripts/library.py lookup --doi 10.18653/v1/2025.findings-acl.366 --out by-doi
python -B scripts/library.py lookup --query "related work generation" --limit 5 --out by-topic
```

## 3　将文献和论断关联

在工作副本中用 `[@key]` 或 `[@a; @b]`。每行放一个可独立核对的论断，把引用组放在对应文字后、句末标点前。每篇来源各记一条关联。比较两个来源时，分别写清各自支持的部分。不要改变正式原稿中已有的引用域。先用[示例稿](../assets/example/draft.md)和[示例库](../assets/example/papers.bib)生成待核记录。

```sh
python -B scripts/citations.py refs/library.json assets/example/draft.md --out first-pass
```

读取 `audit.md` 和 `evidence.json`。逐条读原文，记录研究对象、条件、比较组、指标与结论。复制 `evidence.json` 到项目中的 `claims.json` 后填写。参照[两份真实阅读记录](../assets/example/claims.json)。不要把示例记录移用于其他论文。

| 字段 | 如何处理 |
|---|---|
| `at`、`claim`、`key`、`id` | 保留脚本给出的行号或字段名、引用前原句、引用键、文献标识。文献别名指向同一记录。 |
| `access`、`source` | 实际读到全文后记为 `full`，否则用 `abstract`、`metadata` 或 `none`。记录对应文件或稳定链接。 |
| `locator`、`basis` | 标出页、节、表、图或可定位的段落，说明何种证据支持何种表述、有哪些限制。 |
| `status` | `direct` 直接支持，`partial` 仅支持一部分，`background` 只提供背景，`unsupported` 原文不支持，`unverified` 尚未核实。 |

若缺全文、定位或判断依据，脚本把支持状态降为待核。部分支持时缩小范围或拆句，背景文献只用于相应背景陈述。原文相反时记录分歧，修正或移出未经支持的内容。只被授权检查时，给出具体建议，不替作者改稿。重新生成定位和核查表，复读受影响的句子。

## 4　审核与派生投稿版

```sh
python -B scripts/citations.py refs/library.json assets/example/draft.md --evidence assets/example/claims.json --style numeric --strict --out numeric
python -B scripts/citations.py refs/library.json assets/example/draft.md --evidence assets/example/claims.json --style author-date --strict --out author-date
```

[核查脚本](../scripts/citations.py)逐处比对位置、原句、引用键或别名、文献标识。语义判断来自原文阅读。改写或移动后未匹配的旧记录另列，复查上下文再更新。关键术语、单位、否定和限定条件也要人工或由助手复读。关键词提示仅能发现部分疑似漏引。

- `audit.md` 提供双向索引，`audit.json` 供项目记录，`evidence.json` 是本轮阅读记录。无结构问题时另给 `normalized.*`、`cited.bib` 和 `cited.csl.json`。未引用文献保留在项目库中。
- 默认只为已识别且均有直接支持记录、无结构问题的正文生成 `styled.md` 等排版结果。`--strict` 遇到缺键、旧记录失效、待核或非直接支持等返回 3，输入或运行错误返回 2。普通模式会输出报告，退出码 0 单独不能证明审核通过。无论结果如何都需检查未标注的句子和文末表。
- 只要求排版时可加 `--format-only`。它允许保留未核实的引文状态并排版，无法绕过缺键和结构问题。应保留审核说明，不能把排版结果称为已核实。
- `numeric` 依首次出现编号，`author-date` 用简化作者年份。这两种内置样式供草稿使用。已指定期刊时采用核实的样式。可用 `--csl journal.csl` 替代 `--style`，需本地可用的 [Pandoc 引文处理器](https://pandoc.org/MANUAL.html#citation-rendering)和独立 CSL 文件。输出为纯文本预览或字段填充，复核斜体、上标、脚注、排序和标点。遇到不支持的样式走原生排版。
- Markdown 或文本支持上述明确标记，TeX 支持常用 `\cite{a,b}`、`\citep`、`\citet` 等单行形式，保留命令并在副本中统一键。复杂宏、多文件、`\nocite` 和附录另查。TeX 正稿优先沿用原生 BibTeX 或 biblatex 和期刊样式。Word 只扫描主文档可见的 `[@key]`，不改动态域。纯数字、作者年份、脚注和已有文末表需另行建立映射，结合原稿逐项检查。

## 5　和模板一起使用

可用[示例字段稿](../assets/example/fields.json)和[对应阅读记录](../assets/example/field-claims.json)复现以下命令。用 [template.py](../scripts/template.py) 检查[目标模板](adapt.md)，把可定位的单段文字作成 JSON 字段稿。`references` 由程序生成。按最终模板字段顺序编号。字段稿中的 `at` 为字段名，改变位置后需核实再转移阅读记录。

```sh
python -B scripts/citations.py refs/library.json assets/example/fields.json --template assets/templates/article-zh.docx --out check-fields
python -B scripts/citations.py refs/library.json assets/example/fields.json --template assets/templates/article-zh.docx --evidence assets/example/field-claims.json --style numeric --strict --out submission
```

实际写稿时改为项目自己的文件。第一步后依据原文补全 `check-fields/evidence.json` 并另存为 `field-claims.json`。有明确示例文字的上传模板可加 `--samples samples.json`，包括文末表目标。成功后复核 `manuscript.docx` 或 `manuscript.tex`、`styled.json` 与 `fields-used.json` 标出的剩余字段。脚本填入的是静态文字，不能替代 Zotero 动态域、原生多级排版和最终校样。多段内容、数学式、复杂图文、脚注与原生引用域直接在副本中适配。

改投期刊时保留主稿和键，重做章节对应关系，按新顺序和新样式渲染，再逐项比对引用集合、未映射内容、摘要、图表、声明与匿名信息。需要增删正文时，再读受影响的文献。
