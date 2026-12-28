# Research Writing Skill

科研论文写作、分析与投稿辅助工具。将一份实验表、一篇初稿或一组审稿意见交给助手，由[主控入口](SKILL.md)选择所需的专业技能和工作流。

**0.8.0** · 1 个主控与 45 个子入口 · 5 条工作流 · 8 套默认模板

## 快速开始

将仓库克隆到支持 `SKILL.md` 的助手所使用的技能目录中。保持目录名为 `research-writing`，将根目录作为一个技能加载。子目录按需读取，无需逐一安装。

```bash
git clone https://github.com/sunjiale1119/research-writing.git
cd research-writing
python scripts/dispatch.py check
```

在支持此技能的助手中附上文件，直接说明目标。

> 请使用 $research-writing 分析这份实验表。先判断每行代表什么，比较两组在不同条件下的差异。保留原始数据，给出图表、可复算的结果和中文论文工作稿。缺少的研究设计信息单独列出。

仅想做局部工作时，可以指定“只润色摘要”“只画图，不建模”或“逐条核查论文修改与审稿回复是否一致”。

## 工作流

| 现有材料 | 适合的流程 | 主要产物 |
| --- | --- | --- |
| CSV、TSV、XLSX | [从实验表写论文](workflows/data-paper.md) | 分组统计、模型结果、科研图和 Word 工作稿 |
| 研究记录、方法与结果 | [原创研究](workflows/full-paper.md) | 论文各章节和证据缺口清单 |
| 论文全文或文献库 | [文献综述](workflows/review-paper.md) | 阅读记录、证据矩阵与综述 |
| 论文初稿、期刊要求 | [投稿与换刊](workflows/submission.md) | 模板适配、引文和投稿检查 |
| 审稿意见与修订稿 | [审稿返修](workflows/revision.md) | 修改建议、逐条回复和核对记录 |

## 从数据到图文稿

基础读表和描述统计只需 Python 标准库。高级分析、制图及图文 Word 输出可在独立的 Python 3.12 环境中安装[可选依赖](scripts/requirements-analysis.txt)。

```bash
python -m pip install -r scripts/requirements-analysis.txt
python scripts/dispatch.py plan --task "从实验数据写一篇带图表的完整论文" --material trial.csv
python scripts/dispatch.py run data --input trial.csv --outcome response --event yes --group arm --strata site --contrast A B --model logistic --design exploratory --figures --word --out ../trial-results
```

示例假定表中有 `response`、`arm` 和 `site` 三列，两组为 A 与 B。按实际数据修改字段和比较方向。每次运行使用新的输出目录。中文绘图需要可用的中文字体。

- `plan` 给出调度建议。助手按选定的专业说明完成阅读、判断和写作。`run data` 在本地实际处理全表、计算和制图。
- 仅有数据时可生成带图表的结果稿。补齐研究设计、原始记录和文献证据后，主笔按[分析与组稿手册](references/analysis.md)组织完整正文。
- 内置模型支持两组及至多一个分类分层因素。可选二分类逻辑回归、两因素交互检验、HC3 稳健协方差、Welch 区间和 Holm 多重比较校正。配对、聚类或重复测量需要另选适合的分析方法。
- 退出码 3 表示有待复核事项，请查看输出中的 `trace.json`。原始数据和逐点图源可能包含敏感信息，请将个人论文项目保存在仓库外。

## 开发与验证

[技能索引](shared/index.md) · [注册表](registry.yaml) · [命令说明](shared/commands.md) · [引文核查](references/citations.md) · [模板适配](references/adapt.md)

从仓库根目录运行以下检查。最后一项需要可选依赖和中文字体。

```bash
python tests/routing_checks.py .
python tests/extended.py .
python tests/local_checks.py .
python tests/regression07.py .
python tests/regression08.py .
```

## 来源与许可

子入口取自 25 个上游仓库，保留来源、版本、署名、许可和第三方声明。不同组件分别适用各自的许可条款。详见[来源与署名](shared/ATTRIBUTION.md)、[来源版本记录](shared/sources.lock.json)及[文件校验清单](shared/files.json)。
