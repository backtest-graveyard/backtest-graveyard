"""Score TradingAgents v2 books (PREREG_V2.md): quintile ranking (2), event filter (3), risk sizing (4).

Base book = equal weight 1/N. Active weights: top quintile +2%, bottom quintile -2% (ranked by PM score), or with
--signal ratings the 5-tier tilt (Buy +2%, OW +1%, Hold 0, UW -1%, Sell -2%) as a free preview without scores.
Costs, entry and exit as in score_tilt.py / score.py.

  python3 -I score_v2.py                    # needs results/pm_scores.jsonl
  python3 -I score_v2.py --signal ratings   # free preview on the original ratings
"""
import argparse
import glob
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import yfinance as yf

sys.path.insert(0, str(Path(__file__).resolve().parent))  # python3 -I drops the script dir
import score  # noqa: E402
from score_tilt import ratios  # noqa: E402

HERE = Path(__file__).resolve().parent
LOGS = ["results/wide32_g*/decisions.jsonl", "results/cleannews_*/decisions.jsonl"]
STEP, CAP, TE_CAP, NAME_RISK = 0.02, 0.03, 0.03, 0.25
RATING_SCORE = {"Sell": 0, "Underweight": 25, "Hold": 50, "Overweight": 75, "Buy": 100}
RATING_TILT = {"Sell": -1.0, "Underweight": -0.5, "Hold": 0.0, "Overweight": 0.5, "Buy": 1.0}


def net_zero(a):
    pos, neg = a[a > 0].sum(), -a[a < 0].sum()
    if pos > neg and pos > 0:
        a[a > 0] *= neg / pos
    elif neg > pos and neg > 0:
        a[a < 0] *= pos / neg
    return a


def active(sig, mode, risk, vol, cov):
    """sig: Series ticker -> score (rank) or tilt unit (ratings). Returns active weights (sum 0)."""
    n = len(sig)
    base = 1.0 / n
    if mode == "rank":
        k = n // 5
        order = sig.sort_index().sort_values(kind="stable")  # ties -> alphabetical
        s = pd.Series(0.0, index=sig.index)
        s[order.index[-k:]] = 1.0
        s[order.index[:k]] = -1.0
    else:
        s = sig.astype(float)
    a = STEP * s
    if risk:
        a = a * (vol.median() / vol.reindex(a.index))
    a = a.clip(-CAP, CAP).clip(lower=-base)
    a = net_zero(a)
    if risk:
        contrib = a.abs() * vol.reindex(a.index)
        lim = NAME_RISK * contrib.sum()
        over = contrib > lim
        if over.any():
            a[over] *= lim / contrib[over]
            a = net_zero(a)
        c = cov.reindex(index=a.index, columns=a.index).fillna(0.0)
        te = float(np.sqrt(a @ c @ a * 252))
        if te > TE_CAP:
            a *= TE_CAP / te
    return a


def build(df, sig_col, mode, risk, px):
    rets = px.pct_change()
    W = {}
    for d, g in df.groupby("date"):
        sig = g.set_index("ticker")[sig_col]
        hist = rets.loc[:d].tail(60)[sig.index]
        a = active(sig, mode, risk, hist.std(), hist.cov())
        W[d] = 1.0 / len(sig) + a
    return pd.DataFrame(W).T.fillna(0.0).sort_index()


