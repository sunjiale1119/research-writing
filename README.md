# Research Writing Skill

**给它一个研究题目、一张 CSV，或者一篇还没写完的论文。** 你可以让它从找文献、整理证据一直写到交稿，也可以只改一段摘要、核对一个数字，或检查一条引用是否真的支持原句。

[安装方法](#安装方法) · [升级已有安装](#升级已有安装) · [综述方法](#综述怎样从文献中得出判断) · [中文综述的学术表达](#中文综述的学术表达) · [RAG 同题实测](#rag-同题实测) · [使用流程](#使用流程) · [功能介绍](#功能介绍) · [设计理念](#设计理念) · [版本管理](#skill-生命周期管理)

**v0.13.1**　1 个主控 · 48 个子入口 · 6 条工作流 · 8 套模板 · 默认交付 Word 和 PDF

## 综述怎样从文献中得出判断

假设一篇研究发现，扩大检索范围后，更多问题能找到正确证据。另一篇却发现，模型的回答正确率没有提高。这两项结果矛盾吗？

要回答这个问题，先要弄清楚两篇论文分别测了什么。**第一篇看候选材料中有没有正确证据，第二篇看模型最后有没有答对。** 如果模型能读取的文本长度固定，新增证据可能在输入时就被截掉了。这个解释值得查证。要把它写成结论，还得有研究追踪同一道题的证据从检索到生成经历了什么。

这就是 v0.13.0 想改进的地方。读完一组论文后，先找出它们共同回答的问题，再决定怎样写进同一节。上面是写法示例，下面的 RAG 对照保留了实际测试版本。

| 你可以这样说 | 负责综合的子 Skill | 主要看什么 |
| --- | --- | --- |
| 把平台劳动者职业认同这个问题拆成一份综述提纲 | [46 综述问题与章节划分](skills/decompose-review-modules/SKILL.md) | 每节回答哪个子问题，同一项研究能在哪些地方提供不同的证据 |
| 这些研究用了访谈和问卷，比较它们各自能回答什么 | [47 综述中的研究方法比较](skills/compare-research-methods/SKILL.md) | 概念怎样测量，结论能推到哪一步 |
| 根据阅读卡整理检索增强生成的技术路线和分类框架 | [48 技术综述的分类与综合](skills/survey-synthesis-builder/SKILL.md) | 分类是否有证据依据，跨类方法和反例如何解释 |

按题写一篇叙述性综述时，主控先明确范围、检索和核实文献。12 号汇总证据后，根据主要任务选用上表中的一个入口，08 号再判断研究空白。中文全文仍由 02 号主笔。系统综述沿用 03 号的专门流程。

想看它做了哪些判断，可以打开写作项目中的 `synthesis.json`。文件记录分组依据、共同发现、相反证据或限制，以及可回查的出处。26 号再从正文中选取实际段落，对照该组研究复核。程序能检查文献键和记录是否对应，观点能否成立仍需结合原文判断。

设计参考了 Fernandez（2019）关于[批判性文献综述](https://doi.org/10.1016/j.ausmj.2019.05.001)的教程。[查看分组示例、交接格式与检查方法](references/critical-review.md) · [查看上游来源和许可](shared/ATTRIBUTION.md)

## 中文综述的学术表达

**引言第一段，让读者直接看到研究问题。** 以城市交通预测为例。开篇先问一位乘客该坐地铁还是公交车，读者很容易以为文章讨论出行选择。如果文章讨论的是路网预测，直接从观测条件谈起会清楚得多。

> 城市路网的交通状态通常由分布在部分路段的传感器记录。对于缺少直接观测的路段，交通预测模型需要利用相邻路段的流量变化估计其拥堵程度。

这是自拟的写法示例。实际稿件要有研究依据。真实研究问题可以用问句表达。研究本身以案例为对象时，在开头交代案例的出处及其与研究问题的关系。

**摘要让读者知道几项研究放在一起说明了什么。** 介绍不同的交通预测方法时，只列出三种模型的名称，读者很难看出它们的区别。说清各模型怎样表示路段之间的联系，以及车辆绕行时这种表示有什么局限，分类才有了意义。

| 读到哪里 | 新版重点检查什么 |
| --- | --- |
| 摘要 | 单独读能否理解研究问题和主要进展？关键结论是否漏掉了适用条件？ |
| 引言首段 | 只看这一段能说出研究对象和困难吗？删去开头的例子，论证会损失什么？ |
| 正文 | 能否看出一种方法解决了前人遇到的什么困难？段落有没有写成选文、分类和检查步骤的流水账？ |
| 结论 | 综合多项研究后能得出什么判断？哪些解释仍缺少证据？ |

文献篇数和检索方法有助于理解研究范围时，仍应交代清楚。系统综述、范围综述和有特定作者指南的稿件保留各自的报告要求。[查看综述写作规范](references/review-quality.md#中文期刊综述的写法)

新版也区分了几种编辑任务。给的是零散笔记，可以按论证需要重组。给的是已经写好的段落，保留准确、自然的句子。只说“这段看起来像在罗列文献”，先定位原句并说明理由。图题和表题单独处理，论文标题保持不变。相关编辑方法参考了 [Leey21 的写作提示词集](https://github.com/Leey21/awesome-ai-research-writing)，在包内独立实现。

**手头已有一篇综述，可以这样试。** 附上稿件，按需要选一句。

> $research-writing 我看不懂这篇综述的开头。请解释这句话的意思和举例的用意，先别改稿。

> $research-writing 只分析这篇综述摘要的语言，不改稿。请引用原句，说明哪些地方影响理解。

> $research-writing 为这篇中文综述重写摘要，正文不动。保留原有结论和必要的限定，逐项说明修改理由。

若要从题目写完整综述，可直接用[同题写作提示词](#想复现同题综述的流程)。[查看如何确认文体复核已执行](#如何确认文体复核已执行)

## RAG 同题实测

**以下代表页和数据来自 v0.12.12。** 它们记录了上次同题写作的结果。v0.13.1 用示例稿复测了首段定位、退修和复审，尚未重写同题全文。

我们选了谢婧希等的[《大语言模型检索增强生成算法综述》](https://www.juestc.uestc.edu.cn/article/doi/10.12178/1001-0548.2025187)作参照，要求新稿尽量接近原文的篇幅、覆盖面和图表密度。文献截止日取原文收稿日 **2025 年 9 月 22 日**。参考论文用于对照，写作依据另行检索。下面三页均来自新稿，点击可看原图。

| 第 3 页 · 算法分类 | 第 5 页 · 同一结果的两种解释 | 第 17 页 · 引用与答案覆盖 |
| :---: | :---: | :---: |
| [![第 3 页，按索引组织、检索决策、上下文组织和回答生成分类](docs/examples/rag-review/page-03.png)](docs/examples/rag-review/page-03.png) | [![第 5 页，检索深度与粒度的比较、公式及图 3](docs/examples/rag-review/page-05.png)](docs/examples/rag-review/page-05.png) | [![第 17 页，表 7 对照答案覆盖与引用质量](docs/examples/rag-review/page-17.png)](docs/examples/rag-review/page-17.png) |

| 比较项 | 谢婧希等的参考论文 | Research Writing 新稿 |
| --- | --- | --- |
| 篇幅 | 29 页，参考文献从第 20 页开始 | 29 页，参考文献从第 20 页开始 |
| 参考文献前可提取汉字 | 22,665 | 23,355（多约 3.0%） |
| 图表 / 参考文献 | 9 图、7 表 / 219 篇 | 9 图、7 表 / 202 篇 |
| 文章主线 | 按检索、生成、应用和评估梳理算法演进 | 追问检得的材料何时能帮助模型答对，并支持答案中的具体陈述 |
| 适合怎样读 | 查代表方法、下游应用和单个模型的内部结构 | 比较实验条件、核对分母，判断指标变化能支持什么结论 |

**最有意思的差别在第 5 页。** 新稿把 [Dense X Retrieval 的两张原表](https://aclanthology.org/2024.emnlp-main.845/)按实验配置配对。返回段落从 5 段增加到 20 段，60 组对照的检索命中率和答案精确匹配率都提高了。那些新答对的问题，都是因为第一次搜到了答案吗？

以 GTR 在 NQ 上的段落索引为例，命中率提高了 12.1 个百分点，答对比例提高了 6.3 个百分点。还有 26.5% 的问题，原先就检到了包含答案的段落，却没答对。即使假定原先命中的题仍命中、原先答对的题仍答对，且答对的题都已命中，**新增正确回答也可能全部来自原已命中组，或全部来自新增命中组**。两种分配都符合原表的平均分。要区分这两种解释，还得看同一道题前后的检索结果与回答。

![新稿图 3。相同的总分变化，既可以由原已命中组贡献，也可以由新增命中组贡献。橙色表示新增答对的部分。](docs/examples/rag-review/figure-03.png)

原文在应用广度和专门架构图上更丰富。新稿把更多篇幅用在了同一研究内的定量比较和反例上。两份 PDF 中的页眉、摘要、图表文字都可能影响计数，页数接近也不能说明学术质量相当。

**这轮怎么测的**　主控调度了 15 个包内子 Skill，中文主笔与模拟评审各跑了两轮。随后用独立 Python 环境和同一份稿源复测，18 个图形文件、Word 内部 30 个文件都一致，29 页 PDF 的文字和 110 dpi 渲染图逐页一致。这验证了给定输入下的调度与排版，没有重复从零写作，也没有经过独立外审。

[看完整对比、实际调度与修订过程](docs/examples/rag-review/README.md) · [下载对照数据](docs/examples/rag-review/depth.csv) · [复测记录](docs/examples/rag-review/results.json) · [离线核算](docs/examples/rag-review/README.md#离线核算)

## 安装方法

### 在 Codex 中安装

在对话框粘贴下面的提示词。根目录的 `SKILL.md` 是唯一主控入口，`skills/`、`workflows/`、`shared/`、`references/`、`scripts/` 和 `assets/` 由主控按需读取，不需要分别安装。

~~~text
请用 $skill-installer 从 GitHub 安装 sunjiale1119/research-writing。
源路径为仓库根目录（--path .），安装名为 research-writing。
只注册根目录中的主控 Skill，保留 skills/ 下的子 Skill 作为内部模块，不要逐个注册为顶层 Skill。
~~~

安装完成后重新开始一轮对话。推荐在第一次使用时输入 `$research-writing` 并写明研究题目或附上已有材料。之后也可以直接使用自然语言，主控会根据任务描述自动调度合适的子 Skill，不要求每次都写出 Skill 名称。

> $research-writing 只润色下面这段英文摘要。逐句列出原文、改写和理由，保留数字、缩写和引文。

<details>
<summary><strong>手动安装或下载 ZIP</strong></summary>

如果已经通过助手安装，跳过这一步。以下命令使用 Codex 的默认个人技能目录。自定义了 `CODEX_HOME` 时，改用其下的 `skills/research-writing`。

**Windows PowerShell**

~~~powershell
git clone https://github.com/sunjiale1119/research-writing.git "$HOME/.codex/skills/research-writing"
Set-Location "$HOME/.codex/skills/research-writing"
python scripts/dispatch.py check
~~~

已有 Git 安装可以用下面的命令完成首次升级。

~~~powershell
git -C "$HOME/.codex/skills/research-writing" pull --ff-only origin main
python "$HOME/.codex/skills/research-writing/scripts/dispatch.py" check
~~~

**macOS / Linux**

~~~bash
git clone https://github.com/sunjiale1119/research-writing.git "$HOME/.codex/skills/research-writing"
cd "$HOME/.codex/skills/research-writing"
python3 scripts/dispatch.py check
~~~

已有 Git 安装可以运行 `git -C "$HOME/.codex/skills/research-writing" pull --ff-only origin main`，再运行 `python3 "$HOME/.codex/skills/research-writing/scripts/dispatch.py" check`。

没有 Git 时可[下载 ZIP](https://github.com/sunjiale1119/research-writing/archive/refs/heads/main.zip)。解压后将包含 `SKILL.md` 的文件夹重命名为 `research-writing`，放入技能目录。最终路径应为 `research-writing/SKILL.md`，避免多嵌套一层。

`check` 显示 `"status": "ok"` 和 `"total_entries": 49` 表示包内文件与注册表校验通过。该命令不会测试外部数据库权限或绘图环境。

</details>

### 升级已有安装

打开实际使用的 research-writing 安装目录。电脑上同时有全局版和项目版时，先让助手给出本次加载的 `SKILL.md` 路径，确认要更新哪一份。

~~~bash
python scripts/dispatch.py check
python scripts/dispatch.py self-update check --force
~~~

第一条显示本地版本，第二条立即查询可用版本。看到 `available` 后，可以用下面两条命令更新并核对结果。旧版没有 `self-update` 命令时，使用上面的 Git 升级方式或重新下载安装包。

~~~bash
python scripts/dispatch.py self-update update --force
python scripts/dispatch.py check
~~~

本次发布的 `version` 为 `0.13.1`，正常校验会显示 `status` 为 `ok`、`lifecycle.healthy` 为 `48`。只打开对话或读取说明不会触发更新。复测时建议用新的写作项目，避免沿用旧版交接记录。[查看自动更新、锁定与回滚说明](#主-skill-自动更新)

### 只在一个项目内使用

默认安装会写入个人技能目录，所有项目都能看到它。如果只希望在单个项目使用，请把 Skill 安装到项目目录下的 `.agents/skills/research-writing`，不要写入 `$HOME/.codex/skills`。

**推荐安装提示词**

~~~text
请用 $skill-installer 从 GitHub 安装 sunjiale1119/research-writing。
只在当前项目内安装，目标目录为 .agents/skills/research-writing。
不要写入用户全局技能目录，也不要修改其他项目的 Skill。
只注册根目录中的 research-writing 主控 Skill，保留 skills/ 下的子 Skill 作为内部模块。
安装后运行 scripts/dispatch.py check，并返回完整校验结果。
~~~

**Windows PowerShell**

~~~powershell
$project = "D:\projects\medicare-review"
$skillRoot = Join-Path $project ".agents\skills"
New-Item -ItemType Directory -Force $skillRoot | Out-Null
python "$HOME\.codex\skills\.system\skill-installer\scripts\install-skill-from-github.py" `
  --repo sunjiale1119/research-writing --path . --dest $skillRoot --name research-writing
python "$skillRoot\research-writing\scripts\dispatch.py" check
~~~

项目级 Skill 的自动更新状态保存在该项目副本自己的 `.lifecycle/` 中。论文、数据和输出文件建议放在项目根目录的 `manuscript/`、`data/` 和 `outputs/` 中，不要放进 `.agents/skills/research-writing`。如果宿主只扫描全局技能目录，使用时显式加载项目内的 `.agents/skills/research-writing/SKILL.md`，或从设置中启用项目级 Skill 扫描。

### 按需启用统计与绘图

日常写作由读取 `SKILL.md` 的 AI 助手完成。基础读表、描述统计和调度检查使用 Python 3.10+ 标准库。需要高级统计、科研图或带图表的 Word 时，在技能根目录用独立的 **Python 3.12** 环境运行下面的命令，并让助手使用同一环境。

~~~bash
python -m pip install -r scripts/requirements-analysis.txt
python scripts/dispatch.py check
~~~

中文绘图需要微软雅黑、苹方或 Noto Sans CJK SC 等字体。抽取 PDF 文本另需 `pypdf`，使用自定义 CSL 引文样式需 Pandoc。详见[依赖清单](scripts/requirements-analysis.txt)和[本地命令](shared/commands.md)。

## 使用流程

### 只有题目

> $research-writing 以城市热岛与夜间用电为题写一篇中文论文。说明哪些结论有数据支持，哪些还需要验证。

助手先明确问题，再检索和阅读允许使用的材料。证据齐备后，主笔写出初稿。模拟审稿提出必须修改的问题时，调度器将任务退回主笔，保留初稿，逐条复审新版。没有可核查的测量表时，流程会跳过依赖数据的计算与作图。你也可以直接说“只写提纲”“不联网”或“跳过模拟审稿”。

### 论文展开程度

用户没有指定字数、页数或精简要求时，完整论文默认采用适度展开模式。主控会补足概念框架、证据比较、限制和结论边界，不把论文压缩成摘要式短稿。用户明确要求深入或长稿时，才进一步增加分类比较、反例分析和有证据支持的实践建议。没有证据的地方会保留待核项，不用重复背景或虚构材料填充篇幅。[展开规范](references/expansion.md)

### 完整论文默认带图

完整论文、综述、调研报告和数据论文默认至少有一幅有来源的图，并配套图注。手里有实验数据时优先画数据图。只有文献和理论材料时，主控会改用概念框架、证据地图、时间线或流程图，不会为了凑图编造数字。用户明确要求纯文字、期刊模板禁止图表，或者这次只交摘要和局部段落时，才会记录为例外。

### 想复现同题综述的流程

附上你有权使用的参考论文，说明哪些方面需要对照。下面是按本次实际需求整理的提示词，可直接替换题名和截止日期。

> $research-writing 请以《大语言模型检索增强生成算法综述》为题，面向计算机领域研究者写一篇中文叙述性综述。参考所附样文的篇幅、覆盖面和图表密度，样文只用于对照。公开检索截至 2025 年 9 月 22 日的中英文研究，优先选正式版本，单独标注预印本。对有可比数据的研究复算主要差异，附统计核查。只用 Research Writing 和包内子 Skill，交付 Word、PDF 和单独的对比报告，列出实际用到的 Skill。

包内的 `review profile` 读取样文，`review prose` 定位中文综述里的流程化表述和连续逐篇罗列，`review figures` 生成 SVG 与 PNG，`review compose` 排成双栏 Word，`review compare` 对照两份 PDF 并检查图表与附注的位置。阅读、写作和判断由宿主模型负责。中文综述导出依赖用 `python -m pip install -r scripts/requirements-review.txt` 安装。还需要可用的字体和文档渲染器。[独立成稿说明与输入示例](references/review-production.md)

### 完整稿默认交付 Word + PDF

在没有指定格式时，完整论文、综述、调研报告和实验数据论文默认同时生成三个关联文件：可编辑的 `manuscript.docx`、固定版式的 `manuscript.pdf`，以及保留证据键和引用关联的 `manuscript.md`。Word 用于继续编辑、核查和分享，PDF 用于阅读、打印和留档。

两份成品从同一份最终主稿生成。先完成正文和图表、核查引用，再生成 Word 并渲染为 PDF，最后逐页复查。`scripts/render_pdf.py` 默认使用 LibreOffice，Windows 上装有 Word 的用户可对可信稿件加 `--word`。

```bash
python scripts/render_pdf.py manuscript.docx --output manuscript.pdf
```

命令会检查 Word 文件、渲染器、PDF 文件头和 SHA-256。已有 PDF 需要加 `--force` 才能覆盖。当前环境没有可用渲染器时，交付状态会保留为待渲染，并说明错误，不会把只有 Word 的结果标成双格式完成。用户明确要求 Markdown-only、LaTeX-only、只交模板或只交局部内容时，按指定格式执行。

### 调研报告与文献综述

如果你只说“帮我做一个知识图谱综述”，主控不会直接猜。它会先问你想研究哪个方向、写成什么类型、做到什么深度、看哪些年份和资料，以及最后给谁使用。你回答清楚后，它才开始检索和写作。[任务简报](references/research-brief.md) · [调研报告流程](workflows/research-report.md)

### 如何确认文体复核已执行

按题写中文叙述性综述时，02 负责主稿，在交稿前按 22 的指引复读摘要和正文。若使用清单里 22 标为“已读取”，只能确认加载了指引。要看实际修改，可查看 `style-review.md` 或相应的修改记录。

启用模拟评审时，41 会在 `review.json` 的 `findings` 中分别检查识别到的中文摘要（`abstract`）、引言首段（`opening`）和后文（`prose`）。引言意见要引用本版首句。只有第二段的意见不能通过首段复核。对于开篇情景设问或摘要里接连出现的实验读数，作者要么退修，要么在稿件中指出保留依据。需要修改时退回 02，改后再审。模拟评审属于作者自检。[查看退修规则](references/depth.md#中文叙述性综述的文体复核)

<details>
<summary>只想在本地找出可能写成工作汇报的句子</summary>

在 Skill 根目录运行下列命令，把路径换成自己的 UTF-8 Markdown 或纯文本稿件。

~~~bash
python scripts/dispatch.py review prose ../paper/manuscript.md
~~~

命令只读原稿，返回行号、代表性原句和复读提示。`needs-inspection` 表示有值得复读的句子，`no-patterns` 表示未匹配到已知句式。两种结果都需要结合上下文判断，工具不会自动给论文打分。

</details>

### 最后会告诉你用了哪些 Skill

每次交付论文、报告或核查结果时，回复末尾都会附上 **Skill 使用清单**。清单会把主控、实际完成的子 Skill、只列入计划但没有执行的 Skill，以及因条件不满足而跳过的 Skill 分开写清楚。这样你能看到这次真正用到了哪些入口，不会把一份候选计划误当成执行记录。

### 已有实验数据

假设你只有一张实验表，想知道不同张力下两类羊毛的断经次数是否有差异。附上 [warpbreaks.csv](https://vincentarelbundock.github.io/Rdatasets/csv/datasets/warpbreaks.csv)，可以直接这样说。

> $research-writing 比较不同 tension 下 A、B 两类 wool 的 breaks，按 A 减 B 报告差值。先核对缺失和重复，画出全部观测点。请查阅公开数据说明，写一篇带图表的中文论文工作稿。独立性无法确认时，把推断结果标为探索性分析。

| 步骤 | 助手做什么 | 你能检查什么 |
| --- | --- | --- |
| 1. 读表 | 识别结局、组别、分层和观察单位，检查缺失与重复 | 哪些记录被纳入，分母是多少 |
| 2. 确定问题 | 明确比较方向和统计假设，列出缺失的设计信息 | 是按行、受试者、织机还是批次比较 |
| 3. 计算与绘图 | 读取完整数据，计算组间差、区间和模型结果，生成图注 | 分组表、图源数据、PNG 和 SVG |
| 4. 写作 | 先写有数据依据的方法与结果，再根据研究记录和文献补写引言、讨论与摘要 | 只有数据时的结果稿，或资料补齐后的论文工作稿 |
| 5. 复核 | 对照原表、正文、图表和文献，检查方向、单位、引文及未确认事项 | 可编辑的 Word、执行记录和待核清单 |

**只想完成其中一步，也可以直接说。** 下列任务对应不同的实际调度结果。

| 你的要求 | 本次选用的入口 |
| --- | --- |
| 把下面的零散笔记整理成一段中文论文正文 | 22 中文段落起草，按问题组织笔记 |
| 给表 2 写个英文标题 | 20 图表题名，保留文章标题 |
| 这篇综述的摘要不够学术 | 22 中文学术表达诊断，保留原稿 |
| 为这篇中文综述重写摘要，正文不动 | 14 标题与摘要，只处理摘要 |
| 只润色英文摘要，逐句列出修改理由 | 24 英文学术编辑，附修改对照 |
| 只写图注，不要改正文 | 20 图注撰写 |
| 帮我检查这段话是否有原文支持 | 31 论断与原文支持 |
| 整理审稿意见，先分类，等我确认再改文章 | 42 审稿意见分类，主稿保持只读 |

## 功能介绍

| 从手里的材料出发 | 主要功能 | 可以拿到的成果 |
| --- | --- | --- |
| [一个题目](references/depth.md) | 构建可检验的问题，对照相关研究，评估反例，模拟退修 | 论文工作稿、证据矩阵、修改对照与核查记录 |
| [实验表](workflows/data-paper.md) | 读取 CSV、TSV、XLSX，分组统计、建模、绘图 | 图文结果稿、统计底表、可复核的图源 |
| [研究记录和论文初稿](workflows/full-paper.md) | 梳理研究问题、贡献和章节结构，撰写全文或指定章节，润色与中译英 | 实证论文、章节草稿、术语及修改对照 |
| [主题、论文全文或文献库](workflows/review-paper.md) | 制定检索策略，精读原文，整理跨研究证据、分歧与研究空白 | 阅读记录、证据矩阵、叙述性或系统综述工作稿 |
| [目标期刊和模板](workflows/submission.md) | 核对作者指南、摘要、图表、引文、匿名要求与声明 | 投稿或换刊副本、附信和材料清单 |
| [审稿意见与修订稿](workflows/revision.md) | 区分已完成和拟修改事项，核对意见、回复和修改位置 | 分类表、逐条回复、返修核对清单 |

**按研究问题选择统计方法。** 二分类结局可估计比例差、置信区间和 Logistic 回归优势比。两因素均值比较可检查交互作用，使用 HC3 做稳健性分析，再对分层 Welch 检验做 Holm 校正。需要了解分布时，可以只画原始点和均值，不做推断。

**参考文献贯穿写作和核查。** 支持 BibTeX、RIS、CSL JSON 和 EndNote Tagged 题录导入、去重与转换。核查时分别确认题录版本、原文对论断的支持程度，以及期刊要求的显示格式。只有题录时，原文支持程度保留为待核。[引文与证据规范](references/citations.md)

**模板可以后选。** [8 套内置模板](assets/templates)覆盖原创研究与综述、中文与英文、Word 与 LaTeX 的全部组合。也可以上传期刊 Word 模板、LaTeX 工程、作者指南或 CSL 文件。复杂 Word 动态域和多文件 LaTeX 工程需在原生工具中复核。[期刊适配说明](references/adapt.md)

## Skill 生命周期管理

每个收录入口都有来源 Commit、入口指纹、文件指纹和许可证记录。运行下面的命令可以检查当前包和全部子 Skill。

~~~bash
python scripts/dispatch.py check
python scripts/dispatch.py lifecycle health
python scripts/dispatch.py lifecycle status
~~~

发现入口异常时，可以先停用它。主控在下一次 `plan` 中会从预先登记的兼容入口中选择备用 Skill，并在计划的 `failover` 字段记录原因。

~~~bash
python scripts/dispatch.py lifecycle fail --skill 32 --reason "统计入口暂不可用"
python scripts/dispatch.py plan --task "检查论文的统计分析"
python scripts/dispatch.py lifecycle recover --skill 32
~~~

更新命令支持上游 GitHub 仓库，也支持本地镜像。更新前会创建快照，更新后重新执行包检查。更新失败会自动恢复快照。

~~~bash
python scripts/dispatch.py lifecycle update --skill 32 --dry-run
python scripts/dispatch.py lifecycle update --skill 32
python scripts/dispatch.py lifecycle rollback
~~~

生命周期状态保存在被忽略的 `.lifecycle/` 目录中，不会进入论文项目或 Git 提交。[完整说明](references/lifecycle.md)

### 主 Skill 自动更新

使用 `plan`、`progress`、`inspect`、`accept` 或 `run` 时，主控会在检查间隔到期后检查 GitHub 的稳定版本。候选包会先通过完整校验，再创建本地快照并安全替换。更新失败会恢复旧版本，网络暂时不可用时继续使用当前版本。

从 v0.12.4 开始，这次预检会直接写进命令输出的 `self_update` 字段。你可以看到当前版本、检查状态、检查时间和原因，不需要猜测它是否运行过。`current` 表示已检查且已是最新，`checked-recently` 表示沿用检查间隔内的结果，`pinned-project` 表示进行中的项目暂时锁定版本，`unavailable` 表示网络或远端检查暂时不可用。

自动更新能力从 v0.12.0 开始提供。已经安装 v0.11.1 或更早版本的用户，需要先手动更新一次，之后才会进入自动检查流程。

~~~bash
python scripts/dispatch.py self-update status
python scripts/dispatch.py self-update disable
python scripts/dispatch.py self-update enable
python scripts/dispatch.py self-update check --force
python scripts/dispatch.py self-update update --force
python scripts/dispatch.py self-update rollback
~~~

自动更新状态只保存在安装目录的 `.lifecycle/` 中。论文项目放在 Skill 包外部，不会被更新过程覆盖。这个机制不是后台常驻服务，只有执行上述命令或运行五个支持预检的操作时才会检查。

### 综述质量增强

**v0.13.1　单独复核引言首段。** 中文叙述性综述增加引言首句定位，复查开篇情景设问、摘要中的目录枚举和多组实验读数。只问“这句话是什么意思”时，先解释含义和段落作用，保留原稿。[查看示例和复核方法](#中文综述的学术表达)

**v0.13.0　按问题组织综述。** 增加 46、47、48 三个专业入口。按题撰写叙述性综述时，核对主题判断、原文定位、研究版本和正文引文。只写一段或只拟图表题名时按指定范围处理。[查看示例](#综述怎样从文献中得出判断)

**v0.12.13　中文综述文体复核。** 新增摘要独读、正文复读和带原句的模拟评审。只提出语言问题时先做只读诊断。[用现有稿件试一试](#中文综述的学术表达)

**v0.12.12　把主要发现说清楚。** 摘要和结论先回答研究问题，保留会改变答案的反例和条件。提供参考论文时，可分别比较正文长度、主题覆盖、图表密度和引用依据。分类图、机制图与数值图按用途设计。检索中英文文献时，正文仍按指定语言写作。

**v0.12.11　从一个值得解释的现象写起。** 例如，两篇研究都说扩大检索范围有益，一篇统计检出的相关段落，另一篇检查最终答案的正确性。综述要解释这两种结果之间还缺哪些证据，以及什么样的比较能补上它们。只把两个数字放进同一张表，读者仍然无法判断检索改进对回答有多大帮助。

直接说“请综述近五年检索增强生成中检索范围对答案可靠性的影响，面向计算机方向研究生，中文约 8000 字，允许公开检索，优先同行评议文献，写成叙述性综述”即可。无需上传范文，也不用另贴长提示词。[期刊综述写作提示词](references/review-quality.md) 已纳入默认流程。可以另给行文参照，只有明确指定为研究来源时，才把它作为证据核查。

起稿前比较研究条件和结论，起稿后复读全文主线，最后复核引文和图表。内部清单单独保存。默认中文综述用黑体 18 磅题名、楷体 9 磅摘要、宋体 10.5 磅正文和可编辑三线表，图表就近放在首次引用处，按需保留图中的信息性配色。期刊另有规定时按模板排版。

**v0.12.9 默认双格式交付**　完整论文、综述、调研报告和数据论文在没有格式限定时，同时生成可编辑 Word、固定版式 PDF 和可复核 Markdown 源稿。新增 `scripts/render_pdf.py`，从最终 Word 渲染同名 PDF，并检查文件结构、PDF 完整性和 SHA-256。没有可用渲染器时会明确标记待渲染，不会把只有 Word 的稿件说成双格式完成。

**v0.12.10 主线与学术表达增强**　完整稿件在正文前先形成 `argument-map`，明确中心问题、中心判断、子主张、证据、竞争解释和章节承接。初稿后执行逻辑核查，再执行学术表达检查。中文叙述性综述由 02 统筹内容，22 负责正式书面语、术语稳定和跨章节连贯性检查。

## 设计理念

**保留完整写作方法，按任务选择合适的入口。** 项目从 25 个上游仓库收录专业技能。适合独立完成整篇论文的流程保留为主笔，擅长图注、核查或返修的技能按需加入。一份正文由一位主笔统筹，减少多套写作规则反复改动同一段的情况。

以织机断经的 CSV 实测为例，当时的主控从 45 个子入口中选出 7 个。换成“只写图注”时，只用其中的 20 号。

| 环节 | 由谁负责 | 交接内容 |
| --- | --- | --- |
| 界定问题 | 06 研究问题界定 | 结局、比较方向、观察单位和缺失条件 |
| 计算 | 本地 `run data` | 分组统计、模型估计和假设 |
| 制图与图注 | 21 科研绘图、20 图注撰写 | 图源数据、原图、区间含义和样本量 |
| 组织全文 | 01 通用实证论文 | 按分析结果和文献依据写出一个主稿 |
| 分项核查 | 26 篇章结构、32 数字与统计、31 论断与原文 | 检查结构、统计解释与原文支持，保留未解决的问题 |

[主控](SKILL.md)根据材料、任务范围和禁止事项查找[注册表](registry.yaml)。其中 27 个为首选入口、20 个按条件启用、1 个为共享依赖。`plan` 返回候选步骤，`executed: false` 表示尚未执行。按题撰写全文时，`progress` 逐步检查交接文件、退修意见和当前稿版本。助手负责理解材料和写作，本地脚本执行可重复的计算、制图与装配。

每次分析会生成 `analysis_id`，绑定数据版本、选列、比较方向和模型参数。更换数据后，脚本会拦截与本轮分析不匹配的旧文稿。手写的研究背景、因果解释和参考文献仍要回到原始证据核对。[完整技能索引](shared/index.md) · [调度规则](shared/routing.md) · [统计与组稿手册](references/analysis.md)

## 其他实测

<details>
<summary><strong>WorkBuddy 实测 · 知识图谱深度研究与文献综述</strong></summary>


这次我们没有给它现成提纲，也没有指定某个子 Skill。WorkBuddy 使用 **DeepSeekV4.1-Flash-1214**，最初只收到一句话。

> 帮我做一个关于知识图谱的主题的深度研究/文献综述。

它先停下来询问研究方向、稿型、深度与篇幅、时间范围、来源范围、目标读者和输出格式。信息补齐后，才开始检索、整理证据和写作，实际执行顺序如下。

`06 → 10 → 27 → 30 → 11 → 12 → 08 → 07 → 22 → 41 → 26 → 31`

| 项目 | 本次结果 |
| --- | --- |
| 研究题目 | 知识图谱在科技情报场景中的研究与应用：2023—2026 年文献综述 |
| 论文规模 | 18 页，正文约 9,700 汉字，表内文字另计 |
| 论证主线 | 情报工作转向态势感知、技术识别和知识服务，进一步检验图谱与大模型的互补边界 |
| 文章结构 | 摘要、引言、概念框架、文献范围、五类情报环节、反例检验、研究地图、研究空白、结论和参考文献 |
| 图表 | 2 幅图和 3 张表，包含情报链条分析框架、研究地图和证据结构表 |
| 文献库 | 53 条题录，41 条取得全文，17 条题录信息完成勘误 |
| 参考文献 | 41 条被引文献，按出现顺序编号，采用 GB/T 7714 风格 |
| 文件交付 | `manuscript.docx`、`manuscript-preview.pdf`、`manuscript.md`，以及审查记录 JSON 文件 |

跑完以后，我们又检查了它有没有把证据、引用和修改过程交代清楚。其中有几处值得留意。

- 6 条模拟评审意见覆盖方法、证据和结论边界，4 条已处理，2 条保留为作者明确说明的限制。
- 结构诊断发现 1 条 major 和 3 条 minor，均有位置锚点，没有阻塞问题。
- 72 条论断均标记为 VERIFIED，并绑定 41 份 PDF 或 HTML 的原文快照和 SHA-256 校验值。
- 78+1 处文献关联均标记为直接支持，没有未解析引用、疑似缺引或孤立证据。

这次测试也保留了两条下一版修订项，没有把它们藏起来。第 9.1 节应把“41 条全文证据”改为“53 条库内文献，其中 41 条为全文”。表 1 的六行主题与第 2.1 节五个情报环节并非完全一一对应，需要补充表注说明交叉主题关系。上述文件属于 WorkBuddy 本地测试产物，未复制进本仓库。

</details>

## 数据与来源

本地脚本直接读表。外部检索需要相应权限，联网前应确认允许使用的资料范围。本次同题实测只公开了新稿代表页、图表和复测数据，未上传新稿全文或参考论文原页。个人论文、未发表数据和原文快照请保存在仓库外。工作稿中的署名、资助、伦理和利益冲突声明由作者确认。

子技能保留上游署名与授权信息，各组件分别适用其许可条款。[来源与署名](shared/ATTRIBUTION.md) · [上游版本记录](shared/sources.lock.json) · [逐文件校验清单](shared/files.json)
