#!/usr/bin/env python3
"""
backtest_supertrend.py — Honest kill-test of the Supertrend indicator, for The Backtest Graveyard (Ep26).

THE BELIEF (implemented faithfully, taken at face value):
  Supertrend, TradingView's built-in trend indicator, draws a line that sits under the price
  in an uptrend (green) and over it in a downtrend (red). The line is the midpoint of the day's
  range, (high + low) / 2, pushed away by a multiple of the Average True Range, and it only ever
  ratchets toward the price, never away, until the close crosses it and it flips sides.
  The trade: green = own it, red = get out. TradingView defaults: ATR length 10, factor 3.

IMPLEMENTATION (matches Pine's ta.supertrend):
  hl2 = (high + low) / 2;  ATR = Wilder's RMA of true range over 10 bars
  basic upper/lower = hl2 ± 3·ATR
  final lower band rises only (resets if the prior close fell below it); final upper band
  falls only (resets if the prior close rose above it)
  trend flips up when the close crosses above the final upper band, down when it crosses
  below the final lower band.

MECHANICS (no lookahead, same engine as the Ep25 200-day test):
  * Signal at day t's close, trade at the NEXT close. Same-close shown as a sensitivity.
  * Out = T-bills (13-week rate, Yahoo ^IRX), not 0%.
  * Costs one-way per switch: 5 bps for ETFs and stocks, 25 bps for Bitcoin.
  * ETF/stock returns are total return (adjusted close); the indicator uses the plain
    split-adjusted high/low/close, as on any chart.

MARKETS:
  * SPY (1993-), QQQ (1999-), Bitcoin (2014-): no survivorship issue.
  * Secondary: the channel's 55 large US stocks (same list as the RSI-2 / MACD tests),
    2010-2026. These are TODAY's large caps, so this leg is survivorship-biased in favour
    of both Supertrend and buy-and-hold; it's used only for "how often did Supertrend beat
    holding the same stock", never as a headline return.

DATA: Yahoo Finance via yfinance. RESEARCH ONLY, places no orders, PII-clean.
Ranked by MAR = CAGR / MaxDD% (channel standard). Bar to pass: MAR>=0.5 AND Sortino>=1.0.

Usage:
  python3 backtest_supertrend.py            # full run + kill-test battery + curve_data.json
  python3 backtest_supertrend.py --refresh  # re-fetch data
  python3 backtest_supertrend.py --refresh --end 2026-10-22 --btc-end 2026-10-21
                                            # re-fetch, truncated to the published window
Every run also writes the full closed-trade list per market to trades_spy.csv / trades_qqq.csv /
trades_btc.csv (entry, exit, net return after costs, calendar days held).
"""

import argparse
import csv
import json
import math
import pickle
import warnings
from datetime import date, datetime
from pathlib import Path

import numpy as np
import pandas as pd

warnings.filterwarnings("ignore")

BASE_DIR = Path(__file__).resolve().parent
CACHE = BASE_DIR / "scratchpad_supertrend_data.pkl"
ATR_N, FACTOR = 10, 3.0
MAIN = {"SPY": ("SPY", 5.0, 252), "QQQ": ("QQQ", 5.0, 252), "BTC": ("BTC-USD", 25.0, 365)}
STOCKS = [
    "AAPL", "MSFT", "NVDA", "AMZN", "GOOGL", "META", "TSLA", "AVGO", "JPM", "V",
    "MA", "UNH", "HD", "PG", "JNJ", "XOM", "CVX", "LLY", "ABBV", "MRK",
    "PEP", "KO", "COST", "WMT", "BAC", "WFC", "CRM", "ADBE", "NFLX", "AMD",
    "INTC", "CSCO", "ORCL", "QCOM", "TXN", "HON", "GE", "CAT", "BA", "DIS",
    "VZ", "T", "CMCSA", "NKE", "MCD", "PFE", "TMO", "ABT", "ACN", "LIN",
    "AMGN", "IBM", "GS", "MS", "LOW",
]
STOCK_START = "2010-01-01"


# ─────────────────────────── data ────────────────────────────────────────────
def _yahoo(tk, start=None):
    import yfinance as yf
    t = yf.Ticker(tk)
    h = t.history(period="max", auto_adjust=False) if start is None else t.history(start=start, auto_adjust=False)
    if h.empty:
        raise RuntimeError(f"Yahoo returned nothing for {tk}")
    h.index = pd.DatetimeIndex(h.index.tz_localize(None).normalize())
    return h[["Open", "High", "Low", "Close", "Adj Close"]].rename(columns=str.lower).rename(
        columns={"adj close": "adj"})


