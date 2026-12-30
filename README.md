# Research Writing Skill

**你可以给它一个研究题目、一张 CSV，或者一篇还没写完的论文。** 它会帮你把问题理清、证据找齐、正文写出来，再把引用、统计和结构逐项检查一遍。你也可以只让它做其中一步。

[安装方法](#安装方法) · [使用流程](#使用流程) · [功能介绍](#功能介绍) · [设计理念](#设计理念) · [生命周期管理](#skill-生命周期管理) · [知识图谱综述实测](#workbuddy-实测--知识图谱深度研究与文献综述)

**v0.12.10**　1 个主控 · 45 个子入口 · 6 条工作流 · 8 套模板 · 自动更新与安全回滚 · 每篇完整稿件默认带图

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

### 完整稿默认交付 Word + PDF

在没有指定格式时，完整论文、综述、调研报告和实验数据论文默认同时生成三个关联文件：可编辑的 `manuscript.docx`、固定版式的 `manuscript.pdf`，以及保留证据键和引用关联的 `manuscript.md`。Word 用于继续编辑、核查和分享，PDF 用于阅读、打印和留档。

两份成品从同一份最终主稿生成。流程是完成正文与图表、核查引用、生成 Word、渲染 PDF、逐页复查。仓库提供 `scripts/render_pdf.py`，可从最终 Word 生成同名 PDF：

```bash
python scripts/render_pdf.py manuscript.docx --output manuscript.pdf
```

命令会检查 Word 文件、渲染器、PDF 文件头和 SHA-256。已有 PDF 需要加 `--force` 才能覆盖。当前环境没有可用渲染器时，交付状态会保留为待渲染，并说明错误，不会把只有 Word 的结果标成双格式完成。用户明确要求 Markdown-only、LaTeX-only、只交模板或只交局部内容时，按指定格式执行。

### 调研报告与文献综述

如果你只说“帮我做一个知识图谱综述”，主控不会直接猜。它会先问你想研究哪个方向、写成什么类型、做到什么深度、看哪些年份和资料，以及最后给谁使用。你回答清楚后，它才开始检索和写作。[任务简报](references/research-brief.md) · [调研报告流程](workflows/research-report.md)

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

v0.12.8 为综述任务增加了固定的证据矩阵和分路径比较模板。每个技术路径都要说明任务与数据条件、代表研究与结果、四项可比性条件、证据强度、局限和本节结论。综合章节必须从矩阵逐列推导，研究空白要写出对结论的影响和可执行的研究设计。新增的学术表达检查会改写口语、隐喻和无判定标准的评论性表述，并区分模型证据与监管实践证据。期刊稿与内部审计信息现在分开保存，核验提醒不会再混入主稿。图表现在必须在正文首次引用后就近出现，概念框架图不再追加到结论之后。项目级安装也可以只对单个项目生效。

**v0.12.9 默认双格式交付**　完整论文、综述、调研报告和数据论文在没有格式限定时，同时生成可编辑 Word、固定版式 PDF 和可复核 Markdown 源稿。新增 `scripts/render_pdf.py`，从最终 Word 渲染同名 PDF，并检查文件结构、PDF 完整性和 SHA-256。没有可用渲染器时会明确标记待渲染，不会把只有 Word 的稿件说成双格式完成。

**v0.12.10 主线与学术表达增强**　完整稿件在正文前先形成 `argument-map`，明确中心问题、中心判断、子主张、证据、竞争解释和章节承接。初稿后执行逻辑核查，再执行学术表达检查。中文综述由 02 统筹内容，22 负责正式书面语、术语稳定和跨章节连贯性检查。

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

### WorkBuddy 实测 · 知识图谱深度研究与文献综述

这次我们没有给它现成提纲，也没有指定某个子 Skill。WorkBuddy 使用 **DeepSeekV4.1-Flash-1214**，只收到用户的一句话：

> 帮我做一个关于知识图谱的主题的深度研究/文献综述。

它先停下来询问研究方向、稿型、深度与篇幅、时间范围、来源范围、目标读者和输出格式。信息补齐后，才开始检索、整理证据和写作，最后按下面的交接链完成核查：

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

跑完以后，我们又检查了它有没有把证据、引用和修改过程交代清楚。结果如下：

- 6 条模拟评审意见覆盖方法、证据和结论边界，4 条已处理，2 条保留为作者明确说明的限制。
- 结构诊断发现 1 条 major 和 3 条 minor，均有位置锚点，没有阻塞问题。
- 72 条论断均标记为 VERIFIED，并绑定 41 份 PDF 或 HTML 的原文快照和 SHA-256 校验值。
- 78+1 处文献关联均标记为直接支持，没有未解析引用、疑似缺引或孤立证据。

这次测试也保留了两条下一版修订项，没有把它们藏起来。第 9.1 节应把“41 条全文证据”改为“53 条库内文献，其中 41 条为全文”。表 1 的六行主题与第 2.1 节五个情报环节并非完全一一对应，需要补充表注说明交叉主题关系。上述文件属于 WorkBuddy 本地测试产物，未复制进本仓库。

## 数据与来源

本地脚本直接读表。外部检索需要相应权限，联网前应确认允许使用的资料范围。请将真实论文、未发表数据和逐点图源保存在仓库外。工作稿中的署名、资助、伦理和利益冲突声明由作者确认。

子技能保留上游署名与授权信息，各组件分别适用其许可条款。[来源与署名](shared/ATTRIBUTION.md) · [上游版本记录](shared/sources.lock.json) · [逐文件校验清单](shared/files.json)
