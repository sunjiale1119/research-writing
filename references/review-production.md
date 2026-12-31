# 只用 Research Writing 写中文综述

给主控说明题目、研究范围、用途和截止日期。若要对照一篇期刊论文，再附上样文 PDF，说明想比较的方面。可以直接这样说。

> 只用这个包写一篇中文叙述性综述。参考所附论文的篇幅、主题覆盖和图表密度，独立检索原始文献，按首次引用编号。给我 Word、PDF 和单独的比较报告，列出实际使用的子 Skill。

从新建论文项目开始，按主控给出的计划交接。写稿、文献核查、画图、改稿、排版、比较都在本包内完成。不要调用其他已安装的 Skill，不沿用外部 Skill 做好的草稿、配置或图。用户提供的样文只作对照。已经发生过外部调用时，说明受影响的步骤，另起项目重做。宿主模型负责阅读、判断、写作和复核，检索网站、Python 依赖、字体、Word 或 LibreOffice 属于基础工具。`progress` 展示通过交接的子入口，无法证明宿主在调度器以外做过什么。

## 从样文到稿件

在包目录执行下列命令。`../paper` 代表这次写作的独立目录。运行前按需安装 `python -m pip install -r scripts/requirements-review.txt`。如需固定本次试验的版本，可仅在当前进程设置 `RESEARCH_WRITING_AUTO_UPDATE=0`。这些子命令都在本地处理文件，输出默认不覆盖，改版时另取文件名。不要把样文、原始论文和个人项目放进发布包。

```sh
python scripts/dispatch.py review profile ../paper/sample.pdf --trace ../paper/sample-profile.json
python scripts/dispatch.py review figures ../paper/figures.json --out ../paper/figures --proofs ../paper/proofs --trace ../paper/art.json
python scripts/dispatch.py review prose ../paper/paper.md --trace ../paper/prose.json
python scripts/dispatch.py review compose ../paper/paper.md --refs ../paper/refs.json --options ../paper/layout.json --out ../paper/paper.docx --trace ../paper/compose.json
python scripts/check_review_layout.py ../paper/paper.docx --check-fonts
python scripts/render_pdf.py ../paper/paper.docx
python scripts/dispatch.py review profile ../paper/paper.pdf --pages ../paper/pages --trace ../paper/pages.json
python scripts/dispatch.py review compare ../paper/paper.pdf --reference ../paper/sample.pdf --docx ../paper/paper.docx --source ../paper/paper.md --trace ../paper/comparison.json
```

`prose` 指出需要复读的情景题开篇、摘要中的分类清单和多组实验读数等。主笔应核对上下文，在排版前分别复读摘要、引言首段和后文。查到问题先改源稿并复查，不能凭没有命中宣称语言合格。

默认通过 LibreOffice 导出 PDF。Windows 装有桌面版 Word 时，可给 `render_pdf.py` 加 `--word`，仅用于本包生成的可信文档。Word 中表格、题注和公式可编辑，图像有单独的 SVG 源文件。图片文字需要相应字体，可用 `--font-zh` 与 `--font-en` 指定字体文件。未提供样文时不用执行首尾两条命令。

### 从研究问题确定图与表

先确定希望读者看清的差异，再选图形。分类、机制和数值比较各有用途。讲清一项判断所需的图表就近放入文本。看不到数据时用有出处的概念图，不能编造曲线或把缺失值改成零。

下列 `figures.json` 仅演示格式。实际写作时以读过的文献和本次判断替换图名、来源与图中各项。数字图形还要写明 `basis`，包括所据表项、单位、基准、分母和计算方式。

```json
{
  "figures": [
    {
      "id": "f1", "type": "rows", "title": "研究对象与观测量",
      "source": "示意图，演示输入格式",
      "align": "columns",
      "rows": [["文献", "检索结果", "生成答案"], ["年份", "覆盖率", "正确率"]]
    }
  ]
}
```

