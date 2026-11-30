#!/usr/bin/env python3
"""Generate controllable synthetic time series for minimal experiments, with an oracle forecast.

Model (per channel c, time t):
    y[t, c] = level[t, c] + trend * t + season(t) + regime(t) + s[t, c]
    s[t]    = sum_k A_k s[t-k] + sigma(t) * e[t]          (VAR(p) stochastic part)

  * --ar a1,a2,...        own autoregressive coefficients, applied to every channel
  * --cause SRC:DST:LAG:COEF   channel SRC drives channel DST at the given lag (repeatable);
                          this gives a KNOWN causal structure for causal-discovery tests
  * --drift-mean D        level follows a random walk with step std D (stochastic mean drift)
  * --drift-var V         noise std grows linearly: sigma(t) = noise * (1 + V * t)
  * --regime-every R, --regime-shift S   every R steps the mean jumps by +S / -S alternately
  * --noise-type gaussian|student (unit variance), --noise-df for the student-t

Oracle (--oracle-horizon H): the conditional expectation of y[t+H] given everything up to t,
computed with the TRUE parameters, the true latent level and the known deterministic schedule
(trend, season, regime jumps). It is an upper bound no real model can reach; use it to report
excess risk = model error - oracle error. Column oracle_h{H}_c{c} at row t holds the forecast
for y[t] made at time t-H.

Examples:
  python synthetic_ts.py --n 5000 --ar 0.6,-0.2 --drift-mean 0.01 --oracle-horizon 24 --out drift.csv
  python synthetic_ts.py --n 5000 --channels 2 --ar 0.5 --cause 0:1:3:0.5 --out cause.csv

Requires numpy.
"""
import argparse
import csv
import json
import sys

try:
    import numpy as np
except ImportError:
    sys.stderr.write("synthetic_ts.py 需要 numpy：pip install numpy\n")
    sys.exit(2)

BURN_IN = 500  # discard the start of the stochastic part so it is close to its stationary regime


def parse_args():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--n", type=int, default=5000, help="序列长度")
    p.add_argument("--channels", type=int, default=1)
    p.add_argument("--ar", default="", help="自回归系数，逗号分隔，如 0.6,-0.2")
    p.add_argument("--cause", action="append", default=[], help="SRC:DST:LAG:COEF，可重复")
    p.add_argument("--trend", type=float, default=0.0, help="确定性线性趋势斜率")
    p.add_argument("--season-period", type=int, default=0)
    p.add_argument("--season-amp", type=float, default=0.0)
    p.add_argument("--drift-mean", type=float, default=0.0, help="水平随机游走的步长标准差")
    p.add_argument("--drift-var", type=float, default=0.0, help="噪声标准差的线性增长率")
    p.add_argument("--regime-every", type=int, default=0)
    p.add_argument("--regime-shift", type=float, default=0.0)
    p.add_argument("--noise", type=float, default=1.0, help="噪声标准差")
    p.add_argument("--noise-type", choices=["gaussian", "student"], default="gaussian")
    p.add_argument("--noise-df", type=float, default=5.0, help="t 分布自由度（需 > 2）")
    p.add_argument("--oracle-horizon", type=int, default=0, help="输出理想 H 步预测；0 表示不输出")
    p.add_argument("--seed", type=int, default=0)
    p.add_argument("--out", required=True, help="输出 CSV")
    p.add_argument("--meta", default="", help="参数与理想解误差的 JSON（默认 <out>.json）")
    return p.parse_args()


def build_var(args):
    own = [float(x) for x in args.ar.split(",") if x.strip()] if args.ar else []
    links = []
    for spec in args.cause:
        try:
            src, dst, lag, coef = spec.split(":")
            links.append((int(src), int(dst), int(lag), float(coef)))
        except ValueError:
            sys.stderr.write(f"--cause 格式应为 SRC:DST:LAG:COEF：{spec}\n")
            sys.exit(2)
    order = max([len(own)] + [lag for _, _, lag, _ in links] + [0])
    C = args.channels
    A = np.zeros((max(order, 1), C, C))
    for k, a in enumerate(own):
        A[k] += np.eye(C) * a
    for src, dst, lag, coef in links:
        if not (0 <= src < C and 0 <= dst < C and lag >= 1):
            sys.stderr.write(f"--cause 中的通道或滞后无效：{src}:{dst}:{lag}\n")
            sys.exit(2)
        A[lag - 1, dst, src] += coef
    return A, order, links


