"""Score TradingAgents decisions against the dumb baselines. Rules are pre-registered in DESIGN.md.

Entry = first close AFTER the Friday decision date (the Monday close), exit = 5 trading days later,
matching the framework's own settlement (memory/settlement.py). Alpha = stock return - SPY return.
Position map: Buy/Overweight = long, Hold = flat, Underweight/Sell = flat (long-only, the way a
retail viewer would run it); --allow-short maps them to short instead. 10 bp per side on any trade.

  python3 score.py results/clean55_*/decisions.jsonl [--allow-short] [--cost-bp 10]
"""
import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd
import yfinance as yf

HOLD = 5
LONG = {"Buy", "Overweight"}
SHORT = {"Sell", "Underweight"}


def load(paths):
    df = pd.DataFrame([json.loads(l) for p in paths for l in Path(p).read_text().splitlines()])
    df["date"] = pd.to_datetime(df["date"])
    return df


def forward_returns(df):
    tickers = sorted(set(df["ticker"]) | {"SPY"})
    start, end = df["date"].min() - pd.Timedelta(days=60), df["date"].max() + pd.Timedelta(days=20)
    px = yf.download(tickers, start=start, end=end, auto_adjust=True, progress=False)["Close"]
    rows = []
    for _, r in df.iterrows():
        idx = px.index.searchsorted(r["date"], side="right")  # first close after the decision date
        if idx + HOLD >= len(px.index):
            rows.append((np.nan, np.nan, np.nan))
            continue
        e, x = px.index[idx], px.index[idx + HOLD]
        ret = px.at[x, r["ticker"]] / px.at[e, r["ticker"]] - 1
        spy = px.at[x, "SPY"] / px.at[e, "SPY"] - 1
        # 20-day SMA on the decision date (information available at the decision close)
        hist = px[r["ticker"]].loc[: r["date"]]
        sma_up = float(hist.iloc[-1] > hist.tail(20).mean())
        rows.append((ret, spy, sma_up))
    df[["ret", "spy", "sma_up"]] = rows
    return df


def trade_costs(pos, df, cost_bp):
    """Cost per decision, charged only when the position changes: entry if last week's position for the same
    ticker and repeat differs, exit if next week's does. Holding through consecutive weeks pays nothing extra
    (fix 2026-10-31: the first version charged a round trip every week, which billed buy & hold 15 round trips)."""
    key = [df["ticker"], df.get("repeat", pd.Series(0, index=df.index))]
    order = df["date"]
    p = pd.Series(pos, index=df.index)
    s = pd.DataFrame({"p": p, "d": order, "t": key[0], "r": key[1]}).sort_values(["t", "r", "d"])
    g = s.groupby(["t", "r"])["p"]
    prev, nxt = g.shift().fillna(0), g.shift(-1).fillna(0)
    c = (np.abs(s["p"] - prev) + np.abs(nxt - s["p"])).where(s["p"] != 0, 0) * cost_bp / 1e4
    return c.reindex(df.index)


def strategy_stats(pos, df, cost_bp):
    """pos: +1/0/-1 per decision. Each decision is one 5-day bet; costs only on position changes."""
    gross = pos * df["ret"]
    net = gross - trade_costs(pos, df, cost_bp)
    alpha = net - np.abs(pos) * df["spy"]  # alpha vs holding SPY with the same exposure
    # Equal-weight book: average across tickers each week, compound weeks (weeks don't overlap).
    weekly = net.groupby(df["date"]).mean()
    curve = (1 + weekly).cumprod()
    sharpe = weekly.mean() / weekly.std() * np.sqrt(52) if weekly.std() > 0 else np.nan
    mdd = (curve / curve.cummax() - 1).min()
    return dict(n_bets=int((pos != 0).sum()), exposure=float(np.abs(pos).mean()),
                total=float(curve.iloc[-1] - 1), sharpe=float(sharpe), mdd=float(mdd),
                mean_alpha_bp=float(alpha[pos != 0].mean() * 1e4) if (pos != 0).any() else np.nan)


def bootstrap_ci(x, n=5000, seed=0):
    x = np.asarray(x.dropna())
    if len(x) < 5:
        return (np.nan, np.nan)
    rng = np.random.default_rng(seed)
    m = rng.choice(x, size=(n, len(x))).mean(axis=1)
    return tuple(np.percentile(m, [2.5, 97.5]))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("log", nargs="+", help="one or more decisions.jsonl files, pooled")
    ap.add_argument("--allow-short", action="store_true")
    ap.add_argument("--cost-bp", type=float, default=10)
    a = ap.parse_args()

    df = load(a.log)
    n_all = len(df)
    bad = df["signal"].isin(["REVIEW", "ERROR"])
    print(f"decisions: {n_all}  REVIEW/ERROR: {int(bad.sum())} (counted as flat, not dropped)")
    df = forward_returns(df).dropna(subset=["ret"]).reset_index(drop=True)
    df["alpha"] = df["ret"] - df["spy"]

    print("\nby rating: n, hit rate (alpha>0), mean 5d alpha bp, 95% CI")
    for sig, g in df.groupby("signal"):
        lo, hi = bootstrap_ci(g["alpha"])
        print(f"  {sig:12s} {len(g):4d}  {(g['alpha'] > 0).mean():5.1%}  {g['alpha'].mean() * 1e4:+7.1f}"
              f"  [{lo * 1e4:+.0f}, {hi * 1e4:+.0f}]")

    short = -1 if a.allow_short else 0
    ta = df["signal"].map(lambda s: 1 if s in LONG else (short if s in SHORT else 0)).astype(float)
    strategies = {
        "TradingAgents": ta,
        "Always long (buy & hold)": pd.Series(1.0, index=df.index),
        "SMA20 trend": df["sma_up"].astype(float),
    }
    rng = np.random.default_rng(42)
    coin = [strategy_stats(pd.Series(rng.integers(0, 2, len(df)), index=df.index, dtype=float), df, a.cost_bp)
            for _ in range(500)]
    print(f"\nportfolio (equal-weight, weekly, {a.cost_bp:.0f} bp/side)")
    print(f"  {'strategy':26s} {'bets':>5s} {'expo':>5s} {'total':>7s} {'sharpe':>6s} {'mdd':>7s} {'alpha bp':>8s}")
    for name, pos in strategies.items():
        s = strategy_stats(pos, df, a.cost_bp)
        print(f"  {name:26s} {s['n_bets']:5d} {s['exposure']:5.0%} {s['total']:+7.1%} {s['sharpe']:6.2f}"
              f" {s['mdd']:7.1%} {s['mean_alpha_bp']:+8.1f}")
    tot = np.array([c["total"] for c in coin])
    print(f"  {'Coin flip (500 runs)':26s} median {np.median(tot):+.1%}, 95% band [{np.percentile(tot, 2.5):+.1%},"
          f" {np.percentile(tot, 97.5):+.1%}]  -> TradingAgents beats {np.mean(tot < strategy_stats(ta, df, a.cost_bp)['total']):.0%} of coins")

    if "cost_usd" in df:
        print(f"\nLLM spend: ${df['cost_usd'].sum():.2f} total, ${df['cost_usd'].mean():.3f}/decision")


if __name__ == "__main__":
    main()
