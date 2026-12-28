"""Render a marked Markdown draft and show which uses of evidence need review.
Python 3.9+, standard library. All input files are read-only.
"""
from argparse import ArgumentParser
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP, localcontext
from pathlib import Path
import json
import re
import sys

IDENT = re.compile(r"[A-Za-z][A-Za-z0-9_-]*")
TOKEN = re.compile(r"\{\{([A-Za-z][A-Za-z0-9_-]*)\.([a-z_]+)\}\}")
NUMBER = re.compile(r"(?:0|[1-9]\d{0,2})(?:\.\d{1,12})?")
RISK = re.compile(r"显著|所有数据集|普遍|首次|证明了|导致|惠及|优于|改善|改进|universally|significant(?:ly)?|caused", re.I)
HEADER = re.compile(r"^#{1,6}\s+(.+)$")
STATIC = re.compile(r"\d+(?:\.\d+)?\s*(?:%|％|个百分点|percentage points?)", re.I)


def unique(pairs):
    data = {}
    for k, v in pairs:
        if k in data:
            raise ValueError(f"重复键 {k}")
        data[k] = v
    return data


def number(value, key):
    if not isinstance(value, str) or not NUMBER.fullmatch(value) or Decimal(value) > 100:
        raise ValueError(f"{key} 需要 0 到 100 的百分数文本，例如 83.0")
    return Decimal(value)


def load(path):
    records = json.loads(path.read_text(encoding="utf-8-sig"), object_pairs_hook=unique)
    if not isinstance(records, dict) or not records:
        raise ValueError("证据文件必须包含主张编号")
    for key, row in records.items():
        if not IDENT.fullmatch(key) or not isinstance(row, dict):
            raise ValueError(f"无效编号或记录 {key}")
        required = {"source", "scope", "limit", "kind"}
        kind = row.get("kind")
        if kind == "percent":
            required.update(("metric", "baseline", "value"))
        elif kind == "rate":
            required.update(("metric","left_events","left_n","right_events","right_n","digits"))
        elif kind == "text":
            required.add("finding")
        else:
            raise ValueError(f"{key} 的 kind 只能是 percent、rate 或 text")
        if set(row) != required:
            raise ValueError(f"{key} 字段不匹配，检查 {', '.join(sorted(set(row)^required))}")
        for field, v in row.items():
            if (not isinstance(v, str) or not v.strip() or "\n" in v or "\r" in v
                    or "{{" in v or "}}" in v or v.strip().lower() in ("unknown", "todo", "待核", "未知")):
                raise ValueError(f"{key}.{field} 内容缺失或格式不正确")
        if kind == "rate":
            for field in ("left_events","left_n","right_events","right_n","digits"):
                if not re.fullmatch(r"[0-9]{1,15}",row[field]):raise ValueError("计数与精度需为非负整数字符串")
            if int(row["digits"])>8:raise ValueError("显示精度超限")
            for side in ("left","right"):
                n=int(row[side+"_n"])
                if n<1 or int(row[side+"_events"])>n:raise ValueError("事件数或分母无效")
        if kind == "percent":
            for field in ("value", "baseline"):
                number(row[field], key+"."+field)
    return records


def lookup(row, field):
    if field == "review":
        return ""
    if field in {"scope", "source", "metric", "limit", "finding"} and field in row:
        return row[field]
    if row["kind"] == "rate":
        with localcontext() as ctx:
            ctx.prec=65
            left,right=[Decimal(row[x+"_events"])*100/Decimal(row[x+"_n"]) for x in ("left","right")]
            def rounded(x):
                return format(x.quantize(Decimal(1).scaleb(-int(row["digits"])),rounding=ROUND_HALF_UP),"f")
            if field=="baseline":return rounded(right)+"%"
            if field=="value":return rounded(left)+"%"
            delta=left-right
            if field=="change":return ("高 " if delta>0 else "低 ")+rounded(abs(delta))+" 个百分点" if delta else "持平"
            if field=="change_en":return rounded(abs(delta))+" percentage points "+("higher" if delta>0 else "lower") if delta else "unchanged"
    if row["kind"] == "percent":
        if field in ("baseline", "value"):
            return row[field]+"%"
        delta = Decimal(row["value"])-Decimal(row["baseline"])
        n = format(abs(delta), "f")
        if field == "change":
            return ("上升 "+n+" 个百分点" if delta > 0 else
                    "下降 "+n+" 个百分点" if delta < 0 else "持平")
        if field == "change_en":
            return (n+(" percentage point" if abs(delta) == 1 else " percentage points")
                    + (" higher" if delta > 0 else " lower")) if delta else "unchanged"
    raise ValueError(f"不支持字段 {field} 或证据类型不符")


