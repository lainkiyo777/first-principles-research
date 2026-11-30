#!/usr/bin/env python3
"""Summarise multi-seed results and compare two methods with paired statistics.

Input: a CSV in long format, one row per (method, seed[, dataset]) with a metric column.

  method,seed,dataset,mse
  ours,0,ETTh1,0.401
  base,0,ETTh1,0.410
  ...

Examples:
  python stats_check.py results.csv --value mse
  python stats_check.py results.csv --value mse --by dataset --a ours --b base
  python stats_check.py results.csv --value acc --higher-better --a ours --b base --threshold 0.5

What it reports:
  * per method (and per --by group): n, mean, std, min, max
  * paired comparison A vs B on matching (group, seed): mean improvement of A over B,
    95% CI (Student t interval up to 30 pairs, percentile bootstrap above),
    share of seeds where A is better, improvement / std(B across seeds)
  * a verdict against an optional pre-registered threshold:
      CI lower bound > threshold -> meets criterion
      CI upper bound < threshold -> does not meet criterion
      otherwise                  -> inconclusive
  * the number of distinct methods in the file (variants tried)

Improvement is always oriented so that positive means "A is better".
Requires numpy. Uses scipy for an optional Wilcoxon test if installed.
"""
import argparse
import csv
import json
import sys
from collections import defaultdict

try:
    import numpy as np
except ImportError:
    sys.stderr.write("stats_check.py 需要 numpy：pip install numpy\n")
    sys.exit(2)

MIN_SEEDS = 3  # the smallest number of seeds with which a variance can be estimated at all


