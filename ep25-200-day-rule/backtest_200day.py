#!/usr/bin/env python3
"""
backtest_200day.py — Honest kill-test of "the 200-day rule", for The Backtest Graveyard (Ep25).

THE BELIEF (implemented faithfully, taken at face value):
  Own the market while its price is above its 200-day moving average. When the price
  closes below the line, sell and sit in cash. When it closes back above, buy back in.
  "Nothing good happens below the 200-day." Tested on the two places people actually use
  it: the S&P 500 (SPY, the fund you can buy) and Bitcoin.

MECHANICS (no lookahead):
  * Signal on day t's close: close_t vs the 200-day simple average of closes t-199..t.
  * The trade happens at the NEXT close (t+1). You see the cross, you act the next day.
    (Same-close execution is reported as a sensitivity: it's what most backtests assume.)
  * Out of the market = T-bills (13-week rate, Yahoo ^IRX), not 0%.
  * Costs: 5 bps one-way for SPY, 25 bps one-way for Bitcoin (exchange fee + spread).
  * SPY prices are total return (dividends reinvested); the SIGNAL uses the plain price,
    the way everyone actually draws the line.
  * Bitcoin trades every day, so its "200-day" is 200 daily candles (calendar days).

WINDOWS: SPY 1993-01-29 .. latest; Bitcoin 2014-09-17 .. latest. Both strategy and
  buy-and-hold start on the first day the 200-day average exists, so they're compared
  over the identical span.

DATA: Yahoo Finance via yfinance (SPY adjusted close, BTC-USD close, ^IRX). Bitcoin
  is cross-checked against Alpaca's BTC/USD daily bars where they overlap.

RESEARCH ONLY. Read-only market data. Places no orders. PII-clean.
Ranked by MAR = CAGR / MaxDD% (channel standard). Bar to pass: MAR>=0.5 AND Sortino>=1.0.

Usage:
  python3 backtest_200day.py            # full run + kill-test battery + curve_data.json
  python3 backtest_200day.py --refresh  # re-fetch data (series are still cut at END below)
"""

import argparse
import json
import math
import os
import pickle
import sys
import warnings
from datetime import date, datetime
from pathlib import Path

import numpy as np
import pandas as pd
import requests

warnings.filterwarnings("ignore")

BASE_DIR = Path(__file__).resolve().parent
CACHE = BASE_DIR / "scratchpad_200day_data.pkl"
LOOKBACK = 200
COST = {"SPY": 5.0, "BTC": 25.0}
YEAR_DAYS = {"SPY": 252, "BTC": 365}
# Last bar of the published run (fetched 2026-10-22). A --refresh re-fetch is cut here so the
# numbers only move when the method moves. Bitcoin's last bar in that run was 2026-10-21.
END = {"SPY": "2026-10-22", "BTC": "2026-10-21"}
# Bear windows, whole episode per arm (fixed 2026-10-23 after review): each window opens before
# BOTH arms' last high ahead of the bear and closes after BOTH arms' troughs, through the recovery.
# The rule often peaks before the market does (SPY 1999-07-16 and 2007-07-19, Bitcoin 2021-04-13)
# and keeps getting whipsawed after the market's low (SPY spring 2009, Bitcoin into 2023), so a
# window cut at the market's own top and bottom flatters it. Each arm's peak is its all-time high,
# except Bitcoin 2020, where neither arm had regained its 2017 high, so it's the pre-crash high.
# maxdd_in measures each arm from its own peak inside the window; the run prints the peak and
# trough dates. Moving any start 6-12 months earlier leaves every number unchanged (except
# Bitcoin 2020, where an earlier start picks up the 2019 high instead of the COVID crash).
BEARS = {
    "SPY": [("2000-02 dot-com", "1999-07-01", "2003-12-31"), ("2008 crisis", "2007-07-01", "2009-12-31"),
            ("2020 COVID", "2020-01-01", "2020-12-31"), ("2022 rate shock", "2022-01-01", "2023-06-30")],
    "BTC": [("2018 crypto winter", "2017-12-01", "2019-06-30"), ("2020 COVID", "2020-01-01", "2020-12-31"),
            ("2021-22 bear", "2021-04-01", "2023-03-31")],
}


# ─────────────────────────── data ────────────────────────────────────────────
def _yahoo(tk):
    import yfinance as yf
    h = yf.Ticker(tk).history(period="max", auto_adjust=False)
    if h.empty:
        raise RuntimeError(f"Yahoo returned nothing for {tk}")
    h.index = pd.DatetimeIndex(h.index.tz_localize(None).normalize())
    return h