def generate(template, records, previous):
    clean, log = [], []
    used = set()
    section = "正文"
    changed = checked = 0
    for num, line in enumerate(template.splitlines(), 1):
        header = HEADER.match(line)
        if header:
            section = header[1]
        ids = list(dict.fromkeys(k for k, _ in TOKEN.findall(line)))
        raw = TOKEN.sub("", line)
        if "{{" in raw or "}}" in raw:
            raise ValueError(f"第 {num} 行标记不完整或格式错误")
        loc = f"{section}（源稿第 {num} 行）"
        if STATIC.search(raw):
            log.append(f"- **手动核查**　{loc} 存在未绑定数值，请核对原始记录。")
        if RISK.search(raw):
            log.append(f"- **措辞提示**　{loc} 涉及强结论，请核对适用范围及额外依据。")
        def fill(sheet):
            def get(m):
                i, field = m.groups()
                if i not in sheet:
                    raise ValueError(f"第 {num} 行找不到主张 {i}")
                return lookup(sheet[i], field)
            return TOKEN.sub(get, line)
        now = fill(records)
        clean.append(now)
        if not ids:
            continue
        used.update(ids)
        checked += 1
        delta = [k for k in ids if previous is not None and records[k] != previous.get(k)]
        if previous is not None and not delta:
            continue
        changed += int(bool(delta))
        log.append(f"\n### {loc}　{'、'.join(ids)}")
        if delta:
            try:
                old = fill(previous)
            except ValueError:
                old = None
            if old is not None and old != now:
                log.append(f"\n按旧证据生成　{old}")
            elif old == now:
                log.append("\n按模板生成的文字未变。依据或适用条件有更新，仍需复核。")
            else:
                log.append("\n旧版缺少相应记录或证据类型已变，请核对新增内容。")
        log.append(f"\n候选　{now}")
        for i in ids:
            r = records[i]
            if previous and i in previous and i in delta:
                before = previous[i]
                if before["kind"] == r["kind"] == "percent":
                    old_delta = Decimal(before["value"]) - Decimal(before["baseline"])
                    new_delta = Decimal(r["value"]) - Decimal(r["baseline"])
                    if (new_delta > 0, new_delta < 0) != (old_delta > 0, old_delta < 0):
                        log.append("\n**比较方向变化**　重新核对优劣、因果和跨数据集的表述。")
                fields = [f"{k}（{before.get(k,'空')} → {r.get(k,'空')}）"
                          for k in sorted(set(r)|set(before)) if before.get(k)!=r.get(k)]
                log.append("\n变动　"+"、".join(fields))
            log.append(f"\n- {i}　{r['source']}。适用范围为{r['scope']}。{r['limit']}")
            if "{{"+i+".scope}}" not in line:
                log.append("- 本行没有直接绑定范围，请确认上文或本句交代了条件。")
    if not used:
        raise ValueError("无绑定字段。请先在副本中建立主张与句子的对应关系")
    omitted = sorted(set(records)-used)
    if omitted:
        log.append("\n未在本稿引用的记录　"+"、".join(omitted))
    if previous is not None:
        removed = sorted(set(previous)-set(records))
        if removed:
            log.append("\n新版缺少的旧记录　"+"、".join(removed))
    count = f"匹配 {len(used)} 项主张，涉及 {checked} 行。"
    if previous is not None:
        count += f"证据变动影响 {changed} 行。"
    intro = "# 作者复核单\n\n"+count+"\n\n旧版和新版均按同一标记稿生成，请另与正式原稿比对。脚本仅核对已绑定字段。引文含义、范围、讨论和未绑定的表述仍需作者判断。\n"
    return "\n".join(clean)+"\n", intro+"\n".join(log)+"\n",count


def main():
    ap = ArgumentParser(description=__doc__)
    ap.add_argument("facts", type=Path)
    ap.add_argument("template", type=Path)
    ap.add_argument("--previous", type=Path)
    ap.add_argument("--out", type=Path, required=True, help="新建的输出目录")
    args = ap.parse_args()
    try:
        records = load(args.facts)
        previous = load(args.previous) if args.previous else None
        text = args.template.read_text(encoding="utf-8-sig")
        draft, report, summary = generate(text, records, previous)
        if args.out.exists():
            raise ValueError("输出目录已存在，请指定新的目录以保留现有文件")
        args.out.mkdir(parents=True,exist_ok=False)
        for name, content in [("draft.md",draft),("review.md",report)]:
            with (args.out/name).open("x",encoding="utf-8") as f:
                f.write(content)
        print(summary)
        return 0
    except (OSError,ValueError,InvalidOperation) as exc:
        print(f"生成失败。{exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