def spectral_radius(A):
    p, C, _ = A.shape
    companion = np.zeros((p * C, p * C))
    companion[:C, :] = np.concatenate(list(A), axis=1)
    if p > 1:
        companion[C:, :-C] = np.eye((p - 1) * C)
    return float(np.max(np.abs(np.linalg.eigvals(companion))))


def draw_noise(rng, args, size):
    if args.noise_type == "gaussian":
        return rng.standard_normal(size)
    if args.noise_df <= 2:
        sys.stderr.write("--noise-df 必须大于 2，才能把 t 分布缩放到单位方差\n")
        sys.exit(2)
    return rng.standard_t(args.noise_df, size) / np.sqrt(args.noise_df / (args.noise_df - 2))


def main():
    args = parse_args()
    rng = np.random.default_rng(args.seed)
    n, C = args.n, args.channels
    A, order, links = build_var(args)
    p = A.shape[0]
    radius = spectral_radius(A)
    if radius >= 1:
        sys.stderr.write(f"警告：VAR 伴随矩阵谱半径 = {radius:.3f} ≥ 1，随机部分不平稳，会发散。\n")

    total = n + BURN_IN
    t_all = np.arange(total) - BURN_IN  # observed time index starts at 0 after burn-in
    sigma = args.noise * (1.0 + args.drift_var * np.clip(t_all, 0, None))
    eps = draw_noise(rng, args, (total, C)) * sigma[:, None]
    s = np.zeros((total, C))
    for t in range(total):
        acc = eps[t].copy()
        for k in range(p):
            if t - k - 1 >= 0:
                acc += A[k] @ s[t - k - 1]
        s[t] = acc
    s_full, s = s, s[BURN_IN:]

    t = np.arange(n)
    level = np.cumsum(rng.standard_normal((n, C)) * args.drift_mean, axis=0) if args.drift_mean > 0 else np.zeros((n, C))
    deterministic = args.trend * t
    if args.season_period > 0:
        deterministic = deterministic + args.season_amp * np.sin(2 * np.pi * t / args.season_period)
    regime = np.zeros(n)
    if args.regime_every > 0:
        jumps = t // args.regime_every
        regime = np.where(jumps % 2 == 1, args.regime_shift, 0.0)
    y = level + (deterministic + regime)[:, None] + s

    columns = {"t": t}
    for c in range(C):
        columns[f"y{c}"] = y[:, c]

    oracle_mse = {}
    H = args.oracle_horizon
    if H > 0:
        # state[i] holds s at origins i, i-1, ..., i-p+1 for every origin i (vectorised over origins)
        # burn-in samples supply the history for the earliest origins
        state = np.zeros((n, p, C))
        for k in range(p):
            state[:, k, :] = s_full[BURN_IN - k: BURN_IN - k + n]
        for _ in range(H):
            nxt = np.einsum("kij,okj->oi", A, state)
            state = np.concatenate([nxt[:, None, :], state[:, :-1, :]], axis=1)
        s_hat = state[:, 0, :]  # forecast of s[i+H] made at origin i
        det_future = np.zeros(n)
        valid = np.arange(n - H)
        det_future[valid] = (deterministic + regime)[valid + H]
        forecast_at_origin = level + det_future[:, None] + s_hat  # level is a martingale: E[level_{i+H}] = level_i
        aligned = np.full((n, C), np.nan)
        aligned[H:] = forecast_at_origin[: n - H]
        for c in range(C):
            columns[f"oracle_h{H}_c{c}"] = aligned[:, c]
            err = y[H:, c] - aligned[H:, c]
            oracle_mse[f"c{c}"] = float(np.mean(err ** 2))

    with open(args.out, "w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        names = list(columns)
        writer.writerow(names)
        for i in range(n):
            writer.writerow([int(columns["t"][i])] + [f"{columns[k][i]:.6f}" for k in names[1:]])

    meta = {k: v for k, v in vars(args).items()}
    meta.update({"var_order": order, "spectral_radius": radius, "causal_links": links,
                 "oracle_mse": oracle_mse, "burn_in": BURN_IN})
    meta_path = args.meta or args.out + ".json"
    with open(meta_path, "w", encoding="utf-8") as handle:
        json.dump(meta, handle, ensure_ascii=False, indent=2)

    print(f"已写入 {args.out}（{n} 行，{C} 个通道）与 {meta_path}")
    print(f"VAR 阶数 {order}，谱半径 {radius:.3f}")
    if oracle_mse:
        print("理想 {}-步预测 MSE：".format(H) + "，".join(f"{k}={v:.4f}" for k, v in oracle_mse.items()))


if __name__ == "__main__":
    main()