def _alpaca_btc():
    key, sec = os.getenv("ALPACA_KEY"), os.getenv("ALPACA_SECRET")
    path = Path.home() / ".alpaca" / "credentials"
    if not (key and sec) and path.exists():
        for line in path.read_text().splitlines():
            line = line.strip()
            if "=" in line and not line.startswith("#"):
                k, v = (s.strip() for s in line.split("=", 1))
                key = v if k == "ALPACA_KEY" and not key else key
                sec = v if k == "ALPACA_SECRET" and not sec else sec
    if not (key and sec):
        return None
    s = requests.Session()
    s.headers.update({"APCA-API-KEY-ID": key, "APCA-API-SECRET-KEY": sec})
    out, tok = [], None
    while True:
        p = {"symbols": "BTC/USD", "timeframe": "1Day", "start": "2015-01-01", "limit": 10000}
        if tok:
            p["page_token"] = tok
        r = s.get("https://data.alpaca.markets/v1beta3/crypto/us/bars", params=p, timeout=60)
        r.raise_for_status()
        j = r.json()
        out += j["bars"].get("BTC/USD", [])
        tok = j.get("next_page_token")
        if not tok:
            break
    return pd.Series({pd.Timestamp(b["t"][:10]): b["c"] for b in out}, dtype=float).sort_index()


def load(refresh=False):
    if CACHE.exists() and not refresh:
        return pickle.loads(CACHE.read_bytes())
    spy, btc, irx = _yahoo("SPY"), _yahoo("BTC-USD"), _yahoo("^IRX")
    try:
        abtc = _alpaca_btc()
    except Exception as e:  # noqa: BLE001
        print("  (Alpaca BTC cross-check unavailable:", e, ")")
        abtc = None
    blob = {"spy_px": spy["Close"], "spy_tr": spy["Adj Close"], "btc": btc["Close"],
            "irx": irx["Close"], "alpaca_btc": abtc,
            "fetched": datetime.now().astimezone().isoformat(timespec="seconds")}
    CACHE.write_bytes(pickle.dumps(blob))
    return blob


# ─────────────────────────── engine ──────────────────────────────────────────
def cash_daily(irx, idx, year_days):
    """Daily T-bill return on each date in idx (13-week yield, % annual)."""
    y = irx.reindex(idx.union(irx.index)).sort_index().ffill().reindex(idx).fillna(0.0)
    return (1 + y / 100) ** (1 / year_days) - 1


def run(px, tr, cash, cost_bps, lag=1, ma="sma", band=0.0, monthly=False, lookback=LOOKBACK):
    """Returns (equity Series, position Series, n_switches). Equity starts at 1.0 on the
    first day the average exists."""
    line = px.rolling(lookback).mean() if ma == "sma" else px.ewm(span=lookback, adjust=False).mean()
    first = line.first_valid_index()
    if ma == "ema":
        first = px.index[lookback - 1]
    above = px > line * (1 + band)
    below = px < line * (1 - band)
    sig = pd.Series(np.nan, index=px.index)
    sig[above] = 1.0
    sig[below] = 0.0
    sig = sig.ffill().fillna(0.0)
    if monthly:                                   # only act on the last day of each month
        me = px.groupby(px.index.to_period("M")).tail(1).index
        sig = sig.where(sig.index.isin(me)).ffill().fillna(0.0)
    pos = sig.shift(lag).fillna(0.0) if lag else sig
    r_mkt = tr.pct_change().fillna(0.0)
    sl = slice(first, None)
    pos, r_mkt, c = pos[sl], r_mkt[sl], cash[sl]
    # position held over day t's return is the one set at the previous close
    held = pos.shift(1).fillna(pos.iloc[0])
    held.iloc[0] = 0.0
    r = held * r_mkt + (1 - held) * c
    sw = held.diff().abs().fillna(0.0)
    r = r - sw * cost_bps / 1e4
    eq = (1 + r).cumprod()
    return eq, held, int(sw.sum())


def buyhold(tr, start):
    t = tr[tr.index >= start]
    return t / t.iloc[0]