def run_book(df, W, cost_bp):
    r = df.pivot(index="date", columns="ticker", values="ret").reindex_like(W).fillna(0.0)
    turnover = W.diff().abs().sum(axis=1)
    turnover.iloc[0] = W.iloc[0].abs().sum()
    turnover.iloc[-1] += W.iloc[-1].abs().sum()
    return (W * r).sum(axis=1) - turnover * cost_bp / 1e4, r


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--signal", choices=["scores", "ratings"], default="scores")
    ap.add_argument("--cost-bp", type=float, default=10)
    a = ap.parse_args()

    df = score.load(sorted(f for p in LOGS for f in glob.glob(str(HERE / p))))
    df = df[df["repeat"] == 0].copy()
    df["date_s"] = df["date"].dt.strftime("%Y-%m-%d")
    if a.signal == "scores":
        sc = pd.DataFrame([json.loads(l) for l in (HERE / "results/pm_scores.jsonl").read_text().splitlines()])
        df = df.merge(sc[["ticker", "date", "score"]].rename(columns={"date": "date_s"}), on=["ticker", "date_s"],
                      how="left")
        print(f"scores: {df['score'].notna().sum()} of {len(df)}; missing -> 50")
        df["raw"] = df["score"].fillna(50).astype(float)
        mode = "rank"
    else:
        df["raw"] = df["signal"].map(RATING_TILT).fillna(0.0)
        mode = "tilt"
    ev = json.loads((HERE / "results/events.json").read_text())
    df["event"] = [ev[f"{t}|{d}"]["event"] for t, d in zip(df["ticker"], df["date_s"])]
    neutral = 50.0 if mode == "rank" else 0.0
    df = df.sort_values(["ticker", "date"])
    df["evsig"] = df["raw"].where(df["event"]).groupby(df["ticker"]).ffill().fillna(neutral)
    print(f"cells: {len(df)}, tickers {df['ticker'].nunique()}, weeks {df['date'].nunique()}; event filter runs "
          f"{df['event'].mean():.0%} of cells")

    df = score.forward_returns(df.reset_index(drop=True)).dropna(subset=["ret"]).reset_index(drop=True)
    df["alpha"] = df["ret"] - df["spy"]
    tickers = sorted(df["ticker"].unique())
    px = yf.download(tickers, start=df["date"].min() - pd.Timedelta(days=120), end=df["date"].max()
                     + pd.Timedelta(days=1), auto_adjust=True, progress=False)["Close"]

    flat = df.assign(zero=neutral)
    W0 = build(flat.assign(zero=0.0), "zero", "tilt", False, px)  # B&H: zero active weight in any mode
    bh, r = run_book(df, W0, a.cost_bp)
    books = {"Equal-weight B&H": (bh, W0)}
    for name, col, risk in [("v2 signal only", "raw", False), ("+ events", "evsig", False),
                            ("+ risk sizing", "raw", True), ("v2 full (all three)", "evsig", True)]:
        W = build(df, col, mode, risk, px)
        books[name] = (run_book(df, W, a.cost_bp)[0], W)

    print(f"\n{'book':22s} {'total':>7s} {'sharpe':>6s} {'mdd':>6s} {'MAR':>6s} {'sortino':>7s} {'TE':>6s}")
    for name, (net, W) in books.items():
        s = ratios(net)
        te = (net - bh).std() * np.sqrt(52)
        print(f"{name:22s} {s['total']:+7.2%} {s['sharpe']:6.2f} {s['mdd']:6.1%} {s['mar']:6.2f} {s['sortino']:7.2f}"
              f" {te:6.2%}")

    full, Wf = books["v2 full (all three)"]
    t, b = ratios(full)["total"], ratios(bh)["total"]
    rng = np.random.default_rng(42)
    perm = []
    for _ in range(500):
        p = df.assign(perm=rng.permutation(df["raw"].values))
        p = p.sort_values(["ticker", "date"])
        p["pev"] = p["perm"].where(p["event"]).groupby(p["ticker"]).ffill().fillna(neutral)
        perm.append(ratios(run_book(df, build(p.sort_index(), "pev", mode, True, px), a.cost_bp)[0])["total"])
    pct = float(np.mean(np.array(perm) < t))
    rho = df["evsig"].corr(df["alpha"], method="spearman")
    idx = np.arange(len(df))
    boots = [df["evsig"].iloc[s].corr(df["alpha"].iloc[s], method="spearman")
             for s in (rng.choice(idx, len(idx)) for _ in range(2000))]
    lo, hi = np.nanpercentile(boots, [2.5, 97.5])
    contrib = ((Wf - W0) * r).sum()
    top = contrib.idxmax()
    share = contrib[top] / contrib[contrib > 0].sum() if (contrib > 0).any() else np.nan
    keep = df["ticker"] != top
    d4 = df[keep].reset_index(drop=True)
    t4 = ratios(run_book(d4, build(d4, "evsig", mode, True, px), a.cost_bp)[0])["total"]
    b4 = ratios(run_book(d4, build(d4.assign(zero=0.0), "zero", "tilt", False, px), a.cost_bp)[0])["total"]

    print("\npre-registered criteria for v2 full (ALL must pass; this window is EXPLORATORY)")
    print(f"  1 beats B&H net of costs            {'PASS' if t > b else 'FAIL'}  {t:+.2%} vs {b:+.2%}")
    print(f"  2 beats >=95% of shuffled signals    {'PASS' if pct >= 0.95 else 'FAIL'}  beats {pct:.0%}")
    print(f"  3 signal->alpha Spearman CI > 0      {'PASS' if lo > 0 else 'FAIL'}  rho {rho:+.3f} [{lo:+.3f}, {hi:+.3f}]")
    print(f"  4 beats B&H without top contributor  {'PASS' if t4 > b4 else 'FAIL'}  without {top}: {t4:+.2%} vs {b4:+.2%}")
    print(f"  5 top name <= 25% of positive active {'PASS' if share <= 0.25 else 'FAIL'}  {top} {share:.0%}")
    s = (contrib * 1e4).sort_values()
    print("\nactive return by ticker (bp): " + ", ".join(f"{k} {v:+.0f}" for k, v in s.tail(5)[::-1].items())
          + " | " + ", ".join(f"{k} {v:+.0f}" for k, v in s.head(5).items()))


if __name__ == "__main__":
    main()
