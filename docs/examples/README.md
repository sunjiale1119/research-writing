# 复现实测结果

## 参考期刊论文写同题综述

[大语言模型检索增强生成算法综述](rag-review/README.md)展示新稿第 3、5、17 页，并对照参考论文的篇幅、图表和论证方式。在仓库根目录运行下面的命令，可离线核对 60 组检索深度比较和 120 组索引粒度比较。只需 Python 3.10 或更新版本。

~~~bash
python -B docs/examples/rag-review/verify.py
~~~

## 只有题目

[大模型科学能力评测](science/README.md)提供论文、五项退修对照、逐题数据和完整调度记录。在仓库根目录执行下面的命令，可以离线复核 1,440 个配对的统计结果，并对照两版重叠的 1,540 个评分。只需要 Python 3.10 或更新版本。

~~~bash
python -B docs/examples/science/data/verify.py
~~~

## 已有 CSV

以下两个示例使用公开数据。你可以先下载 [简历回电论文](resumes/paper.pdf) 或 [织机断经论文](weaving/paper.pdf)，再按下列步骤生成可编辑的 Word 版本。

## 准备

1. 按[安装说明](../../README.md#安装方法)安装统计与绘图依赖，确认 Python 可以使用中文字体。在仓库根目录运行命令。
2. 在仓库文件夹的上一级保存 [warpbreaks.csv](https://vincentarelbundock.github.io/Rdatasets/csv/datasets/warpbreaks.csv) 和 [ResumeNames.csv](https://vincentarelbundock.github.io/Rdatasets/csv/AER/ResumeNames.csv)。保留网站提供的原始文件，避免 Excel 另存时改动编码或换行。
3. 每次使用新的输出目录。命令中的 `../` 表示仓库上一级。若使用 PowerShell，下面的单行命令也可以直接粘贴。

两次运行分别回答不同的问题。第一次只读取原表，用命令明确结果列、分组和模型假设。第二次加入已经核对的字段说明和文稿，重新计算、绘图并排版。**重跑会复用示例文稿。** 换成自己的数据时，应由主笔根据新证据写作。

> 两组数据都未确认各行独立。这里显式使用 `--design exploratory`，因此预期退出码为 `3`，`trace.json` 标为 `needs-review`。请查看输出和待核项。若显示 `error` 或退出码 `2`，先处理输入或依赖错误。

## 织机断经

[R 数据说明](https://stat.ethz.ch/R-manual/R-devel/library/datasets/html/warpbreaks.html)给出了观察单位和六组条件。主要问题是 A、B 两类羊毛之间的断经次数差距是否随张力变化。

**第一步，查看调度并生成[两页结果稿](weaving/results.pdf)。**

~~~bash
python scripts/dispatch.py plan --task "从实验数据写一篇带图表的完整论文，做高级统计分析和自动科研绘图" --material ../warpbreaks.csv
python scripts/dispatch.py run data --input ../warpbreaks.csv --outcome breaks --group wool --strata tension --contrast A B --row-key rownames --model factorial --design exploratory --figures --word --out ../weaving-results
~~~

**第二步，加入[标签与顺序](weaving/labels.json)和[论文正文与表格](weaving/paper.json)，生成[四页论文工作稿](weaving/paper.pdf)。**

~~~bash
python scripts/dispatch.py run data --input ../warpbreaks.csv --outcome breaks --group wool --strata tension --contrast A B --row-key rownames --model factorial --design exploratory --figures --labels docs/examples/weaving/labels.json --unit 次 --paper docs/examples/weaving/paper.json --out ../weaving-paper
~~~

仅看代码时，分层按 H、L、M 排列。补查资料后按低、中、高张力排列。核对时应按层名匹配。每种组合有 9 条记录，A 减 B 的均值差依次为 16.33、−4.78 和 5.78 次。整体交互检验 p = 0.0210，HC3 联合检验 p = 0.0423。层内三项 Welch 检验经 Holm 校正后最小 p = 0.103。

## 简历回电

[AER 数据说明](https://cran.r-project.org/web/packages/AER/refman/AER.html#topic+ResumeNames)将 `call` 定义为是否获得回电，`ethnicity` 标记姓名所传递的族裔信号。分析对象是虚构简历。

**第一步，生成[两页结果稿](resumes/results.pdf)。**

~~~bash
python scripts/dispatch.py run data --input ../ResumeNames.csv --outcome call --event yes --group ethnicity --strata city --contrast cauc afam --row-key rownames --model logistic --design exploratory --figures --word --out ../resumes-results
~~~

**第二步，加入[中文标签](resumes/labels.json)和[论文正文与表格](resumes/paper.json)，生成[四页论文工作稿](resumes/paper.pdf)。**

~~~bash
python scripts/dispatch.py run data --input ../ResumeNames.csv --outcome call --event yes --group ethnicity --strata city --contrast cauc afam --row-key rownames --model logistic --design exploratory --figures --labels docs/examples/resumes/labels.json --paper docs/examples/resumes/paper.json --out ../resumes-paper
~~~

两组各投出 2,435 份简历，分别获得 235 次和 157 次回电。回电率相差 3.20 个百分点，控制城市后的共同优势比为 1.552。原表缺少招聘广告标识，无法按广告校正相关性。波士顿一行保留了[原研究表 1](https://jenni.uchicago.edu/econ341/readings/Bertrand_Mullainathan_2004_AER_v94_n4.pdf#page=7)与本次复算的不同数值。

## 查看输出

| 相对输出目录的路径 | 如何使用 |
| --- | --- |
| `trace.json` | 查看实际执行步骤、输入指纹、复核提示和失败原因 |
| `result/analysis.json`、`result/groups.csv` | 核对行数、分组条件、分子分母或均值 |
| `result/estimates.json` | 查看未舍入的估计、模型、区间和假设 |
| `result/figures.json`、`result/fig*-data.json` | 定位图注、PNG、SVG 和每幅图的底表 |
| `result/illustrated-results.docx` | 第一次运行生成的图文结果稿 |
| `result/paper.docx`、`result/bindings.json` | 第二次运行生成的论文及正文数值对应表 |

示例 PDF 由 Microsoft Word 从同一份 Word 文稿导出。脚本输出 Word，实际分页会随字体和排版环境变化。

<details>
<summary>原始文件版本与重跑差异</summary>

- `warpbreaks.csv` 的 SHA-256 为 `82c0482e94a5652b733f38c8fe6fbd18a062d761c4d71137fda63501a934a73f`。
- `ResumeNames.csv` 的 SHA-256 为 `9ece4fea6e77a3fa7ed8737ced8b02250b6b768d9cd15be26360e00a4c29e1aa`。
- 示例 PDF 首次生成于 0.8.0。当前文稿用 0.10.0 和 Python 3.12 重新计算，已逐项核对统计结果、两张图的底表及 Word 正文。`analysis_id` 同时绑定数据、变量、方向、标签、模型和版本。若提示不匹配，请先核查文件和配置，确认结果后重新整理文稿。直接替换编号会失去防止旧结论混入新数据的保护。

</details>

[返回项目首页](../../README.md) · [统计与组稿手册](../../references/analysis.md)
