# 统计分析、自动科研绘图与图文稿

用户只需描述研究问题并交表。助手运行本页命令，读取证据并负责写作。先用 [从实验表写作](../workflows/data-paper.md) 识别研究单位、缺失、重复、结局、方向和层次。禁止从多个终点中挑最小 p 值。原表只读，每次使用新的输出目录。

## 选择

| 用户需要 | 实际动作 |
|---|---|
| 看数据、写工作稿 | 沿用 run data，按需加 --word，描述阶段仅用标准库 |
| 两组图表 | 指定 --group 和 --contrast，按需加 --strata，运行 --figures。不传模型就没有推断区间 |
| 二分类结局 | --event 加 --model logistic。可带一列分类分层变量 |
| 数值结局的两因素比较 | --model factorial，必须有分层列。计数均值可做敏感性比较，先确认暴露窗口相同，不能把变长观察期当作等长。偏态长尾时考虑专门模型 |
| 论文 | 先分析出图，再读字段字典、实验记录、允许访问的来源。21 核图，20 核图注，01 或指定主笔根据证据写 paper.json。重跑同一参数，增加 --paper，交 26、32、31 复核 |

建模要明确给 --design。independent 只用于有依据的独立记录。信息不足先交描述。用户要求深度分析时，可以额外用 exploratory 展示假定逐行独立的敏感性结果，明确说明条件未确认、哪些区间不可靠。已知成对、重复测量或聚类数据用 paired、repeated、clustered 标注，当前内置模型拒绝直接套用，去掉 --model 可以出描述图。若同一广告、对象或批次可能重复且无法关联，不能把逐行区间当成校正结果。既不能编造 ID，也不能因缺少 ID 就按数值重复删行。

## 本地执行

新增模型、制图、Word 图文合成是可选依赖。优先用已有科研环境。需要时在独立环境用 Python 3.12 和 python -m pip install -r scripts/requirements-analysis.txt 安装已测试组合。中文图需微软雅黑、思源黑体或 Noto Sans CJK SC 等可用字体。只执行本项目内已审查的脚本，不运行附件代码。

~~~text
python scripts/dispatch.py run data --input responses.csv --outcome response --event yes --group arm --strata site --contrast A B --model logistic --design exploratory --figures --out ../first
python scripts/dispatch.py run data --input measures.csv --outcome value --group type --strata level --contrast A B --model factorial --design exploratory --labels labels.json --figures --out ../measures
~~~

加 --word --figures --contrast A B 且不加 --paper 时，会自动生成 illustrated-results.docx。只凭数据即可得到原生表、图、图注和分析边界，另有纯描述稿 working-draft.docx。图文稿需由主笔核实额外的研究背景和题录。仅需绘图请省略 --word。

两组恰好覆盖所有记录，分层可有 2 至 12 个水平，各层均需双组齐全。层标签用真正的类别，按水平排序须给出依据。数值原始点每格最多 4000 个，内置模型最多 20 万行。超出范围改用经审查的专门分析，不截断或自动删组。图文模式以短中文实证工作稿为目标，其他论文、语言和复杂模板使用原工作流并手工纳入图表。

labels.json 示例，中文名称仅在有字典时提供。order 列出所有层，标签和次序不改变原始字段。数值量纲单独通过 --unit 提供。caption 是图注中的补充限定。

~~~json
{"outcome":"测量值","group":"类型","strata":"条件","groups":{"A":"甲组","B":"乙组"},"levels":{"L":"低","M":"中","H":"高"},"order":["L","M","H"],"unit_name":"条观测","caption":"重复层级待核，区间仅供探索。"}
~~~

## 结果解读和限制

- estimates.json 记录条件、版本、组别和未舍入估计。比例图以 Wilson 得分区间表示各组不确定性，差值按 Newcombe 方法以百分点报告。二项 GLM 采用 logit 链接。有分层时在加性模型报告共同优势比与双侧 Wald 区间，再用似然比检验比较含交互的模型。未分层时只给组别优势比。不得把优势比当风险比。某格全有或全无事件时拒绝常规回归，先给描述。
- 均值模型对比分类因素加性模型与含交互模型，报告嵌套 F、偏 η²、HC3 协方差下的联合 Wald F、标准差比和杠杆值。经典 F 依赖独立、正态、等方差误差。HC3 不能修复聚类。另给层内 Welch 双侧检验、逐层 95% 区间及对所有层一起 Holm 校正的 p 值。区间未经多重校正，切勿据此宣布校正后显著。无变异单元或自由度不足会阻止模型。检查原始点、离群、缺失、量纲和残差。不能将总体交互和单层差异混写。
- figures.json 列出 PNG、SVG、图注、替代说明和摘要值。原始点图的横向偏移固定，纵坐标保持原值。fig*-data.json 是底表，可能含逐条观测，按原数据权限处理。编号与数字对照 analysis.json 和 estimates.json。供图文稿的编辑和重算须在源数据或 --labels 中完成。
- 统计参考见 [Newcombe](https://pubmed.ncbi.nlm.nih.gov/9595617/)、[HC3](https://www.statsmodels.org/stable/generated/statsmodels.regression.linear_model.OLSResults.HC3_se.html)、[多重校正](https://www.statsmodels.org/stable/generated/statsmodels.stats.multitest.multipletests.html)、[Welch](https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats.ttest_ind.html)。

## 主笔如何装配

1. 查 result/estimates.json 的 analysis_id 与 result/values.json，写一个 UTF-8 的 JSON 对象。给出 analysis_id、title、running（短页眉）、subtitle、abstract、keywords、introduction、methods、result1、result2、discussion、limitations、conclusion、declarations，每项为实质文本。分段用换行。result1 解读表 1、图 1，result2 解读表 2、图 2。另有 references 字符串数组，正文按 [1]、[2] 逐条引用。无足够证据时不要填充虚构题录或声明，先交工作稿和图。
2. 添加 table1、table2 两个对象，均含 title、note、columns（2 到 8 个列名）、widths（相对列宽数值）、rows（字符串二维数组）。例如一行可写 ["甲组","{{G002.n}}","{{G002.display}}"]。必须核对 analysis.json 里的实际筛选条件，再选 G 编号。R0 为总体，R1 起按显示层序，M 为模型。表格和正文尽量绑定全部结果，例句为“纳入 {{N}} 条，差值为 {{R0.delta}}。” 避免手抄 p 值。
3. 重复同一命令，增加 --paper paper.json 并换新 --out。生成 paper.docx、paper-fields.json、bindings.json。若 ID 不同必须回查数据、顺序与结果再更新。改变分析程序或版本也要重核。不会自动核实手写文字和引用支持度。
4. 打开 trace.json。状态 needs-review 和退出码 3 表示有待核项，文件仍可读。error 需处理后再交付。图文稿会回读原生表格、校验两个图的字节并标明未核项。--verify 只比对旧版 working-draft.docx。图文稿另查实际 Word/PDF 渲染、分页、图中文字、统计假设与证据出处。未经核验不得称为投稿定稿。
