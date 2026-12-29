# Research Writing Skill

**给一个研究题目，查文献、做分析、写出带图表的论文工作稿。** 也可以从 CSV、论文初稿或审稿意见开始，只完成你指定的部分。

[安装方法](#安装方法) · [使用流程](#使用流程) · [功能介绍](#功能介绍) · [设计理念](#设计理念) · [生命周期管理](#skill-生命周期管理) · [按题写作实测](#一句话成稿实测) · [两组 CSV 实测](#实际测试效果)

**v0.12.0**　1 个主控 · 45 个子入口 · 6 条工作流 · 8 套模板 · 自动更新与安全回滚 · 适度展开成稿

## 一句话成稿实测

本次只给主控一句话，没有上传数据、文献或提纲，也没有指定子 Skill。

> 你以大模型科学能力评测这个为题写一篇论文，用那个skill

主控从题目开始安排检索。助手把选题收窄到一个可检验的问题，**用一半任务为每个模型挑选执行框架，能否提高另一半任务的通过率？** 找到公开逐题成绩后，流程启用了统计核查、绘图和图注步骤。

<p align="center"><a href="docs/examples/science/paper.pdf"><img src="docs/examples/science/page-1.png" width="24%" alt="第 1 页，研究问题与摘要"></a> <a href="docs/examples/science/paper.pdf"><img src="docs/examples/science/page-3.png" width="24%" alt="第 3 页，组合计数与留出期望的推导"></a> <a href="docs/examples/science/paper.pdf"><img src="docs/examples/science/page-5.png" width="24%" alt="第 5 页，试做与留出成绩及反例"></a> <a href="docs/examples/science/paper.pdf"><img src="docs/examples/science/page-8.png" width="24%" alt="第 8 页，补充对照、模拟分布与限制"></a></p>

**[阅读 10 页论文](docs/examples/science/paper.pdf)** · [下载 Word](docs/examples/science/paper.docx) · [在线读全文](docs/examples/science/paper.md) · [两版对比报告](docs/examples/science/comparison.pdf) · [数据和复算方法](docs/examples/science/README.md)

| 这次实际完成了什么 | 可核对的记录 |
| --- | --- |
| 15 个不同子 Skill，17 次交接 | [完整调用顺序](docs/examples/science/run.json)含主笔重写和模拟复审 |
| 1,440 个逐题配对，3 图、5 表 | [计算复现 19 × 45，科学编程 9 × 65](docs/examples/science/data/pairs.csv) |
| 1 轮退修，5 条意见 | [逐条对照原句和改稿](docs/examples/science/review/README.md) |
| 12 条参考文献，13 处引用，95 条核查记录 | [文献库](docs/examples/science/references.bib) · [引文定位](docs/examples/science/review/citations.json) · [论断核查表](docs/examples/science/review/claims.csv) |

### 退修改变了什么

初稿把看完整套题后才知道的较优框架当作参照。模拟审稿追问，研究者在做剩余任务之前，怎么知道该选哪个框架？主笔补做了一个公平的比较。两种方法都只能看试做成绩，一种为每个模型配置分别选框架，另一种把所有配置的成绩加起来，统一选一套。

**这次补做的比较显示，换一批配置，结论会反转。** 在计算复现任务中，沿用上次论文的 7 个配置，分别选择平均高出 **1.94 个百分点**。扩大到全部 19 个配置，反而低了 **1.83 个百分点**。[查看六组精确对照](docs/examples/science/data/comparison.csv)

<details>
<summary><strong>查看 v0.10 的五项改动和本次调度顺序</strong></summary>

| 写作环节 | 这次怎么做 |
| --- | --- |
| 06 深化问题 | 写下两种竞争解释，以及什么结果会削弱各自的判断。[研究问题](docs/examples/science/question.json) |
| 08 定位文献空白 | 在 09、27、30、11、12 完成检索、整理、核验和阅读后，对照三项相关工作，区分恢复榜单排名与预测余下任务的胜者。[研究设计](docs/examples/science/gap.json) |
| 07 检验稳健性 | 改变校准题量、平局处理和模型样本，逐一删除题目或配置。[统计复核](docs/examples/science/review/statistics.json) |
| 07 评估贡献 | 结合反例缩小主张，限定到已观测的任务和模型。由 21 制图、20 写图注、01 统稿。[贡献与边界](docs/examples/science/contribution.json) |
| 41 模拟审稿 | 41 退回 01 改稿，41 复审通过后，26 查结构、32 查统计、31 查论断与引文。 |

[研究深度与交接要求](references/depth.md) · [按题写作命令](shared/commands.md#按题写作)

</details>

本次复用了已知的 [CORE-Bench Hard](https://hal.cs.princeton.edu/corebench_hard) 和 [SciCode](https://hal.cs.princeton.edu/scicode) 公开基准，重新取数并做探索性分析，未重新运行参评模型。助手了解旧稿，也承担了本次写作与模拟审稿。结果仅展示一次实际运行，尚未经独立同行评审。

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

`check` 显示 `"status": "ok"` 和 `"total_entries": 46` 表示包内文件与注册表校验通过。该命令不会测试外部数据库权限或绘图环境。

</details>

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

助手先明确问题，再检索和阅读允许使用的材料。证据齐备后，主笔写出初稿。模拟审稿提出必须修改的问题时，调度器将任务退回主笔，保留初稿，逐条复审新版。没有可核查的测量表时，流程会跳过依赖数据的计算与作图。也可以明确要求“只写提纲”“不联网”或“跳过模拟审稿”。[一次实际交接](docs/examples/science/run.json)

### 论文展开程度

用户没有指定字数、页数或精简要求时，完整论文默认采用适度展开模式。主控会补足概念框架、证据比较、限制和结论边界，不把论文压缩成摘要式短稿。用户明确要求深入或长稿时，才进一步增加分类比较、反例分析和有证据支持的实践建议。没有证据的地方会保留待核项，不用重复背景或虚构材料填充篇幅。[展开规范](references/expansion.md)

### 调研报告与文献综述

宽泛主题会先进入任务简报阶段。主控会询问研究方向、综述或报告类型、深度与篇幅、文献时间范围、数据库和来源限制、目标读者及输出格式。回答完成后才开始检索和写作。[任务简报](references/research-brief.md) · [调研报告流程](workflows/research-report.md)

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

**参考文献贯穿五条流程。** 支持 BibTeX、RIS、CSL JSON 和 EndNote Tagged 题录导入、去重与转换。核查时分别确认题录版本、原文对论断的支持程度，以及期刊要求的显示格式。只有题录时，原文支持程度保留为待核。[引文与证据规范](references/citations.md)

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

自动更新能力从 v0.12.0 开始提供。已经安装 v0.11.1 或更早版本的用户，需要先手动更新一次，之后才会进入自动检查流程。

~~~bash
python scripts/dispatch.py self-update status
python scripts/dispatch.py self-update disable
python scripts/dispatch.py self-update enable
python scripts/dispatch.py self-update check --force
python scripts/dispatch.py self-update rollback
~~~

自动更新状态只保存在安装目录的 `.lifecycle/` 中。论文项目放在 Skill 包外部，不会被更新过程覆盖。

## 设计理念

**保留完整写作方法，按任务选择合适的入口。** 项目从 25 个上游仓库收录专业技能。适合独立完成整篇论文的流程保留为主笔，擅长图注、核查或返修的技能按需加入。一份正文由一位主笔统筹，减少多套写作规则反复改动同一段的情况。

以织机断经的 CSV 实测为例，主控从 45 个子入口中选出 7 个。换成“只写图注”时，只用其中的 20 号。

| 环节 | 由谁负责 | 交接内容 |
| --- | --- | --- |
| 界定问题 | 06 研究问题界定 | 结局、比较方向、观察单位和缺失条件 |
| 计算 | 本地 `run data` | 分组统计、模型估计和假设 |
| 制图与图注 | 21 科研绘图、20 图注撰写 | 图源数据、原图、区间含义和样本量 |
| 组织全文 | 01 通用实证论文 | 按分析结果和文献依据写出一个主稿 |
| 分项核查 | 26 篇章结构、32 数字与统计、31 论断与原文 | 检查结构、统计解释与原文支持，保留未解决的问题 |

[主控](SKILL.md)根据材料、任务范围和禁止事项查找[注册表](registry.yaml)。其中 27 个为首选入口、17 个按条件启用、1 个为共享依赖。`plan` 返回候选步骤，`executed: false` 表示尚未执行。按题撰写全文时，`progress` 逐步检查交接文件、退修意见和当前稿版本。助手负责理解材料和写作，本地脚本执行可重复的计算、制图与装配。

每次分析会生成 `analysis_id`，绑定数据版本、选列、比较方向和模型参数。更换数据后，脚本会拦截与本轮分析不匹配的旧文稿。手写的研究背景、因果解释和参考文献仍要回到原始证据核对。[完整技能索引](shared/index.md) · [调度规则](shared/routing.md) · [统计与组稿手册](references/analysis.md)

## 实际测试效果

<p align="center"><a href="docs/examples/weaving/paper.pdf"><img src="docs/examples/weaving/page-1.png" width="24%" alt="论文第 1 页，摘要、引言、数据与方法"></a> <a href="docs/examples/weaving/paper.pdf"><img src="docs/examples/weaving/page-2.png" width="24%" alt="论文第 2 页，分组统计表和 54 个原始观测点"></a> <a href="docs/examples/weaving/paper.pdf"><img src="docs/examples/weaving/page-3.png" width="24%" alt="论文第 3 页，交互检验、分层比较和置信区间图"></a> <a href="docs/examples/weaving/paper.pdf"><img src="docs/examples/weaving/page-4.png" width="24%" alt="论文第 4 页，讨论、结论、声明及参考文献"></a></p>

上图为 54 条织机记录的实测稿。对比[只提供 CSV 的两页结果稿](docs/examples/weaving/results.pdf)与[补查资料后的四页论文](docs/examples/weaving/paper.pdf)，可以看到哪些内容来自计算，哪些需要研究背景和文献支持。

除[按题写作实测](#一句话成稿实测)外，下面两组公开数据各跑两次。第一次只给 CSV 和分析参数，第二次补查字段定义、实验背景和方法文献。两篇完整工作稿各有 **2 张科研图、2 张可编辑表格**，并包含摘要、引言、方法、结果、讨论、结论和参考文献。

| 案例 | 只给 CSV | 补查资料后 | 可检查的写作输入 |
| --- | --- | --- | --- |
| 劳动经济学 · 4,870 份虚构简历 | [两页结果稿](docs/examples/resumes/results.pdf) | [四页论文](docs/examples/resumes/paper.pdf) | [字段标签](docs/examples/resumes/labels.json) · [文稿与数值引用](docs/examples/resumes/paper.json) |
| 纺织工程 · 54 条织机记录 | [两页结果稿](docs/examples/weaving/results.pdf) | [四页论文](docs/examples/weaving/paper.pdf) | [字段标签](docs/examples/weaving/labels.json) · [文稿与数值引用](docs/examples/weaving/paper.json) |

### 案例一 · 如何处理复算值与原论文不一致的情况？

按[数据字典](https://cran.r-project.org/web/packages/AER/refman/AER.html#topic+ResumeNames)，两组姓名传递不同的族裔信号，观察结局为雇主回电。两组各有 2,435 份简历，分别收到 235 次和 157 次回电。回电率为 **9.65% 和 6.45%，相差 3.20 个百分点**。

<img src="docs/examples/resumes/callback-rates.png" width="720" alt="分组回电率及 Wilson 95% 置信区间。波士顿为 11.63% 与 7.76%，芝加哥为 8.06% 与 5.40%。">

单看波士顿，按原始计数计算，`(126 − 84) / 1,083 × 100` 得 **3.88 个百分点**。[原论文表 1](https://jenni.uchicago.edu/econ341/readings/Bertrand_Mullainathan_2004_AER_v94_n4.pdf#page=7)的差值栏列出 **4.05**。工作稿保留两个数字和计算依据，注明原因待核。由于同一招聘广告可能对应多份简历，公开表又缺少广告编号，图示区间未按广告聚类校正。

### 案例二 · 整体交互能说明某一档材料更好吗？

[织机数据](https://stat.ethz.ch/R-manual/R-devel/library/datasets/html/warpbreaks.html)包含两类羊毛和三档张力，每个组合 9 条记录。按 A 类减 B 类计算，低、中、高张力的平均断经次数分别相差 **16.33、−4.78、5.78 次**。

<img src="docs/examples/weaving/mean-differences.png" width="720" alt="低、中、高张力下 A 类减 B 类的均值差和逐档 Welch 95% 区间，低张力的未校正区间不跨零。">

整体交互检验 p = 0.0210，采用 HC3 稳健协方差后 p = 0.0423。图中显示的是未经多重校正的逐档区间。三个档位一起做 Holm 校正后，最小 p 值为 **0.103**。因此，论文可以讨论组间差距随张力变化的模式，尚不能据此推荐某一档的材料。

两例的推断都以逐行独立为工作假设，交付状态均为 `needs-review`。第二例还需确认不同组合是否复用同一织机。配对、重复测量或聚类数据应另选匹配设计的模型。当前内置模型面向两组和至多一个分类分层因素。

### 自己跑一次

最新的论文案例可以[离线复核两版结果](docs/examples/science/README.md#一条命令离线核对)。以下命令只需要 Python 标准库，在仓库根目录运行。

~~~bash
python -B docs/examples/science/data/verify.py
~~~

[按步骤复现两组实测](docs/examples/README.md)可生成 Word、360 dpi PNG、SVG、图源数据和统计记录。示例使用已核对的论文正文，脚本重新计算并绑定数值。换成自己的数据时，需要根据新研究的证据重新撰写。

<details>
<summary><strong>查看自动化检查与运行命令</strong></summary>

在 Python 3.12 环境安装可选依赖并准备中文字体后，从仓库根目录执行。v0.12.0 通过 120 项调度、48 项扩展、10 组本地操作、24 项数据与证据检查、36 项统计绘图检查、77 项按题写作与交接检查，并新增自动更新的关闭、更新、回滚测试和调研报告与综述的澄清测试。这些测试覆盖程序行为，不能用来衡量学术质量。

~~~bash
python tests/routing_checks.py .
python tests/extended.py .
python tests/local_checks.py .
python tests/regression07.py .
python tests/regression08.py .
python tests/regression09.py .
python tests/regression10.py .
~~~

两组公开数据另行复算。简历案例由四个分组的计数重新求解回归，织机案例按平衡设计公式复核交互和 HC3 检验。程序检查和数值复核的范围有限，研究设计、论文论证和投稿条件仍需研究者确认。

</details>

## 数据与来源

本地脚本直接读表。外部检索需要相应权限，联网前应确认允许使用的资料范围。请将真实论文、未发表数据和逐点图源保存在仓库外。工作稿中的署名、资助、伦理和利益冲突声明由作者确认。

子技能保留上游署名与授权信息，各组件分别适用其许可条款。[来源与署名](shared/ATTRIBUTION.md) · [上游版本记录](shared/sources.lock.json) · [逐文件校验清单](shared/files.json)
