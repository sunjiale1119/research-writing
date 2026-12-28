# Research Writing Skill

**从实验数据起草图文论文，或只润色一段摘要。** 把已有材料交给助手，说明这次要交什么、哪些内容不能动。主控按需选择写作、统计、绘图和核查工具，把论文中的数字关联到原表，把论断关联到文献证据。

[安装](#安装方法) · [使用](#使用流程) · [功能](#功能介绍) · [设计](#设计理念) · [实测](#实际测试效果) · [复现指南](docs/examples/README.md)

**v0.8.0**　45 个子入口 · 5 条工作流 · 8 套模板

<p align="center"><a href="docs/examples/weaving/paper.pdf"><img src="docs/examples/weaving/page-1.png" width="24%" alt="论文第 1 页，摘要、引言、数据与方法"></a> <a href="docs/examples/weaving/paper.pdf"><img src="docs/examples/weaving/page-2.png" width="24%" alt="论文第 2 页，分组统计表和 54 个原始观测点"></a> <a href="docs/examples/weaving/paper.pdf"><img src="docs/examples/weaving/page-3.png" width="24%" alt="论文第 3 页，交互检验、分层比较和置信区间图"></a> <a href="docs/examples/weaving/paper.pdf"><img src="docs/examples/weaving/page-4.png" width="24%" alt="论文第 4 页，讨论、结论、声明及参考文献"></a></p>

上图为 54 条织机记录的实测稿。对比[只提供 CSV 的两页结果稿](docs/examples/weaving/results.pdf)与[补查资料后的四页论文](docs/examples/weaving/paper.pdf)，可以看到哪些内容来自计算，哪些需要研究背景和文献支持。

## 安装方法

### 在 Codex 中安装

在对话框发送下面这句话。根目录的 `SKILL.md` 是主控入口，内部的 `skills/` 由主控按需读取。

~~~text
请用 $skill-installer 从 GitHub 安装 sunjiale1119/research-writing。
源路径为仓库根目录（--path .），安装名为 research-writing。
只安装根目录这一个 Skill。
~~~

安装后，在下一轮对话中输入 `$research-writing` 并附上材料。先试一个不需要数据的任务也可以。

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

**macOS / Linux**

~~~bash
git clone https://github.com/sunjiale1119/research-writing.git "$HOME/.codex/skills/research-writing"
cd "$HOME/.codex/skills/research-writing"
python3 scripts/dispatch.py check
~~~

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
| [实验表](workflows/data-paper.md) | 读取 CSV、TSV、XLSX，分组统计、建模、绘图 | 图文结果稿、统计底表、可复核的图源 |
| [研究记录和论文初稿](workflows/full-paper.md) | 梳理研究问题、贡献和章节结构，撰写全文或指定章节，润色与中译英 | 实证论文、章节草稿、术语及修改对照 |
| [主题、论文全文或文献库](workflows/review-paper.md) | 制定检索策略，精读原文，整理跨研究证据、分歧与研究空白 | 阅读记录、证据矩阵、叙述性或系统综述工作稿 |
| [目标期刊和模板](workflows/submission.md) | 核对作者指南、摘要、图表、引文、匿名要求与声明 | 投稿或换刊副本、附信和材料清单 |
| [审稿意见与修订稿](workflows/revision.md) | 区分已完成和拟修改事项，核对意见、回复和修改位置 | 分类表、逐条回复、返修核对清单 |

**按研究问题选择统计方法。** 二分类结局可估计比例差、置信区间和 Logistic 回归优势比。两因素均值比较可检查交互作用，使用 HC3 做稳健性分析，再对分层 Welch 检验做 Holm 校正。需要了解分布时，可以只画原始点和均值，不做推断。

**参考文献贯穿五条流程。** 支持 BibTeX、RIS、CSL JSON 和 EndNote Tagged 题录导入、去重与转换。核查时分别确认题录版本、原文对论断的支持程度，以及期刊要求的显示格式。只有题录时，原文支持程度保留为待核。[引文与证据规范](references/citations.md)

**模板可以后选。** [8 套内置模板](assets/templates)覆盖原创研究与综述、中文与英文、Word 与 LaTeX 的全部组合。也可以上传期刊 Word 模板、LaTeX 工程、作者指南或 CSL 文件。复杂 Word 动态域和多文件 LaTeX 工程需在原生工具中复核。[期刊适配说明](references/adapt.md)

## 设计理念

**保留完整写作方法，按任务选择合适的入口。** 项目从 25 个上游仓库收录专业技能。适合独立完成整篇论文的流程保留为主笔，擅长图注、核查或返修的技能按需加入。一份正文由一位主笔统筹，减少多套写作规则反复改动同一段的情况。

以这次带图论文实测为例，主控从 45 个子入口中选出 7 个。换成“只写图注”时，只用其中的 20 号。

| 环节 | 由谁负责 | 交接内容 |
| --- | --- | --- |
| 界定问题 | 06 研究问题界定 | 结局、比较方向、观察单位和缺失条件 |
| 计算 | 本地 `run data` | 分组统计、模型估计和假设 |
| 制图与图注 | 21 科研绘图、20 图注撰写 | 图源数据、原图、区间含义和样本量 |
| 组织全文 | 01 通用实证论文 | 按分析结果和文献依据写出一个主稿 |
| 独立核查 | 26 篇章结构、32 数字与统计、31 论断与原文 | 检查结构、统计解释与原文支持，保留未解决的问题 |

[主控](SKILL.md)根据材料、任务范围和禁止事项查找[注册表](registry.yaml)。其中 27 个为首选入口、17 个按条件启用、1 个为共享依赖。`plan` 返回候选步骤，`executed: false` 表示尚未执行。助手负责理解材料和写作，本地脚本执行可重复的计算、制图与装配。

每次分析会生成 `analysis_id`，绑定数据版本、选列、比较方向和模型参数。更换数据后，脚本会拦截与本轮分析不匹配的旧文稿。手写的研究背景、因果解释和参考文献仍要回到原始证据核对。[完整技能索引](shared/index.md) · [调度规则](shared/routing.md) · [统计与组稿手册](references/analysis.md)

## 实际测试效果

两组公开数据各跑两次。第一次只给 CSV 和分析参数，第二次补查字段定义、实验背景和方法文献。两篇完整工作稿各有 **2 张科研图、2 张可编辑表格**，并包含摘要、引言、方法、结果、讨论、结论和参考文献。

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

[按步骤复现两组实测](docs/examples/README.md)可生成 Word、360 dpi PNG、SVG、图源数据和统计记录。示例使用已核对的论文正文，脚本重新计算并绑定数值。换成自己的数据时，需要根据新研究的证据重新撰写。

<details>
<summary><strong>查看 238 项功能检查与运行命令</strong></summary>

在 Python 3.12 环境安装可选依赖并准备中文字体后，从仓库根目录执行。0.8.0 实测通过 120 项调度、48 项扩展、10 组本地操作、24 项数据与证据检查，以及 36 项统计绘图检查。

~~~bash
python tests/routing_checks.py .
python tests/extended.py .
python tests/local_checks.py .
python tests/regression07.py .
python tests/regression08.py .
~~~

两组公开数据另行复算。简历案例由四个分组的计数重新求解回归，织机案例按平衡设计公式复核交互和 HC3 检验。程序检查和数值复核的范围有限，研究设计、论文论证和投稿条件仍需研究者确认。

</details>

## 数据与来源

本地脚本直接读表。外部检索需要相应权限，联网前应确认允许使用的资料范围。请将真实论文、未发表数据和逐点图源保存在仓库外。工作稿中的署名、资助、伦理和利益冲突声明由作者确认。

子技能保留上游署名与授权信息，各组件分别适用其许可条款。[来源与署名](shared/ATTRIBUTION.md) · [上游版本记录](shared/sources.lock.json) · [逐文件校验清单](shared/files.json)