def load(refresh=False):
    if CACHE.exists() and not refresh:
        return pickle.loads(CACHE.read_bytes())
    blob = {"main": {k: _yahoo(v[0]) for k, v in MAIN.items()}, "irx": _yahoo("^IRX")["close"],
            "stocks": {}, "fetched": datetime.now().isoformat(timespec="minutes")}
    for s in STOCKS:
        try:
            blob["stocks"][s] = _yahoo(s, start="2008-06-01")
        except Exception as e:  # noqa: BLE001
            print("  skip", s, e)
    CACHE.write_bytes(pickle.dumps(blob))
    return blob


# ─────────────────────────── indicator ───────────────────────────────────────
def supertrend(df, n=ATR_N, factor=FACTOR):
    """Returns (trend Series of +1/-1, line Series). Pine ta.supertrend semantics."""
    h, l, c = df["high"].values, df["low"].values, df["close"].values
    tr = np.maximum(h - l, np.maximum(np.abs(h - np.r_[np.nan, c[:-1]]), np.abs(l - np.r_[np.nan, c[:-1]])))
    tr[0] = h[0] - l[0]
    atr = np.full(len(c), np.nan)
    atr[n - 1] = tr[:n].mean()
    for i in range(n, len(c)):
        atr[i] = (atr[i - 1] * (n - 1) + tr[i]) / n
    hl2 = (h + l) / 2
    up, dn = hl2 - factor * atr, hl2 + factor * atr     # lower (support) / upper (resistance)
    fu, fd = up.copy(), dn.copy()
    trend = np.ones(len(c))
    line = np.full(len(c), np.nan)
    for i in range(n, len(c)):
        if i > n:
            fu[i] = max(up[i], fu[i - 1]) if c[i - 1] > fu[i - 1] else up[i]
            fd[i] = min(dn[i], fd[i - 1]) if c[i - 1] < fd[i - 1] else dn[i]
            if trend[i - 1] == -1 and c[i] > fd[i]:
                trend[i] = 1
            elif trend[i - 1] == 1 and c[i] < fu[i]:
                trend[i] = -1
            else:
                trend[i] = trend[i - 1]
        line[i] = fu[i] if trend[i] == 1 else fd[i]
    t = pd.Series(trend, index=df.index)
    t.iloc[:n] = np.nan
    return t, pd.Series(line, index=df.index)


# ─────────────────────────── engine ──────────────────────────────────────────
def cash_daily(irx, idx, yd):
    y = irx.reindex(idx.union(irx.index)).sort_index().ffill().reindex(idx).fillna(0.0)
    return (1 + y / 100) ** (1 / yd) - 1


def run_signal(sig, tr, cash, cost_bps, lag=1, short=False):
    """sig: +1 (long) / 0 or -1 (flat/short) decided at each close. Returns equity, held, switches."""
    first = sig.first_valid_index()
    s = sig[first:].fillna(0.0)
    if not short:
        s = s.clip(lower=0.0)
    pos = s.shift(lag).fillna(0.0) if lag else s
    held = pos.shift(1).fillna(0.0)
    held.iloc[0] = 0.0
    r_mkt = tr.pct_change().reindex(held.index).fillna(0.0)
    c = cash.reindex(held.index).fillna(0.0)
    r = held * r_mkt + (1 - held.abs()) * c + (held < 0) * c      # short earns cash on collateral
    sw = held.diff().abs().fillna(0.0)
    r = r - sw * cost_bps / 1e4
    return (1 + r).cumprod(), held, float(sw.sum())


def sma_signal(px, n=200):
    line = px.rolling(n).mean()
    s = (px > line).astype(float)
    s[line.isna()] = np.nan
    return s


# ─────────────────────────── metrics ─────────────────────────────────────────
def annual(eq):
    out, prev = {}, eq.iloc[0]
    for y, v in eq.groupby(eq.index.year).last().items():
        if y == eq.index[0].year and len(eq[eq.index.year == y]) == 1:
            continue
        out[int(y)] = v / prev - 1
        prev = v
    return out