def read_rows(path, args):
    with open(path, newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        missing = [c for c in (args.method_col, args.seed_col, args.value) if c not in (reader.fieldnames or [])]
        if args.by and args.by not in (reader.fieldnames or []):
            missing.append(args.by)
        if missing:
            sys.stderr.write(f"CSV 缺少列：{', '.join(missing)}；现有列：{reader.fieldnames}\n")
            sys.exit(2)
        rows = []
        for line_no, row in enumerate(reader, start=2):
            try:
                value = float(row[args.value])
            except ValueError:
                sys.stderr.write(f"第 {line_no} 行的 {args.value} 不是数字：{row[args.value]!r}\n")
                sys.exit(2)
            rows.append({
                "method": row[args.method_col],
                "seed": row[args.seed_col],
                "group": row[args.by] if args.by else "all",
                "value": value,
            })
    return rows


def summarise(rows):
    table = defaultdict(list)
    for r in rows:
        table[(r["group"], r["method"])].append(r["value"])
    out = []
    for (group, method), values in sorted(table.items()):
        arr = np.asarray(values)
        out.append({
            "group": group, "method": method, "n": int(arr.size),
            "mean": float(arr.mean()), "std": float(arr.std(ddof=1)) if arr.size > 1 else float("nan"),
            "min": float(arr.min()), "max": float(arr.max()),
        })
    return out


# Student t 0.975 quantiles for df = 1..29. With few seeds the percentile bootstrap is far too
# narrow (about 75% real coverage at 3 pairs, 83% at 5), so small samples use the t interval.
T_975 = [12.706, 4.303, 3.182, 2.776, 2.571, 2.447, 2.365, 2.306, 2.262, 2.228,
         2.201, 2.179, 2.160, 2.145, 2.131, 2.120, 2.110, 2.101, 2.093, 2.086,
         2.080, 2.074, 2.069, 2.064, 2.060, 2.056, 2.052, 2.048, 2.045]


def mean_ci(diffs, n_boot, rng):
    """95% CI of the mean improvement and the method used ("t" or "bootstrap")."""
    if diffs.size < 2:
        return float("nan"), float("nan"), ""
    df = diffs.size - 1
    if df <= len(T_975):
        half = T_975[df - 1] * diffs.std(ddof=1) / np.sqrt(diffs.size)
        return float(diffs.mean() - half), float(diffs.mean() + half), "t"
    idx = rng.integers(0, diffs.size, size=(n_boot, diffs.size))
    means = diffs[idx].mean(axis=1)
    return float(np.quantile(means, 0.025)), float(np.quantile(means, 0.975)), "bootstrap"


def paired(rows, a, b, higher_better, n_boot, threshold, rng):
    values = {}
    for r in rows:
        key = (r["group"], r["method"], r["seed"])
        if key in values:
            sys.stderr.write(f"同一 (组, 方法, 种子) 出现多次：{key}。"
                             "如果文件里有多个数据集，请用 --by 指定分组列。\n")
            sys.exit(2)
        values[key] = r["value"]
    groups = sorted({r["group"] for r in rows})
    results = []
    pooled = []
    for group in groups + (["(合并)"] if len(groups) > 1 else []):
        diffs, b_vals = [], []
        for (g, m, s), va in values.items():
            if m != a or (group != "(合并)" and g != group):
                continue
            vb = values.get((g, b, s))
            if vb is None:
                continue
            improvement = (va - vb) if higher_better else (vb - va)
            diffs.append(improvement)
            b_vals.append(vb)
        if not diffs:
            continue
        d = np.asarray(diffs)
        lo, hi, ci_method = mean_ci(d, n_boot, rng)
        b_std = float(np.std(b_vals, ddof=1)) if len(b_vals) > 1 else float("nan")
        item = {
            "group": group, "pairs": int(d.size),
            "mean_improvement": float(d.mean()),
            "std_improvement": float(d.std(ddof=1)) if d.size > 1 else float("nan"),
            "ci95": [lo, hi],
            "ci_method": ci_method,
            "share_a_better": float((d > 0).mean()),
            "improvement_over_seed_std": float(d.mean() / b_std) if b_std and b_std == b_std and b_std > 0 else float("nan"),
        }
        if d.size < MIN_SEEDS:
            item["verdict"] = f"配对数少于 {MIN_SEEDS}，无法估计方差：只能记为 [观察]"
        elif lo > threshold:
            item["verdict"] = f"达到判定标准（置信区间下限 > {threshold}）"
        elif hi < threshold:
            item["verdict"] = f"未达到判定标准（置信区间上限 < {threshold}）"
        else:
            item["verdict"] = "不确定：置信区间跨过判定阈值"
        try:
            from scipy.stats import wilcoxon
            if d.size >= 6 and np.any(d != 0):
                item["wilcoxon_p"] = float(wilcoxon(d).pvalue)
        except Exception:
            pass
        results.append(item)
        if group != "(合并)":
            pooled.extend(diffs)
    return results


def fmt(x):
    return "nan" if x != x else f"{x:.6g}"


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("csv")
    parser.add_argument("--value", required=True, help="指标列名")
    parser.add_argument("--method-col", default="method")
    parser.add_argument("--seed-col", default="seed")
    parser.add_argument("--by", default="", help="分组列（如 dataset）")
    parser.add_argument("--a", default="", help="待评估的方法")
    parser.add_argument("--b", default="", help="对照方法")
    parser.add_argument("--higher-better", action="store_true", help="指标越大越好（默认越小越好）")
    parser.add_argument("--threshold", type=float, default=0.0, help="事前预测中的最小有意义改进（默认 0）")
    parser.add_argument("--n-boot", type=int, default=10000, help="bootstrap 次数（配对数超过 30 时才使用 bootstrap）")
    parser.add_argument("--seed", type=int, default=0, help="bootstrap 随机种子")
    parser.add_argument("--json", action="store_true", help="以 JSON 输出")
    args = parser.parse_args()

    rows = read_rows(args.csv, args)
    rng = np.random.default_rng(args.seed)
    summary = summarise(rows)
    methods = sorted({r["method"] for r in rows})
    comparison = []
    if args.a and args.b:
        for name in (args.a, args.b):
            if name not in methods:
                sys.stderr.write(f"方法 {name!r} 不在文件中；现有：{methods}\n")
                sys.exit(2)
        comparison = paired(rows, args.a, args.b, args.higher_better, args.n_boot, args.threshold, rng)
        if not comparison:
            sys.stderr.write("没有找到可配对的 (组, 种子)。确认两种方法用了相同的种子编号。\n")
            sys.exit(2)

    if args.json:
        print(json.dumps({"summary": summary, "comparison": comparison, "variants_in_file": len(methods)},
                         ensure_ascii=False, indent=2))
        return

    print(f"文件中的方法数（尝试过的变体）：{len(methods)}")
    print("\n汇总（越小越好）" if not args.higher_better else "\n汇总（越大越好）")
    print(f"{'组':<12}{'方法':<16}{'n':>4}{'均值':>12}{'标准差':>12}{'最小':>12}{'最大':>12}")
    for s in summary:
        flag = "  ← 种子不足" if s["n"] < MIN_SEEDS else ""
        print(f"{s['group']:<12}{s['method']:<16}{s['n']:>4}{fmt(s['mean']):>12}{fmt(s['std']):>12}"
              f"{fmt(s['min']):>12}{fmt(s['max']):>12}{flag}")
    if comparison:
        print(f"\n配对比较：{args.a} 相对 {args.b}（正数表示 {args.a} 更好）")
        for c in comparison:
            print(f"- {c['group']}：配对 {c['pairs']}，平均改进 {fmt(c['mean_improvement'])}，"
                  f"95% CI（{c['ci_method']}）[{fmt(c['ci95'][0])}, {fmt(c['ci95'][1])}]，"
                  f"{args.a} 更好的比例 {c['share_a_better']:.0%}，"
                  f"改进 / 对照种子标准差 = {fmt(c['improvement_over_seed_std'])}"
                  + (f"，Wilcoxon p = {fmt(c['wilcoxon_p'])}" if "wilcoxon_p" in c else ""))
            print(f"  判定：{c['verdict']}")
        per_group = {c["verdict"].split("（")[0] for c in comparison if c["group"] != "(合并)"}
        if len(per_group) > 1:
            print("\n注意：各组判定不一致。合并结果可能掩盖了某些组上的无效或反向效应，不要只报告合并结果。")


if __name__ == "__main__":
    main()
