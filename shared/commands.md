# 主控与本地任务

## 按题写作

对于有明确题目、没有附件、允许查公开文献的全文请求，助手先运行 `plan --task`，再用同一句原话运行下列命令。后续省略原话，系统逐步读取注册表中下一项指令。无需指定入口编号。限制联网或要求确认时先遵守计划中的限制，不要另起不带限制的任务。

~~~text
python scripts/dispatch.py progress --task "以城市热岛与夜间用电为题写一篇论文" --project ../paper --read
python scripts/dispatch.py progress --project ../paper --submit question.json --read
python scripts/dispatch.py progress --project ../paper --submit sources.bib search.md --read
python scripts/dispatch.py run library --bib ../paper/sources.bib --out ../paper/refs
python scripts/dispatch.py progress --project ../paper --submit refs/library/library.json --read
~~~

首次指定包外新目录，所有交接文件均以项目目录为基准。助手负责生成和核对文件，只交当前步骤的实际成果。省略提交参数可查看进度。每一步根据返回的 next.handoff 准备下一份材料。

- 06、08、07、41 的交接格式见[五项交接](../references/depth.md)。12 之后，叙述性综述先由 46、47 或 48 提交[综合记录](../references/critical-review.md#综合记录与复核)。08 利用已复查的覆盖范围确定证据缺口和检验条件，再由 07 提交主结果与反例或实算表。41 紧接主笔，有必须修改的意见时保留旧稿并自动回到原主笔。不得跳过复审。
- 完成题录身份核查后，11 先交阅读记录。可复算的测量表放在项目下的 data/，作为本步后续文件显式提交。仅有题录、阅读卡或证据矩阵时不提交观测表，自动跳过有条件的定量环节。
- 12 交证据矩阵。定量项目按原表运行 run data，附每张原表的 trace.json 和分析结果，必要时另附计算脚本。21 交图和依据，20 交图注。程序不会主动执行附件中的代码。
- 完整稿在主笔起稿前先交 `argument-map.json` 或等价主线卡，记录中心问题、中心判断、子主张、证据、竞争解释、章节职责和承接关系。初稿完成后交 `logic-review.md` 或结构诊断 JSON，再交 `style-review.md` 或等价学术表达记录。主线、逻辑和文体记录用于验收，不写入主稿正文。
- 主笔先交可编辑定稿，再交带引用键的 Markdown 主稿。如主稿本身即定稿，只提交一次。
- 完整论文、综述、调研报告和数据论文在未指定格式时，默认再交 `manuscript.docx` 与从同一主稿生成的 `manuscript.pdf`。Word 先作为可编辑定稿，PDF 再渲染并逐页检查。可运行 `python scripts/render_pdf.py manuscript.docx --output manuscript.pdf`，命令会写出输入和输出指纹。渲染失败时保留 Word、记录错误并标记待渲染，不能把 PDF 缺失隐藏在“已交付”状态中。26、32 分别交 JSON，包含定稿的 SHA-256 字段 document_hash、非空的 findings 和结论 status。核实无阻断才写 pass。
- 31 提交与定稿绑定的论断核查 JSON 及逐处阅读记录。程序重跑 31 的 gate，并将 Markdown 原稿与项目文献库、阅读记录交叉匹配。证据文件用相对核查表的本地路径。遇到资料不足、哈希变化或未通过，先报告实际问题。修订交过的成果时用独立版本目录，复用经核对的上游材料，重跑受影响的核查。
- 叙述性综述的 26 在原报告中增加 `synthesis_check`，按当前正文段落核对综合主题、实际引文和论证边界。仅从提纲或摘要取句不能完成这项检查。
- progress.json 保留顺序、文件、时间和指纹。handed-off 仅表示文件已按序交接并通过适用的本地检查。文献检索、阅读、写作及审查由宿主按指令完成，脚本不验证每句话的学术真伪。
- 最终回复必须附 Skill 使用清单。优先复制 `progress` 返回的 `skill_usage.used`，再补充实际读取但尚未交接的入口。`skill_usage.planned_not_run` 和 `skill_usage.skipped` 要分别列出，不能把计划步骤写成已使用。短任务没有 progress 文件时，按实际读取的 `skills/<name>/SKILL.md` 和完成的本地操作人工填写。

日常用自然语言即可。下面的命令从 `research-writing` 根目录执行。使用 Python 3.10 或更高版本，基础命令只需标准库。输入路径换成实际文件，输出使用包外的新目录。文件参数含空格时加引号。

```text
python scripts/dispatch.py check
python scripts/dispatch.py list
python scripts/dispatch.py plan --task "这是一篇综述，只润色英文摘要，逐句列出修改理由"
python scripts/dispatch.py plan --task "只写讨论" --domain biomed --have data
python scripts/dispatch.py plan --task "用给定论文写中文综述" --offline --have notes
python scripts/dispatch.py plan --task "对照期刊模板检查版式" --read-only --have template
python scripts/dispatch.py plan --workflow review-paper
python scripts/dispatch.py plan --workflow research-report
python scripts/dispatch.py plan --skill 30 --skill rw-claim-audit
python scripts/dispatch.py open 14
```

调研报告或宽泛文献综述先查看 `plan` 返回的 `clarification`。只要状态是 `clarify`，先向用户确认研究方向、稿型、深度与篇幅、时间范围、来源范围和读者，再把答案保存为项目下的 `research-brief.json` 重新规划。未完成确认时不执行外部检索或正文写作。

## Skill 生命周期

```text
python scripts/dispatch.py lifecycle health
python scripts/dispatch.py lifecycle status
python scripts/dispatch.py lifecycle update --skill 01 --dry-run
python scripts/dispatch.py lifecycle rollback
```

`health` 检查入口文件、来源锁定、文件数、元数据和依赖。`fail` 会停用指定入口，下一次 `plan` 根据生命周期策略切换到健康备用入口。`update` 会创建快照并在更新后运行 `check`，失败会自动回滚。`recover` 清除停用状态。[生命周期说明](../references/lifecycle.md)

主 Skill 的自动更新命令如下。新的 `plan`、`progress`、`inspect`、`accept` 和 `run` 会按检查间隔自动执行同样的安全预检，已有 `progress.json` 的进行中项目会保持原版本。网络不可用时沿用当前版本并记录状态。

```text
python scripts/dispatch.py self-update status
python scripts/dispatch.py self-update check --force
python scripts/dispatch.py self-update update --force
python scripts/dispatch.py self-update disable
python scripts/dispatch.py self-update enable
python scripts/dispatch.py self-update rollback
```

- `check` 校验本版本的入口、依赖、工作流、模板和文件指纹，无法判定学术质量或软件可用性。`list` 列目录。`open` 查看某一入口原文。
- `plan` 三种选法互斥。`--task` 根据简短的任务文本选择，`--workflow` 选择 full-paper、review-paper、submission、revision 的默认主责，`--skill` 依次指定编号或名称。`--read` 会额外附上所选入口全文，适合需要查阅时使用。`--offline` 和 `--read-only` 指定附加约束。`--language zh/en` 标注稿件语言。`--domain` 接受 general、biomed、cs、humanities。`--have` 可重复，运行 `plan --help` 查看材料标记。
- `status=clarify` 表示本次没有可推荐的任务，结合前文判断。`executed=false` 说明只是候选。`--skill 45` 会被拒绝，43 自动关联 45。具体边界见 [调度规则](routing.md)。

## 0.7 材料分析与验收

```text
python scripts/dispatch.py inspect paper.xml
python scripts/dispatch.py plan --task "只改摘要并逐句说明" --material paper.xml
python scripts/dispatch.py accept --task "只润色英文摘要，正文不要动" --before before.json --draft after.json --material paper.xml --auto-repair --out ../check-v1
```

详见 [语义计划](intent.md) 和 [自动验收](../references/acceptance.md)。基础命令使用 Python 3.10+ 标准库，PDF 文字提取另需 pypdf。`run diff` 也会检查数值、计数对象、常用单位、方向、否定、因果和引用变化。程序只标记疑点，实际语义要回到原文判断。

## 六类本地操作

```text
python scripts/dispatch.py run blank --kind review --lang zh --type docx --out ../output-blank
python scripts/dispatch.py run library --bib assets/example/papers.bib --out ../output-library
python scripts/dispatch.py run audit --library ../output-library/library/library.json --draft assets/example/draft.md --evidence assets/example/claims.json --out ../output-check
python scripts/dispatch.py run format --bib assets/example/papers.bib --draft assets/example/fields.json --evidence assets/example/field-claims.json --template assets/templates/article-zh.docx --style numeric --out ../output-article
python scripts/dispatch.py run diff --before ../before.json --draft ../after.json --allow abstract --out ../output-diff
```

1. `blank` 支持 `article/review`、`zh/en`、`docx/tex`。只复制空白模板，无需论文或题录。
2. `library` 支持多个 BibTeX、RIS、CSL JSON 或 EndNote Tagged，`--base 旧库.json` 可增量导入。见 `library/library.json` 和 `library/import.md`。EndNote XML 需 Pandoc。核实合并与同键冲突。
3. `audit` 只写 `result/audit.md` 及同名 JSON，不出排版稿。`--library` 可换成 `--bib` 加一组题录。直接匹配只代表现有记录与原句匹配，出现 `review_hints` 时请逐句检查邻近引文的适用范围。无提示仍需通读。Word 动态域与多文件 TeX 需人工补查。详见[引文说明](../references/citations.md)。
4. `format` 需要 JSON 字段稿、文献库或题录及可识别的 .docx 或 .tex。支持上传的模板路径，未加标记的简单模板用 `--samples 样例映射.json`。可改用 `--style author-date` 或 `--csl 文件.csl`，后者需 Pandoc。`--abstract-limit 60` 按字符计，含标点和空格。超过上限保留原文并提示。无阅读记录且仅要求排版时加 `--format-only`，仍记录待核，缺键或旧证据不匹配会阻止生成。检查 `result/manuscript.docx` 或 .tex 以及报告。示例字段不全时会留下待填槽位。无引文、复杂文档、域、非字段稿按[模板说明](../references/adapt.md)在副本上处理。
5. `diff` 对比两份 JSON 字段稿。可重复 `--allow` 指定允许修改的字段，未给时只报告变化。查 `result/diff.json`。数字一致也要人工核对指标含义。

6. `data` 按选定结局读取全表，复算记录比例、均值和组间差，支持生成原生 Word 表格和复核数字。

每次运行的 `trace.json` 记录文件、本地操作、程序实际状态及待核项。退出码 0 表示该程序操作结束，2 表示输入或运行错误，3 表示有问题需复核。3 可能已有可预览副本。明确检查模板残留、疑似漏引、作者声明和可视版面后再判断能否交稿。示例只供演示。

## 表格与多篇材料

先读 [数据工作流](../workflows/data-paper.md)。plan --material a.xml --material b.xml 保留全部输入，--sheet 指定 Excel 页。inspect 或 run data 默认不回显原始数据。用 --outcome 进行描述性计算，用 --word 输出工作稿。accept 可重复传 --source 并绑定多个字段，详见 [验收](../references/acceptance.md)。无日期网页、数据集和软件按 n.d. 预览，核对版本后再交稿。现有文献库若带有旧版风险标记，请由原始题录重新建库。


比例对比会生成 rates.json 和 rate-claims.md。用 `python scripts/link_claims.py ../rates/result/rates.json ../rates/result/rate-claims.md --out ../linked` 将原始分子、分母和方向写入段落。新类型 rate 先计算再舍入。旧类型 percent 保留原始语义，只适用于已知精度的比例。不能用两位展示值恢复原始比率。


需要模型、科研图或图文稿时，见 [run data 的扩展用法](../references/analysis.md)。

## 综述写作参照和检查

仅用本包独立运行时，按[综述成稿说明](../references/review-production.md)使用 `review profile`、`review figures`、`review compose` 和 `review compare`。四个命令只处理本地材料，不会搜索其他安装目录。成稿后运行 `scripts/render_pdf.py` 并检查输出。不要把基础依赖、未执行的计划或阅读过的附录登记为子 Skill 的执行成绩。

中文叙述性综述交稿前，主笔执行 `python scripts/dispatch.py review prose ../paper/manuscript.md`。该命令只读 UTF-8 稿源，返回按摘要和正文划分的位置与复读提示。正文、摘要或文体的修改权限由用户决定。候选句不能当作确定的错误，未命中也不代表文体合格。

按题写作时，02 仍为唯一主笔。41 用 `prose_review.required_axes` 在同一份模拟评审中分别检查摘要、引言首段和后文。`opening` 需逐字引用 `prose_review.opening.excerpt`。仍需改写时按原有退修机制返回 02。详见[复核要求](../references/depth.md#中文叙述性综述的文体复核)。

完整综述默认使用 `references/review-quality.md`，无需提供样文。命令行使用 `plan --read` 或 `progress --read` 时，查看 `review_guide` 和主笔步骤的 `reference_instructions`。后者只供复核使用。若有风格参照，可在规划或首次进度调用中传 `--have samples`，由助手在项目内单独阅读。`--material` 用于任务材料。完整稿交付前按 [模板适配](../references/adapt.md) 检查文档。