def stats(eq, label, yd, held=None, nsw=None):
    r = eq.pct_change().dropna().values
    yrs = (eq.index[-1] - eq.index[0]).days / 365.25
    c = (eq.iloc[-1] / eq.iloc[0]) ** (1 / yrs) - 1
    dd = eq / eq.cummax() - 1
    mdd = dd.min()
    downs = np.minimum(r, 0)
    sor = r.mean() / math.sqrt((downs ** 2).mean()) * math.sqrt(yd) if (downs ** 2).mean() > 0 else float("nan")
    ya = annual(eq)
    wy = min(ya, key=ya.get)
    return {"label": label, "start": str(eq.index[0].date()), "end": str(eq.index[-1].date()),
            "total_return": eq.iloc[-1] / eq.iloc[0] - 1, "cagr": c, "mar": c / abs(mdd) if mdd else float("nan"),
            "sortino": sor, "max_dd": mdd, "vol": r.std(ddof=1) * math.sqrt(yd), "worst_year": wy,
            "worst_year_ret": ya[wy], "final": eq.iloc[-1] / eq.iloc[0],
            "pct_in": float((held != 0).mean()) if held is not None else 1.0,
            "round_trips": (nsw / 2) if nsw is not None else 0}


def trades(held, tr, cost_bps):
    out, start = [], None
    r = tr.pct_change().reindex(held.index).fillna(0.0)
    for d, h in held.items():
        if h == 1 and start is None:
            start = d
        elif h != 1 and start is not None:
            seg = r[(r.index >= start) & (r.index < d)]
            out.append({"in": str(start.date()), "out": str(d.date()),
                        "ret": float((1 + seg).prod() * (1 - cost_bps / 1e4) ** 2 - 1), "days": (d - start).days})
            start = None
    return out


def maxdd_in(eq, a, b, dates=False):
    s = eq[(eq.index >= a) & (eq.index <= b)]
    s = s / s.iloc[0]
    dd = s / s.cummax() - 1
    if not dates:
        return float(dd.min())
    t = dd.idxmin()
    return float(dd.min()), str(s[:t].idxmax().date()), str(t.date())


def after_tax(held, tr, cash, st=0.32, lt=0.15, cash_tax=0.32):
    """Same lot model as Ep25: each exit taxes the stretch's gain (ST if <=365 d), losses carried."""
    r_mkt = tr.pct_change().reindex(held.index).fillna(0.0)
    c = cash.reindex(held.index).fillna(0.0)
    v, basis, start, carry, prev = 1.0, None, None, 0.0, held.iloc[0]
    for d in held.index[1:]:
        h = held.loc[d]
        v *= (1 + r_mkt.loc[d]) if prev == 1 else (1 + c.loc[d] * (1 - cash_tax))
        if h == 1 and prev != 1:
            basis, start = v, d
        elif h != 1 and prev == 1 and basis is not None:
            g = v - basis - carry
            if g > 0:
                v -= g * (st if (d - start).days <= 365 else lt)
                carry = 0.0
            else:
                carry = -g
            basis = None
        prev = h
    if prev == 1 and basis is not None:
        g = v - basis - carry
        v -= max(0.0, g) * (st if (held.index[-1] - start).days <= 365 else lt)
    yrs = (held.index[-1] - held.index[0]).days / 365.25
    return v ** (1 / yrs) - 1


def fp(x, d=1):
    return f"{x * 100:+.{d}f}%"


HDR = ("| Strategy | Window | CAGR | MAR | Sortino | MaxDD | Worst yr | Vol | In mkt | Round trips | $10k -> | Bar |\n"
       "|---|---|--:|--:|--:|--:|--:|--:|--:|--:|--:|:--:|")


def row(s):
    p = "PASS" if (s["mar"] >= 0.5 and s["sortino"] >= 1.0) else "fail"
    return (f"| {s['label']} | {s['start'][:7]}..{s['end'][:7]} | {s['cagr'] * 100:.1f}% | {s['mar']:.2f} | "
            f"{s['sortino']:.2f} | {s['max_dd'] * 100:.1f}% | {s['worst_year']} {fp(s['worst_year_ret'])} | "
            f"{s['vol'] * 100:.0f}% | {s['pct_in'] * 100:.0f}% | {s['round_trips']:.0f} | "
            f"${s['final'] * 10000:,.0f} | {p} |")


def ser(e):
    w = e.resample("W-FRI").last().dropna()
    return {"dates": [str(x.date()) for x in w.index], "values": [round(float(v), 6) for v in w.values]}


