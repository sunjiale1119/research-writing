# 主控与本地任务

日常用自然语言即可。下面的命令从 `research-writing` 根目录执行。使用 Python 3.10 或更高版本，基础命令只需标准库。输入路径换成实际文件，输出使用包外的新目录。文件参数含空格时加引号。

```text
python scripts/dispatch.py check
python scripts/dispatch.py list
python scripts/dispatch.py plan --task "这是一篇综述，只润色英文摘要，逐句列出修改理由"
python scripts/dispatch.py plan --task "只写讨论" --domain biomed --have data
python scripts/dispatch.py plan --task "用给定论文写中文综述" --offline --have notes
python scripts/dispatch.py plan --task "对照期刊模板检查版式" --read-only --have template
python scripts/dispatch.py plan --workflow review-paper
python scripts/dispatch.py plan --skill 30 --skill rw-claim-audit
python scripts/dispatch.py open 14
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