| 图形 | 适用场景 | 所需数据 |
| --- | --- | --- |
| rows | 并排步骤与对应观测量 | rows 为各行等长的 2 至 6 列文本。多行按列对照可用 align 设为 columns |
| taxonomy | 层级分类 | root 为根节点，groups 为多组 `[组名, [[子类, [叶节点]]] ]` |
| fusion | 对齐若干融合方法 | rows 每行含方法、输入一、输入二、操作、输出及比较维度 |
| intervals | 带数值标签的差值点图 | labels 提供行名，panels 每项含 unit、limits、values，横轴含零点，可指定小数位 decimals |
| curves | 同一横轴上的分面曲线 | x 严格递增，axis 为横轴名，limits 为纵轴范围，另给 unit、series 和 panels，每个分面为 `[名称, 数值数组, 可选第二个数值数组]` |
| distribution | 三个互斥类别的百分比组成 | unit、series 与 rows，每行为 `[组名, 类别一, 类别二, 类别三]`，三项总和应为 100，允许轻微舍入差 |
| allocation | 同一总量的多种可行分配 | categories、capacity、amount、unit、part、other、legend 与 cases。每个方案由名称和对应分配数组成 |

程序检查尺寸、数值范围和部分冲突。比较对象是否可比、图的方向是否容易误读、灰度打印是否可辨，仍需结合原表与校样判断。

### 准备中文综述稿源

`review compose` 使用包内通用中文双栏模板。每段一行。`# 题名` 后可依次写 `作者　姓名`、`摘要　内容`、`关键词　内容`、`English title　Title`、`Abstract　Text`、`Keywords　Words`。没有真实作者资料就省略署名。英文标题和表格单元格可用 `<br>` 换行。`## 1　标题` 与 `### 1.1　标题` 对应两级正文标题。

- `[@key; @key2]` 对应 CSL JSON 的 id 或本包 library.json 的主键。正文、图注、表内共用首次出现顺序。文末表自动生成。不把检索日志、内部引用键、核查清单或 Skill 清单写进论文。
- `![图1　图题](figures/f1.png)` 使用主稿目录内的 PNG 或 JPEG。下一行可写 `图注　适用条件`。`表1　表题` 后接标准 Markdown 表格，紧随其后可写 `表注　数据出处`。正文应先提出读图所要回答的问题，随后解释结果。
- `公式　s(q,d)=∑_{i} max_{j} ⟨u_{i},v_{j}⟩  (1)` 转为 Word 原生公式。仅支持平面表达式和单层上下标，复杂分式与矩阵需按实际模板另排。

`--options` 可省略。以下示例中行距单位为磅，图宽单位为毫米，表格宽度按比例分配。表列索引从 0 开始，`together` 请求保持整表同页，实际分页受内容和渲染器影响。默认保留会议全名，`show_doi` 控制是否另显示 DOI。

```json
{
  "leading": 15.95, "reference_leading": 11.8, "show_doi": true,
  "figures": {"1": {"mm": 164}},
  "tables": {"1": {"widths": [22, 14, 14], "center": [1, 2], "together": true}}
}
```

### 如何读比较结果

`review compare` 对两份 PDF 采用同一提取口径，差值为新稿减样文。页数、参考文献前的汉字量、非空白字符、可识别图表与文献编号都需要结合页面检查。扫描页、图内文字、跨栏次序、双语图题和未编号条目可能影响计数。连同 Word 一起提交时，还会检查可编辑表格、公式和图表附注的页码。给出 `--source` 后会在排版稿源中寻找最近的正文提及，排除表注、图注和部分外部论文的同号图表。若提及与图表相隔超过两段，或作者同时讨论多篇论文的同号图表，需要复核具体段落。`needs-inspection` 提醒人工检查，`ok` 只说明未触发程序提示。

比较报告还要回答三件事。样文展开而新稿遗漏了哪些问题？新稿中哪项判断能由原表复算，哪项依赖假定？正文有没有把不利结果、方法差异和适用条件讲清楚？有问题就回到作者步骤修订，重新排版、逐页核对、复审并更新论断记录。页数、文献数与字体相似度均不能代替学术判断。
