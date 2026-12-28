# 从一句选题到一篇完整论文

[论文 PDF](paper.pdf) · [可编辑 Word](paper.docx) · [在线全文](paper.md) · [两版对比报告](comparison.pdf) · [退修前后](review/README.md) · [返回项目首页](../../../README.md)

## 输入与产出

> 你以大模型科学能力评测这个为题写一篇论文，用那个skill

这条原话是传给规划器的全部输入。此前的论文分析过多个科学计算基准，助手据此选择其中两个重新取数。旧稿没有作为附件传入。这是一轮了解旧稿和部分历史成绩的探索性复测。

论文研究的是执行框架选择。比如，同一个模型既可以按通用步骤复现一篇论文，也可以采用专门的复现流程。假如允许两套系统先做相同的一批题，能否用这些成绩替每个模型选出更适合它的框架？

[完整交接记录](run.json)从真实项目的 `progress.json` 导出，合并了 `history` 中的定稿步骤和 `revisions` 中的初稿及退修步骤。记录包含 15 个不同入口、17 次交接、1 轮退修。它保留了顺序和主要核查结果，省略本机文件和第三方全文缓存。

| 对照 | 本次运行中的作用 |
| --- | --- |
| [研究问题](question.json)与[证据矩阵](matrix.csv) | 看哪些观察能区分稳定的模型匹配和少数偶然得分 |
| [研究空白](gap.json)与[贡献评估](contribution.json) | 对照相关研究，限定论断可以推广到什么范围 |
| [五项退修](review/README.md)与[统计复核](review/statistics.json) | 定位错误表述，补入可执行对照，说明计算精度 |
| [题录](references.bib)、[引文](review/citations.json)和[论断](review/claims.csv) | 12 条参考文献、13 处引用、95 条核查记录。表格和公式也有核查记录 |

主控按任务和已有证据选派子 Skill。助手执行阅读、分析、写作和模拟复审。本地程序检查成果、引文关联和文件版本。模拟审稿由撰稿助手完成，未向期刊送审。

## 两个容易混淆的比较

### 试做时领先，验收时还能领先吗

![不同试做题量下，试做成绩与留出成绩相对固定参照的差值](data/figure1.png)

论文图 1 以**看完全题后表现较好的固定框架**作参照。橙色虚线是试做题，蓝色实线是未参与选择的题。复现题用 22 题试做，试做领先 1.86 个百分点，剩余 23 题落后 1.84 个百分点。科学编程用 32 题试做，剩余 33 题领先 0.28 个百分点。[主结果](data/headline.csv) · [108 种题量](data/curve.csv) · [按配置比较](data/figure2.png) · [逐项删除](data/figure3.png)

### 如果两边都只能看试做成绩呢

模拟审稿要求加入**只用试做成绩统一选择框架**的方案。所有配置试做相同的题。逐配置方案给每个配置单独挑选框架，统一方案按所有配置的通过总数选择。两种方案都在平局时选 A。下表是逐配置减统一选择的精确期望，单位为百分点。

| 题集 | 上次论文的 7 个配置 | 两榜共有的 8 个配置 | 本次全部配对配置 |
| --- | ---: | ---: | ---: |
| 计算复现 | +1.938 | +1.542 | **−1.828**（19 个） |
| 科学编程 | +0.919 | +0.804 | **+0.715**（9 个） |

[精确计算结果](data/comparison.csv)逐项核对了两版重叠的 1,540 个评分。论文表 5 另做了每个基准 50,000 次的共同划分模拟，目的是呈现每批题上的波动。全样本模拟均值为 −1.828 和 +0.717 个百分点，和精确值存在少量模拟误差。[模拟结果和标准误](data/splits.csv)

两种对照不能混用。图 1 比较的是始终固定在同一框架的成绩。这里比较的统一方案会根据抽到的试做题改变决定。旧稿另有一项计算，讨论看到两套答案后挑选输出所需的正确次数。本次提前选框架的检验无法验证那个事后选择方案。

## 一条命令离线核对

在仓库根目录运行。使用 Python 3.10 或更新版本即可，无需安装依赖或访问外网。保留 Python 断言，不要加 `-O`。

~~~bash
python -B docs/examples/science/data/verify.py
~~~

复核脚本固定一道留出题，再从其余题中计算选到胜方的概率，用不同于正文的计算顺序核对 108 种试做题量、138 次逐项删除和 13 组设定。对统一选择方案，脚本按校准题数和累计差值统计所有子集。它还核对两版的[重叠评分](data/previous.csv)和六种样本比较。正常完成时 `shared_marks` 为 1540、`comparisons` 为 6，`max_error_pp` 小于 0.00000001 个百分点。计算精度只说明两种算法相符。

## 查看调度或重新分析

**只看计划**时，从仓库根目录执行以下命令。它返回入口和条件，`executed: false` 表示尚未写作。若要从头写作，在已加载该 Skill 的助手中发送上述原话。按[交接说明](../../../shared/commands.md#按题写作)在仓库外新建项目。取得可复算的逐题数据后才启用 21、20 和 32，换一个题目不一定走同样的步骤。

~~~bash
python scripts/dispatch.py plan --task "你以大模型科学能力评测这个为题写一篇论文，用那个skill"
~~~

**重算表格和图**时，下面的脚本读取随仓库提供的输入，把结果另存到仓库外的目录。前两条只用标准库。后两条需要按[依赖清单](../../../scripts/requirements-analysis.txt)安装 NumPy、Matplotlib，并准备中文字体。原运行使用 Python 3.12.16，随机种子分别为 34170 和 34171。

~~~bash
python docs/examples/science/data/baseline.py ../science-recomputed
python docs/examples/science/data/holdout.py ../science-recomputed
python docs/examples/science/data/splits.py ../science-recomputed
python docs/examples/science/data/figures.py ../science-recomputed
~~~

各脚本的参数只指定输出目录。`figures.py` 读取脚本所在目录的结果表。若要用修改后的数据重新绘图，先复制整个 `data` 目录到仓库外，在副本内按顺序运行四个脚本并省略输出目录参数。

## 数据来源与范围

2026 年 12 月 28 日读取 Princeton HAL 的 [CORE-Bench Hard](https://hal.cs.princeton.edu/corebench_hard) 和 [SciCode](https://hal.cs.princeton.edu/scicode)。仅保留两种目标框架均有记录、单次运行、网页标明已核验且同一模型完整标签可匹配的行。82 行中保留 56 行。不同推理档位分别计为配置。

- [筛选记录](data/screen.csv)和[成对成绩](data/runs.csv)保留原始标签、题数、成绩和费用。CORE 的 A、B 分别为 HAL Generalist Agent 与 CORE-Agent。Sci 的 A、B 分别为零样本和工具调用框架。
- [逐题表](data/pairs.csv)按基准、配置和题号配对。1,440 个配对包含 2,880 个单侧标记，同一道题被多个配置共享。上次论文的对应框架编码分别为 H、C 和 Z、T。
- [网页提取脚本](data/extract.py)可处理保存为 `corebench_hard.html` 和 `scicode.html` 的同版页面。第一个参数是两份网页所在的目录，第二个参数是新输出目录。榜单和页面结构可能变化，复算论文请用随附的 CSV。
- [单个配置](data/conditions.csv)、[框架合计](data/fixed.csv)、[分模型留出率](data/per_model.csv)、[替代设定](data/sensitivity.csv)和[逐项删除](data/leave_out.csv)对应正文的表格和图。未重新运行大模型，也未在全新题库验证。结论只涉及这两批公开成绩。