# ─────────────────────────── metrics ─────────────────────────────────────────
def stats(eq, label, yd, held=None, n_sw=None):
    r = eq.pct_change().dropna().values
    yrs = (eq.index[-1] - eq.index[0]).days / 365.25
    c = (eq.iloc[-1] / eq.iloc[0]) ** (1 / yrs) - 1
    dd = eq / eq.cummax() - 1
    mdd = dd.min()
    downs = np.minimum(r, 0)
    sor = r.mean() / math.sqrt((downs ** 2).mean()) * math.sqrt(yd)
    ya = annual(eq)
    wy = min(ya, key=ya.get)
    return {"label": label, "start": str(eq.index[0].date()), "end": str(eq.index[-1].date()),
            "total_return": eq.iloc[-1] / eq.iloc[0] - 1, "cagr": c, "mar": c / abs(mdd), "sortino": sor,
            "max_dd": mdd, "max_dd_trough": str(dd.idxmin().date()), "vol": r.std(ddof=1) * math.sqrt(yd),
            "worst_year": wy, "worst_year_ret": ya[wy], "final": eq.iloc[-1] / eq.iloc[0],
            "pct_in": float(held.mean()) if held is not None else 1.0,
            "round_trips": (n_sw // 2) if n_sw is not None else 0}   # closed trips (an open one has 1 switch)


def annual(eq):
    out, prev = {}, eq.iloc[0]
    for y, v in eq.groupby(eq.index.year).last().items():
        if y == eq.index[0].year and len(eq[eq.index.year == y]) == 1:
            continue
        out[int(y)] = v / prev - 1
        prev = v
    return out


def maxdd_in(eq, a, b, dates=False):
    s = eq[(eq.index >= a) & (eq.index <= b)]
    s = s / s.iloc[0]
    dd = s / s.cummax() - 1
    if not dates:
        return dd.min()
    t = dd.idxmin()
    return dd.min(), str(s[:t].idxmax().date()), str(t.date())


def trades(held, tr, cash, cost_bps):
    """Each stretch in the market: entry date, exit date, return incl. costs."""
    out, start = [], None
    r_mkt = tr.pct_change().reindex(held.index).fillna(0.0)
    for d, h in held.items():
        if h == 1 and start is None:
            start = d
        elif h == 0 and start is not None:
            seg = r_mkt[(r_mkt.index >= start) & (r_mkt.index < d)]
            out.append({"in": str(start.date()), "out": str(d.date()),
                        "ret": float((1 + seg).prod() * (1 - cost_bps / 1e4) ** 2 - 1), "days": (d - start).days})
            start = None
    if start is not None:
        seg = r_mkt[r_mkt.index >= start]
        out.append({"in": str(start.date()), "out": "open", "ret": float((1 + seg).prod() - 1),
                    "days": (held.index[-1] - start).days})
    return out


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


# ─────────────────────────── taxes ───────────────────────────────────────────
def after_tax_cagr(eq_pre, held, tr, cash, lt=0.15, st=0.32, cash_tax=0.32):
    """Taxable account. Every exit realizes the gain on that stretch (short-term rate if
    held <= 365 days, long-term otherwise, losses carried forward); T-bill interest is
    taxed as ordinary income each year. Buy-and-hold pays nothing until the final sale
    (long-term). Dividends inside SPY are taxed in both, so they're left out of both."""
    r_mkt = tr.pct_change().reindex(held.index).fillna(0.0)
    v, basis, start, carry = 1.0, None, None, 0.0
    prev = held.iloc[0]
    for d in held.index[1:]:
        h = held.loc[d]
        rm, rc = r_mkt.loc[d], cash.loc[d]
        if prev == 1:
            v *= 1 + rm
        else:
            v *= 1 + rc * (1 - cash_tax)
        if h == 1 and prev == 0:
            basis, start = v, d
        elif h == 0 and prev == 1 and basis is not None:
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


# ─────────────────────────── main ────────────────────────────────────────────
def analyse(name, px, tr, irx, out):
    yd, cbps = YEAR_DAYS[name], COST[name]
    cash = cash_daily(irx, px.index, yd)
    eq, held, nsw = run(px, tr, cash, cbps)
    bh = buyhold(tr, eq.index[0])
    s, b = stats(eq, f"{name} 200-day rule", yd, held, nsw), stats(bh, f"{name} buy & hold", yd)
    print(f"\n# {name}\n")
    print(HDR)
    print(row(s))
    print(row(b))
    print(f"\nKept {s['final'] / b['final'] * 100:.0f}% of buy-and-hold's ending money. "
          f"CAGR gap {(s['cagr'] - b['cagr']) * 100:+.2f} pts/yr. Drawdown {b['max_dd'] * 100:.0f}% -> {s['max_dd'] * 100:.0f}%.")

    # bears
    print("\n## Bear by bear (max drawdown inside the window)\n")
    print("| Bear | Window | Buy & hold (peak -> trough) | 200-day rule (peak -> trough) | Saved |\n|---|---|--:|--:|--:|")
    bears = []
    for lab, a, z in BEARS[name]:
        (x, xp, xt), (y, yp, yt) = maxdd_in(bh, a, z, True), maxdd_in(eq, a, z, True)
        bears.append({"bear": lab, "window": [a, z], "bh": x, "rule": y,
                      "bh_peak_trough": [xp, xt], "rule_peak_trough": [yp, yt]})
        print(f"| {lab} | {a[:7]}..{z[:7]} | {x * 100:.1f}% ({xp} -> {xt}) | {y * 100:.1f}% ({yp} -> {yt}) | "
              f"{(y - x) * 100:+.1f} pts |")

    # trades / whipsaw
    tl = trades(held, tr, cash, cbps)
    closed = [t for t in tl if t["out"] != "open"]
    losers = [t for t in closed if t["ret"] < 0]
    short = [t for t in closed if t["days"] <= 30]
    best = sorted(closed, key=lambda t: -t["ret"])[:5]
    print(f"\n## Whipsaw\n\n{len(closed)} closed trips; {len(losers)} lost money "
          f"({len(losers) / len(closed) * 100:.0f}%); {len(short)} lasted 30 days or less. "
          f"Median trip {np.median([t['days'] for t in closed]):.0f} days, median return "
          f"{fp(np.median([t['ret'] for t in closed]))}. Best 5 trips: " +
          ", ".join(f"{t['in'][:7]} {fp(t['ret'], 0)}" for t in best))
    loss_sum = sum(t["ret"] for t in losers)
    print(f"Sum of losing trips {fp(loss_sum, 0)} (simple sum).")

    # annual table
    ya, yb = annual(eq), annual(bh)
    print("\n## Year by year\n\n| Year | Rule | Buy & hold | Diff |\n|---|--:|--:|--:|")
    for y in ya:
        print(f"| {y} | {fp(ya[y])} | {fp(yb[y])} | {(ya[y] - yb[y]) * 100:+.1f} |")
    wins = sum(ya[y] - yb[y] > 0.0005 for y in ya)
    ties = sum(abs(ya[y] - yb[y]) <= 0.0005 for y in ya)     # in the market all year
    print(f"\nRule beat buy-and-hold in {wins}/{len(ya)} calendar years, tied {ties} "
          f"(in the market all year), lost {len(ya) - wins - ties}.")

    # drop the 5 best trips (sit in cash instead)
    eq5 = eq.copy()
    r = eq.pct_change().fillna(0.0)
    for t in best:
        m = (r.index >= t["in"]) & (r.index < t["out"])
        r[m] = cash.reindex(r.index)[m]
    eq5 = (1 + r).cumprod()
    s5 = stats(eq5, f"{name} rule, best 5 trips -> cash", yd)
    print(f"\n## Kill-test: miss the 5 best trips (sit in T-bills instead)\n\n{HDR}\n{row(s5)}\n{row(b)}")

    # subperiods
    print("\n## Subperiods\n\n| Window | Rule CAGR / MaxDD | B&H CAGR / MaxDD |\n|---|--:|--:|")
    yrs = sorted(ya)
    mid = yrs[len(yrs) // 2]
    subs = {}
    for a, z in [(yrs[0], mid - 1), (mid, yrs[-1])]:
        e1 = eq[(eq.index.year >= a) & (eq.index.year <= z)]
        b1 = bh[(bh.index.year >= a) & (bh.index.year <= z)]
        x, y = stats(e1, "r", yd), stats(b1, "b", yd)
        subs[f"{a}-{z}"] = {"rule": [x["cagr"], x["max_dd"]], "bh": [y["cagr"], y["max_dd"]]}
        print(f"| {a}-{z} | {x['cagr'] * 100:.1f}% / {x['max_dd'] * 100:.0f}% | {y['cagr'] * 100:.1f}% / {y['max_dd'] * 100:.0f}% |")

    # variants
    print("\n## Variants\n\n" + HDR)
    var = {}
    for lab, kw in [("same-close execution (no lag)", {"lag": 0}),
                    ("EMA-200 instead of SMA", {"ma": "ema"}),
                    ("1% band (need 1% through the line)", {"band": 0.01}),
                    ("3% band", {"band": 0.03}),
                    ("check once a month (month-end close)", {"monthly": True}),
                    ("zero costs", {"cost_bps": 0.0}),
                    ("4x costs", {"cost_bps": cbps * 4})]:
        kw2 = {"cost_bps": cbps, **kw}
        e, h, n = run(px, tr, cash, **kw2)
        st = stats(e, f"{name} {lab}", yd, h, n)
        var[lab] = st
        print(row(st))

    # the month-end version (Faber, "A Quantitative Approach to Tactical Asset Allocation",
    # 2007): out-of-sample after publication, bears, after tax
    em, hm, nm = run(px, tr, cash, cbps, monthly=True)
    pub = pd.Timestamp("2007-06-01")
    xm = stats(em[em.index >= pub], "monthly, after publication", yd)
    xb = stats(bh[bh.index >= pub], "B&H, same span", yd)
    xd = stats(eq[eq.index >= pub], "daily rule, same span", yd)
    at_m = after_tax_cagr(em, hm, tr, cash)
    tm = [t for t in trades(hm, tr, cash, cbps) if t["out"] != "open"]
    mb = [{"bear": lab, "rule": maxdd_in(em, a_, z_)} for lab, a_, z_ in BEARS[name]]
    print(f"\n## Month-end check (Faber 2007), the salvage candidate\n\n"
          f"Full window: CAGR {var['check once a month (month-end close)']['cagr'] * 100:.2f}%, "
          f"MaxDD {var['check once a month (month-end close)']['max_dd'] * 100:.1f}%, {len(tm)} closed trips, "
          f"{sum(1 for t in tm if t['ret'] < 0)} losers. After tax {at_m * 100:.2f}%.")
    print(f"After publication (2007-06 on): monthly {xm['cagr'] * 100:.2f}% / {xm['max_dd'] * 100:.1f}%  |  "
          f"daily rule {xd['cagr'] * 100:.2f}% / {xd['max_dd'] * 100:.1f}%  |  B&H {xb['cagr'] * 100:.2f}% / {xb['max_dd'] * 100:.1f}%")
    print("Bears (monthly): " + ", ".join(f"{m['bear']} {m['rule'] * 100:.1f}%" for m in mb))
    monthly = {"after_tax": at_m, "trips": len(tm), "losers": sum(1 for t in tm if t["ret"] < 0),
               "post_pub": {"monthly": [xm["cagr"], xm["max_dd"]], "daily": [xd["cagr"], xd["max_dd"]],
                            "bh": [xb["cagr"], xb["max_dd"]]}, "bears": mb,
               "curve": None}
    w = em.resample("W-FRI").last().dropna()
    monthly["curve"] = {"dates": [str(x.date()) for x in w.index], "values": [round(float(v), 6) for v in w.values]}

    # taxes
    at_rule = after_tax_cagr(eq, held, tr, cash)
    bh_held = pd.Series(1.0, index=held.index)
    bh_held.iloc[0] = 0.0
    at_bh = after_tax_cagr(bh, bh_held, tr, cash)
    print(f"\n## Taxable account (ST 32% / LT 15% / T-bill interest 32%)\n\nRule pre-tax {s['cagr'] * 100:.2f}% -> "
          f"after-tax {at_rule * 100:.2f}%   |   B&H pre-tax {b['cagr'] * 100:.2f}% -> after-tax {at_bh * 100:.2f}%")
    st_trips = sum(1 for t in closed if t["days"] <= 365)
    print(f"{st_trips} of {len(closed)} closed trips were held a year or less (short-term).")

    def ser(e):
        w = e.resample("W-FRI").last().dropna()
        return {"dates": [str(x.date()) for x in w.index], "values": [round(float(v), 6) for v in w.values]}

    dd_r, dd_b = eq / eq.cummax() - 1, bh / bh.cummax() - 1
    out[name] = {
        "rule": s, "bh": b, "bears": bears, "annual_rule": ya, "annual_bh": yb, "years_won": wins, "years_tied": ties,
        "trips": {"closed": len(closed), "losers": len(losers), "short30": len(short),
                  "median_days": float(np.median([t["days"] for t in closed])),
                  "best5": best, "list": tl},
        "ex_best5": s5, "subperiods": subs, "variants": var, "monthly": monthly,
        "tax": {"rule": at_rule, "bh": at_bh, "short_term_trips": st_trips},
        "curves": {"rule": ser(eq), "bh": ser(bh), "dd_rule": ser(1 + dd_r), "dd_bh": ser(1 + dd_b)},
        "px_line": {"dates": [str(x.date()) for x in px.resample("W-FRI").last().dropna().index],
                    "px": [round(float(v), 2) for v in px.resample("W-FRI").last().dropna().values],
                    "sma": [None if np.isnan(v) else round(float(v), 2)
                            for v in px.rolling(LOOKBACK).mean().resample("W-FRI").last().reindex(
                                px.resample("W-FRI").last().dropna().index).values]},
    }
    return eq, bh


def ep16_split():
    """Ep16's own engine and data (Fama-French total market, 1926-07 on, price-above-200-day line,
    5 bps), split at SPY's first 200-day date. Imported read-only from ../golden_cross."""
    sys.path.insert(0, str(BASE_DIR.parent / "golden_cross"))
    sys.path.insert(0, str(BASE_DIR.parent / "ep16-golden-cross"))   # receipts repo layout
    import backtest_golden_cross as g
    dts, p, c = g.load_market()
    eq, _, _ = g.run_timed(p, g.positions_above_ma(p, 200), c, 0.0005)
    bh = g.buy_hold(p)
    k = next(i for i, d in enumerate(dts) if d >= "1993-11-11")
    out = {"source": g.load_market._src, "split": dts[k], "start": dts[0], "end": dts[-1]}
    for lab, sl in [("before", slice(0, k + 1)), ("after", slice(k, None))]:
        out[lab] = {"rule_cagr": g.cagr(eq[sl], dts[sl]), "bh_cagr": g.cagr(bh[sl], dts[sl])}
    print(f"\n## Ep16 split (its own engine, {out['source']})\n\n"
          f"{out['start']}..{out['split']}: line {out['before']['rule_cagr'] * 100:.2f}% vs hold "
          f"{out['before']['bh_cagr'] * 100:.2f}%  |  {out['split']}..{out['end']}: line "
          f"{out['after']['rule_cagr'] * 100:.2f}% vs hold {out['after']['bh_cagr'] * 100:.2f}%")
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--refresh", action="store_true")
    args = ap.parse_args()
    d = load(args.refresh)
    print(f"Data fetched {d['fetched']}.")
    out = {"generated": str(date.today()), "data_fetched": d["fetched"]}

    spy_px, spy_tr = d["spy_px"].dropna(), d["spy_tr"].dropna()
    spy_px, spy_tr = spy_px[spy_px.index <= END["SPY"]], spy_tr[spy_tr.index <= END["SPY"]]
    analyse("SPY", spy_px, spy_tr, d["irx"], out)

    btc = d["btc"].dropna()
    btc = btc[(btc > 0) & (btc.index <= END["BTC"])]   # pinned to the published run's last bar
    analyse("BTC", btc, btc, d["irx"], out)

    a = d["alpaca_btc"]
    if a is not None and len(a):
        j = pd.concat([btc, a], axis=1, keys=["y", "a"]).dropna()
        gap = (j["y"] / j["a"] - 1).abs()
        print(f"\n## Bitcoin cross-check vs Alpaca BTC/USD ({j.index[0].date()}..{j.index[-1].date()}, {len(j)} days)\n")
        print(f"median |gap| {gap.median() * 100:.2f}%, 99th pct {gap.quantile(0.99) * 100:.2f}%, max {gap.max() * 100:.2f}%")
        jl = j["y"].rolling(LOOKBACK).mean()
        sa = (j["y"] > jl) == (j["a"] > j["a"].rolling(LOOKBACK).mean())
        print(f"Same above/below-the-line reading on {sa[jl.notna()].mean() * 100:.1f}% of days")
        out["btc_crosscheck"] = {"start": str(j.index[0].date()), "days": len(j), "median_gap": float(gap.median()),
                                 "max_gap": float(gap.max()), "same_side": float(sa[jl.notna()].mean())}

    out["ep16_split"] = ep16_split()

    (BASE_DIR / "curve_data.json").write_text(json.dumps(out, indent=1, default=float))
    print("\nwrote curve_data.json")


if __name__ == "__main__":
    main()