# Bear windows, whole episode per arm (fixed 2026-10-23, same method as Ep25): each window opens
# before EVERY arm's last high ahead of the bear and closes after every arm's trough, through the
# recovery, and each arm is measured from its own high to its own low inside it. The first version
# cut each bear at the market's own top and bottom, which chopped off the strategies' whipsaw
# losses before the market top and after its low. SPY and Bitcoin use Ep25's windows, with three
# starts moved earlier so each window holds Supertrend's own high: SPY dot-com 1999-07 -> 1999-01
# (its high was 1999-05-13), SPY 2008 2007-07 -> 2007-01 (2007-06-04), SPY 2022 2022-01 -> 2021-07
# (2021-11-18), Bitcoin 2021-22 2021-04 -> 2020-10 (2021-01-08). None of those moves changes a
# buy-and-hold or 200-day figure, so they still match Ep25. QQQ (not in Ep25) uses the same windows
# as SPY, except dot-com, which starts with the data (QQQ's 200-day line first exists 1999-12-21).
# Each high is that arm's all-time high, except Bitcoin 2020 (pre-crash high, as in Ep25). Moving
# any start 6 months earlier, or any end 6 months later, changes nothing, except Bitcoin 2020 both
# ways (an earlier start picks up the 2019 high, a later end runs into the 2021 top).
BEARS = {
    "SPY": [("2000-02 dot-com", "1999-01-01", "2003-12-31"), ("2008 crisis", "2007-01-01", "2009-12-31"),
            ("2020 COVID", "2020-01-01", "2020-12-31"), ("2022 rate shock", "2021-07-01", "2023-06-30")],
    "QQQ": [("2000-02 dot-com", "1999-12-01", "2003-12-31"), ("2008 crisis", "2007-01-01", "2009-12-31"),
            ("2020 COVID", "2020-01-01", "2020-12-31"), ("2022 rate shock", "2021-07-01", "2023-06-30")],
    "BTC": [("2018 crypto winter", "2017-12-01", "2019-06-30"), ("2020 COVID", "2020-01-01", "2020-12-31"),
            ("2021-22 bear", "2020-10-01", "2023-03-31")],
}


