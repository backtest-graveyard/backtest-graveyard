"""Score TradingAgents ratings as TILTS on a fully invested book (pre-registered in PREREG_WIDE32.md).

Every ticker is held every week. Rating -> raw weight: Buy 1.5, Overweight 1.25, Hold 1.0, Underweight 0.75,
Sell 0. Raw weights are normalized each week to sum to 100%, so the book is always fully invested and never
levered. Benchmark: equal-weight buy & hold of the same tickers. Costs: cost_bp per side on every change in a
ticker's weight (entry in week 1, exit after the last week). Prices and entry/exit timing are as in score.py.

  python3 -I score_tilt.py results/wide32_*/decisions.jsonl
"""
import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))  # python3 -I drops the script dir
import score  # noqa: E402

TILT = {"Buy": 1.5, "Overweight": 1.25, "Hold": 1.0, "Underweight": 0.75, "Sell": 0.0}
RANK = {"Sell": -2, "Underweight": -1, "Hold": 0, "Overweight": 1, "Buy": 2}


def book(df, raw, cost_bp):
    """raw: Series of raw weights aligned to df. Returns weekly net returns and the weight matrix."""
    w = pd.DataFrame({"date": df["date"], "ticker": df["ticker"], "w": raw}).pivot(
        index="date", columns="ticker", values="w").fillna(0.0)
    w = w.div(w.sum(axis=1).replace(0, np.nan), axis=0).fillna(0.0)
    r = df.pivot(index="date", columns="ticker", values="ret").reindex_like(w).fillna(0.0)
    turnover = w.diff().abs().sum(axis=1)
    turnover.iloc[0] = w.iloc[0].abs().sum()
    turnover.iloc[-1] += w.iloc[-1].abs().sum()  # exit after the last week
    net = (w * r).sum(axis=1) - turnover * cost_bp / 1e4
    return net, w, r


def ratios(weekly):
    curve = (1 + weekly).cumprod()
    tot, n = curve.iloc[-1] - 1, len(weekly)
    mdd = (curve / curve.cummax() - 1).min()
    cagr = (1 + tot) ** (52 / n) - 1
    down = np.sqrt((np.minimum(weekly, 0) ** 2).mean())
    return dict(total=tot, sharpe=weekly.mean() / weekly.std() * np.sqrt(52), mdd=mdd,
                mar=cagr / abs(mdd) if mdd < 0 else np.nan,
                sortino=weekly.mean() / down * np.sqrt(52) if down > 0 else np.nan)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("log", nargs="+")
    ap.add_argument("--cost-bp", type=float, default=10)
    a = ap.parse_args()

    df = score.load(a.log)
    df = df[df["repeat"] == 0]
    print(f"decisions: {len(df)}  tickers: {df['ticker'].nunique()}  weeks: {df['date'].nunique()}  "
          f"REVIEW/ERROR: {int(df['signal'].isin(['REVIEW', 'ERROR']).sum())} (weight 1.0 = Hold)")
    df = score.forward_returns(df.reset_index(drop=True)).dropna(subset=["ret"]).reset_index(drop=True)
    df["alpha"] = df["ret"] - df["spy"]
    raw = df["signal"].map(TILT).fillna(1.0)
    print("ratings:", df["signal"].value_counts().to_dict())

    tilt_net, w, r = book(df, raw, a.cost_bp)
    bh_net, w0, _ = book(df, pd.Series(1.0, index=df.index), a.cost_bp)
    t, b = ratios(tilt_net), ratios(bh_net)
    print(f"\n{'book':22s} {'total':>7s} {'sharpe':>6s} {'mdd':>6s} {'MAR':>6s} {'sortino':>7s}")
    for name, s in [("Tilt (TradingAgents)", t), ("Equal-weight B&H", b)]:
        print(f"{name:22s} {s['total']:+7.2%} {s['sharpe']:6.2f} {s['mdd']:6.1%} {s['mar']:6.2f} {s['sortino']:7.2f}")

    # 1. beats buy & hold on total return net of costs
    c1 = t["total"] > b["total"]
    # 2. permutation null: the same ratings shuffled across cells, 500 times
    rng = np.random.default_rng(42)
    perm = np.array([ratios(book(df, pd.Series(rng.permutation(raw.values), index=df.index), a.cost_bp)[0])["total"]
                     for _ in range(500)])
    pct = float(np.mean(perm < t["total"]))
    c2 = pct >= 0.95
    # 3. rating predicts next-week alpha: Spearman > 0 with a bootstrap CI excluding 0
    rk = df["signal"].map(RANK).fillna(0)
    rho = rk.corr(df["alpha"], method="spearman")
    idx = np.arange(len(df))
    boots = [rk.iloc[s].corr(df["alpha"].iloc[s], method="spearman")
             for s in (rng.choice(idx, len(idx)) for _ in range(2000))]
    lo, hi = np.nanpercentile(boots, [2.5, 97.5])
    c3 = lo > 0
    # 4. still beats B&H with the largest single contributor to active return removed
    active = ((w - w0) * r).sum()
    top = active.idxmax()
    keep = df["ticker"] != top
    t4 = ratios(book(df[keep].reset_index(drop=True), raw[keep].reset_index(drop=True), a.cost_bp)[0])["total"]
    b4 = ratios(book(df[keep].reset_index(drop=True), pd.Series(1.0, index=range(int(keep.sum()))), a.cost_bp)[0])["total"]
    c4 = t4 > b4

    print("\npre-registered criteria (ALL must pass)")
    print(f"  1 tilt beats B&H net of costs        {'PASS' if c1 else 'FAIL'}  {t['total']:+.2%} vs {b['total']:+.2%}")
    print(f"  2 beats >=95% of shuffled ratings     {'PASS' if c2 else 'FAIL'}  beats {pct:.0%}")
    print(f"  3 rating->alpha Spearman CI > 0       {'PASS' if c3 else 'FAIL'}  rho {rho:+.3f} [{lo:+.3f}, {hi:+.3f}]")
    print(f"  4 beats B&H without top contributor   {'PASS' if c4 else 'FAIL'}  without {top}: {t4:+.2%} vs {b4:+.2%}")
    print("\nactive return by ticker (bp, top/bottom 5):")
    s = (active * 1e4).sort_values()
    print("  " + ", ".join(f"{k} {v:+.0f}" for k, v in s.tail(5)[::-1].items()))
    print("  " + ", ".join(f"{k} {v:+.0f}" for k, v in s.head(5).items()))
    if "cost_usd" in df:
        print(f"\nLLM spend: ${df['cost_usd'].sum():.2f}")


if __name__ == "__main__":
    main()
