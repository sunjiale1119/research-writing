# 交付前验收与退回复验

仅用于能明确划分授权字段的修订。短文本可以由当前助手直接对照。复杂 Word、PDF、TeX 文档先在副本上提取需要的字段，交付前仍需原生文档复核。不要把分段结果伪装成原文件的逐字检查。

## 输入

1. 保留一份初始字段稿和一份待验稿。两者都用 UTF-8 JSON，字段值为字符串。常用字段有 `abstract`、`title`、`body`、`references`。保留同一份正文和参考文献，避免只截摘要却声称核对了整份文件。
2. 使用同一任务原文和同一材料。脚本从规划结果取得可编辑字段，遇到只读、无权限、待确认或未定位字段时不写出改稿。对 JATS 主稿核对摘要起始版本。可以用 `--intent` 加上已验证的动作。
3. 需要 30 时传 `--crossref`，使用已获取的 Crossref 单篇 JSON 记录，离线核对题名、作者、刊名、年份、卷号、文章号和 DOI。字段缺失或不符需复核，不直接认定失实。
4. 需要 31 时先按 [原文核查入口](../skills/rw-claim-audit/SKILL.md) 作出判断。把**当前**待验字段保存为 UTF-8 文本，尾部可带一个 LF。给每条结论标注正文位置、具体支持理由与来源，先跑其 validate、summary、gate，再传 `--audit`。单字段可直接传旧版 31 记录。多个字段或来源按下文分别绑定。不得用脚本自行填入 VERIFIED。

## 执行

```text
python scripts/dispatch.py accept --task "只润色英文摘要，正文不要动" --material paper.xml --before before.json --draft draft.json --auto-repair --out ../check-1
python scripts/dispatch.py accept --task "只润色英文摘要，正文不要动" --material paper.xml --before before.json --draft revised.json --audit audit.json --resume ../check-1 --out ../check-2
```

第二条只用于首轮要求返修的情况。处理多项核查时须保留相应参数。已有合格预览需要补充核查时，以同一版原稿另开验收。所有输出使用包外新目录。

## 处理结果

| 状态 | 主控动作 |
|---|---|
| `accepted` | 当前登记的证据版本和检查项通过。读 `result/diff.json`，核对未覆盖的语义和用户要求后再交副本。 |
| `screened` | 仅机械检查通过，文件放在 `preview/`。不能据此称证据核验完成。 |
| `repair-required` | 助手读取 `handoff.json`，按 `entry` 回到原主责，只修指定问题。检查者补证或重新核验，按原稿与原任务 `--resume` 复验。 |
| `needs-review` | 缺失材料或记录已过期。补充现有材料能完成的部分，必要时标明仍待作者判断的位置。 |
| `blocked` | 发现重复退回或超过 3 轮。停止循环，保留问题和版本。不得跳过规则交付。 |

退出码 0 表示机械筛查或登记记录验收完成，2 表示参数、版本或权限不符，3 表示退回或阻断。每轮的 `round-*.json` 和总表 `state.json` 记录问题、允许字段、版本和处理。`--auto-repair` 只在副本恢复未授权字段，或在摘要中恢复计数名词。后者要求数字在新旧摘要中各出现一次，来自原文的已识别单位只有一个且与原稿一致。所有修复后均需复验。数字、单位换算、方向、因果、统计显著性和范围冲突不自动猜改。

程序检查常用数量词、部分中英文单位、指标方向、否定、确定性、显著性及引用键。语言修订会比对常见 LaTeX 数学片段、标签和交叉引用，变化分别记为 `formula` 和 `cross_reference`。这些提示需要人工核对，不执行 TeX 或证明公式等价。未覆盖所有数词、跨句指代、同义变化或复杂公式。原文的表格口径、因果边界和证据完整性由助手逐项判断。通过只说明已登记内容满足程序规则。

## 多字段与多来源

--material 第一份为主稿，后续材料也进入本地来源集合。仅需验证文件版本的 CSV、PDF、字典、补充材料可重复传 --source。验收只读取命令行显式指定的文件，不能从证据 JSON 自行追踪路径。逐条按 31 的规定审读后，才将已核实的证据绑定到本轮字段。核查论文身份时 --crossref 对照首篇主稿，其余题录逐篇核对。

~~~text
python scripts/dispatch.py accept --before old.json --draft candidate.json --task "核查主张证据，润色标题和全文" --material main.xml --source second.xml --source data.csv --audit fields-audit.json --out ../checked
~~~

字段账本用 rw-field-audit/v2。顶层 fields 对应授权且实际变化的各个字段，例如 title、body。每项 sha256 对应该字段字符串的 UTF-8 原始字节，不是整个 JSON。claims 复用 31 的原文核验记录，location 写字段名或“字段名:位置”。每条 text 必须能在该字段逐字找到，来源含 id、source_pointer、source_sha256、locator、support_note。不要自行补填 VERIFIED。每个字段的判定见 field_bindings。内容或某个来源有变时，只退回受影响的字段。缺失或非直接支持仍需核实，不能仅凭部分引文使整篇论文通过。

下例仅说明结构，省略证据，不可通过验收。
~~~json
{"schema_version":"rw-field-audit/v2","fields":{"title":{"sha256":"当前题名的字节摘要","claims":[]},"body":{"sha256":"当前正文的字节摘要","claims":[]}}}
~~~

百分数与百分点、检索阶段的记录与研究数量发生冲突时，核对原始表头、量纲和筛选阶段。确实是两种表达时可在 v2 对应 claim 加 unit_review 列表。每条含 number、unit、reason（来自 state.json 的 source_links）、source_sha256 和明确的解释 note。必须覆盖冲突句子和本次来源，其他计数冲突不能借此豁免。任何 accepted 仍只说明声明范围通过检查，检查者需独立核实语义。