# ─────────────────────────── main ────────────────────────────────────────────
def analyse(name, df, irx, out, end):
    tk, cbps, yd = MAIN[name]
    df = df[df.index <= end]
    if name == "BTC":
        df = df[df["close"] > 0]
    trd, line = supertrend(df)
    tr = df["adj"]
    cash = cash_daily(irx, df.index, yd)
    sma = sma_signal(df["close"])
    start = sma.first_valid_index()        # same window as Ep25: first day the 200-day line exists
    eq, held, nsw = run_signal(trd[trd.index >= start], tr, cash, cbps)
    bh = tr[tr.index >= start] / tr[tr.index >= start].iloc[0]
    eq2, h2, n2 = run_signal(sma[sma.index >= start], tr, cash, cbps)
    s, b, s2 = (stats(eq, f"{name} Supertrend (10, 3)", yd, held, nsw), stats(bh, f"{name} buy & hold", yd),
                stats(eq2, f"{name} 200-day rule (Ep25), same span", yd, h2, n2))
    print(f"\n# {name}\n\n{HDR}\n{row(s)}\n{row(b)}\n{row(s2)}")
    print(f"\nKept {s['final'] / b['final'] * 100:.0f}% of buy-and-hold's money; vs the 200-day rule "
          f"{s['final'] / s2['final'] * 100:.0f}%.")

    tl = trades(held, tr, cbps)
    with open(BASE_DIR / f"trades_{name.lower()}.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["entry", "exit", "net_return_pct", "days_held"])
        for t in tl:
            w.writerow([t["in"], t["out"], f"{t['ret'] * 100:.4f}", t["days"]])
    wins = [t for t in tl if t["ret"] > 0]
    gw = sum(t["ret"] for t in wins)
    gl = -sum(t["ret"] for t in tl if t["ret"] <= 0)
    best = sorted(tl, key=lambda t: -t["ret"])[:5]
    print(f"\n## Trades\n\n{len(tl)} closed trips. Win rate {len(wins) / len(tl) * 100:.0f}%. "
          f"Median {np.median([t['days'] for t in tl]):.0f} days, median return {fp(np.median([t['ret'] for t in tl]))}. "
          f"Avg win {fp(np.mean([t['ret'] for t in wins]))}, avg loss "
          f"{fp(np.mean([t['ret'] for t in tl if t['ret'] <= 0]))}. Profit factor (simple) {gw / gl:.2f}. "
          f"Best 5: " + ", ".join(f"{t['in'][:7]} {fp(t['ret'], 0)}" for t in best))

    print("\n## Bears (max drawdown inside window, each arm peak -> trough)\n\n"
          "| Bear | Window | Hold | Supertrend | 200-day |\n|---|---|--:|--:|--:|")
    bears = []
    for lab, a, z in BEARS[name]:
        (x, xp, xt), (y, yp, yt), (w, wp, wt) = maxdd_in(bh, a, z, True), maxdd_in(eq, a, z, True), maxdd_in(eq2, a, z, True)
        bears.append({"bear": lab, "window": [a, z], "bh": x, "st": y, "sma": w,
                      "bh_peak_trough": [xp, xt], "st_peak_trough": [yp, yt], "sma_peak_trough": [wp, wt]})
        print(f"| {lab} | {a[:7]}..{z[:7]} | {x * 100:.1f}% ({xp} -> {xt}) | {y * 100:.1f}% ({yp} -> {yt}) | "
              f"{w * 100:.1f}% ({wp} -> {wt}) |")

    ya, yb = annual(eq), annual(bh)
    won = sum(ya[y] - yb[y] > 0.0005 for y in ya)
    tied = sum(abs(ya[y] - yb[y]) <= 0.0005 for y in ya)
    print(f"\nBeat buy-and-hold in {won}/{len(ya)} calendar years, tied {tied}, lost {len(ya) - won - tied}.")

    # miss best 5 trips
    r = eq.pct_change().fillna(0.0)
    for t in best:
        m = (r.index >= t["in"]) & (r.index < t["out"])
        r[m] = cash.reindex(r.index)[m]
    s5 = stats((1 + r).cumprod(), f"{name} Supertrend, best 5 trips -> cash", yd)

    # variants
    var = {}
    for lab, kw in [("same-close execution", {"lag": 0}), ("long/short (short when red)", {"short": True}),
                    ("zero costs", {"cost_bps": 0.0}), ("4x costs", {"cost_bps": cbps * 4})]:
        kw2 = {"cost_bps": cbps, **kw}
        e, h, n = run_signal(trd[trd.index >= start], tr, cash, **kw2)
        var[lab] = stats(e, f"{name} ST {lab}", yd, h, n)
    for (nn, ff) in [(7, 3.0), (10, 2.0), (10, 4.0), (14, 3.0), (20, 5.0)]:
        t2, _ = supertrend(df, nn, ff)
        e, h, n = run_signal(t2[t2.index >= start], tr, cash, cbps)
        var[f"ATR {nn}, factor {ff:g}"] = stats(e, f"{name} ST ({nn}, {ff:g})", yd, h, n)
    print(f"\n## Kill-test: miss the best 5 trips\n\n{HDR}\n{row(s5)}\n\n## Variants\n\n{HDR}")
    for v in var.values():
        print(row(v))

    # subperiods
    yrs = sorted(ya)
    mid = yrs[len(yrs) // 2]
    subs = {}
    print("\n## Subperiods\n\n| Window | Supertrend | Hold | 200-day |\n|---|--:|--:|--:|")
    for a, z in [(yrs[0], mid - 1), (mid, yrs[-1])]:
        cells, d_ = [], {}
        for k, e in [("st", eq), ("bh", bh), ("sma", eq2)]:
            x = stats(e[(e.index.year >= a) & (e.index.year <= z)], k, yd)
            d_[k] = [x["cagr"], x["max_dd"]]
            cells.append(f"{x['cagr'] * 100:.1f}% / {x['max_dd'] * 100:.0f}%")
        subs[f"{a}-{z}"] = d_
        print(f"| {a}-{z} | " + " | ".join(cells) + " |")

    at = {"st": after_tax(held, tr, cash), "sma": after_tax(h2, tr, cash)}
    hb = pd.Series(1.0, index=held.index)
    hb.iloc[0] = 0.0
    at["bh"] = after_tax(hb, tr, cash)
    st_short = sum(1 for t in tl if t["days"] <= 365)
    print(f"\n## After tax\n\nSupertrend {at['st'] * 100:.2f}%  200-day {at['sma'] * 100:.2f}%  hold {at['bh'] * 100:.2f}%  "
          f"({st_short} of {len(tl)} trips short-term)")

    out[name] = {"st": s, "bh": b, "sma": s2, "bears": bears, "annual_st": ya, "annual_bh": yb,
                 "years_won": won, "years_tied": tied,
                 "trades": {"n": len(tl), "win_rate": len(wins) / len(tl),
                            "median_days": float(np.median([t["days"] for t in tl])),
                            "avg_win": float(np.mean([t["ret"] for t in wins])),
                            "avg_loss": float(np.mean([t["ret"] for t in tl if t["ret"] <= 0])),
                            "profit_factor": gw / gl, "best5": best, "short_term": st_short},
                 "ex_best5": s5, "variants": var, "subperiods": subs, "after_tax": at,
                 "curves": {"st": ser(eq), "bh": ser(bh), "sma": ser(eq2)}}
    if name == "SPY":   # a zoomed window for the "how it looks on a chart" card
        z = df[(df.index >= "2021-06-01") & (df.index <= "2023-06-30")]
        out["SPY_chart_2022"] = {"dates": [str(x.date()) for x in z.index],
                                 "close": [round(float(v), 2) for v in z["close"]],
                                 "line": [round(float(v), 2) for v in line.reindex(z.index)],
                                 "trend": [int(v) for v in trd.reindex(z.index)]}


def stock_leg(stocks, irx, out, end):
    rows = []
    for s, df in stocks.items():
        df = df[(df.index <= end)]
        trd, _ = supertrend(df)
        trd = trd[trd.index >= STOCK_START]
        tr = df["adj"]
        cash = cash_daily(irx, df.index, 252)
        eq, held, nsw = run_signal(trd, tr, cash, 5.0)
        bh = tr[tr.index >= eq.index[0]] / tr[tr.index >= eq.index[0]].iloc[0]
        a, b = stats(eq, s, 252, held, nsw), stats(bh, s, 252)
        tl = trades(held, tr, 5.0)
        rows.append({"sym": s, "st_cagr": a["cagr"], "bh_cagr": b["cagr"], "st_mar": a["mar"], "bh_mar": b["mar"],
                     "st_dd": a["max_dd"], "bh_dd": b["max_dd"], "trips": len(tl),
                     "win_rate": sum(t["ret"] > 0 for t in tl) / max(1, len(tl))})
    n = len(rows)
    beat_cagr = sum(r["st_cagr"] > r["bh_cagr"] for r in rows)
    beat_mar = sum(r["st_mar"] > r["bh_mar"] for r in rows)
    shallower = sum(r["st_dd"] > r["bh_dd"] for r in rows)
    med = lambda k: float(np.median([r[k] for r in rows]))   # noqa: E731
    print(f"\n# 55 large US stocks, {STOCK_START[:4]}-{end.year} (survivorship-biased: today's large caps)\n")
    print(f"{n} stocks. Supertrend beat holding the same stock on CAGR in {beat_cagr}/{n}, on MAR in {beat_mar}/{n}, "
          f"had a shallower max drawdown in {shallower}/{n}.")
    print(f"Median CAGR: Supertrend {med('st_cagr') * 100:.1f}% vs hold {med('bh_cagr') * 100:.1f}%. "
          f"Median max DD {med('st_dd') * 100:.0f}% vs {med('bh_dd') * 100:.0f}%. Median win rate "
          f"{med('win_rate') * 100:.0f}%, median trips {med('trips'):.0f}.")
    out["stocks"] = {"n": n, "beat_cagr": beat_cagr, "beat_mar": beat_mar, "shallower_dd": shallower,
                     "median": {k: med(k) for k in ["st_cagr", "bh_cagr", "st_dd", "bh_dd", "win_rate", "trips"]},
                     "rows": rows}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--refresh", action="store_true")
    ap.add_argument("--end", help="truncate every market to this date (YYYY-MM-DD)")
    ap.add_argument("--btc-end", help="truncate Bitcoin to this date (its published window ended a day earlier)")
    ap.add_argument("--json", default="curve_data.json", help="output path for the curve data")
    args = ap.parse_args()
    d = load(args.refresh)
    end = pd.Timestamp(args.end) if args.end else d["main"]["SPY"].index[-1]
    print(f"Data fetched {d['fetched']}; window ends {end.date()}.")
    out = {"generated": str(date.today()), "data_fetched": d["fetched"], "end": str(end.date())}
    for k in MAIN:
        analyse(k, d["main"][k], d["irx"], out,
                pd.Timestamp(args.btc_end) if (k == "BTC" and args.btc_end) else end)
    stock_leg(d["stocks"], d["irx"], out, end)
    Path(args.json).write_text(json.dumps(out, indent=1, default=float))
    print(f"\nwrote {args.json}")


if __name__ == "__main__":
    main()
