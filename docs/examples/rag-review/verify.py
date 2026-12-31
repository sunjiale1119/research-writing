"""Recheck the public RAG example using only the Python standard library.

All inputs are comparisons or aggregate records. No private manuscript, full
source papers, external packages, network or model calls are required.
"""
import csv
import hashlib
import itertools
import json
from decimal import Decimal as D
from pathlib import Path

HERE = Path(__file__).resolve().parent
UNITS = ("Passage", "Sentence", "Proposition")
MODELS = ("SimCSE", "Contriever", "DPR", "GTR")
DATASETS = ("NQ", "TQA", "WebQ", "SQuAD", "EQ")


def check(condition, message):
    if not condition:
        raise ValueError(message)


def read_rows(name):
    with (HERE / name).open(encoding="utf-8-sig", newline="") as file:
        return list(csv.DictReader(file))


def delta(row):
    return D(row["delta_hit_pp"]), D(row["delta_em_pp"])


def main():
    report = json.loads((HERE / "results.json").read_text(encoding="utf-8"))
    for name, expected in report["public_file_sha256"].items():
        check(Path(name).name == name, "Invalid asset name")
        actual = hashlib.sha256((HERE / name).read_bytes()).hexdigest()
        check(actual == expected, f"Changed file: {name}")

    rows = read_rows("depth.csv")
    depth = {(r["model"], r["task"], r["unit"]): r for r in rows}
    check(len(rows) == 60 and set(depth) == set(itertools.product(MODELS, DATASETS, UNITS)),
          "Incomplete or duplicate depth pairs")
    for r in rows:
        hit, em = delta(r)
        check(hit > 0 and em > 0, "Depth direction")
        # A new correct answer can come from a previously unanswered hit
        # or from a new hit. Work in percentage points throughout.
        old = D(r["capacity_old_minus_gain_pp"]) + em
        lower, upper = max(0, em - old), min(em, hit)
        check((lower, upper) == (D(r["lower_pp"]), D(r["upper_pp"])) == (0, em),
              "Allocation limits")
        check(em == D(r["net_EM_gain_pp"]) and hit - em == D(r["new_hits_minus_gain_pp"]),
              "Inconsistent capacity")
    hit, em = delta(depth["GTR", "NQ", "Passage"])
    example = (100 * em / hit).quantize(D("0.1"))
    check((hit, em, example) == (D("12.1"), D("6.3"), D("52.1")), "GTR/NQ example")

    rows = read_rows("granularity.csv")
    units = list(itertools.combinations(UNITS, 2))
    keys = {(r["model"], r["task"], r["k"], (r["baseline"], r["treatment"])) for r in rows}
    check(len(rows) == 120 and keys == set(itertools.product(MODELS, DATASETS, ("5", "20"), units)),
          "Incomplete or duplicate granularity pairs")
    # Each pair of units forms a rectangle in the depth-by-unit grid.
    # Changing depth then unit must give the same delta as the reverse order.
    by_pair = {}
    for r in rows:
        model, task = r["model"], r["task"]
        unit_a, unit_b = r["baseline"], r["treatment"]
        row_field = "ref_row" if r["k"] == "5" else "test_row"
        for unit, field in ((unit_a, "ref_row"), (unit_b, "test_row")):
            check(depth[model, task, unit][row_field] == r[field], "Source row mismatch")
        by_pair[model, task, unit_a, unit_b, r["k"]] = delta(r)
    for model, task, (a, b) in itertools.product(MODELS, DATASETS, units):
        for index in (0, 1):
            left = delta(depth[model, task, a])[index] + by_pair[model, task, a, b, "20"][index]
            right = by_pair[model, task, a, b, "5"][index] + delta(depth[model, task, b])[index]
            check(left == right, "Inconsistent cross-comparison")

    summary = []
    for cutoff in map(D, ("0", "0.5", "1")):
        gains = [em for hit, em in map(delta, rows) if hit > cutoff]
        summary.append((len(gains), sum(e > 0 for e in gains), sum(e < 0 for e in gains)))
    check(summary == [(104, 102, 2), (96, 95, 1), (88, 88, 0)], "Sensitivity counts")
    replay = report["replay"]
    hashes = replay["pdf"]["raster_hashes"]
    pages = report["manuscript"]["pages"]
    check([i["page"] for i in hashes] == list(range(1, pages + 1)), "Missing replay page")
    check(all(i["original"] == i["new"] and i["equal_text"] for i in hashes), "Replay mismatch")
    print(f"Depth: {len(depth)} pairs, both metrics rose. Example upper bound: {example}%")
    print(f"Granularity: (hit gains, EM up, EM down) for >0, >0.5, >1 pp: {summary}")
    print(f"Recorded text flags and raster hashes match for {pages} pages. No PDF was rendered.")


if __name__ == "__main__":
    main()
