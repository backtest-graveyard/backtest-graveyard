#!/usr/bin/env python3
"""Ep27 receipts: recompute the behavior gap for the episode's unnamed "famous high-flying fund"
(ARK Innovation ETF, ARKK) from its own SEC filings and its daily price.

  time-weighted  = what one share did, distributions reinvested (the headline number)
  money-weighted = the IRR of every dollar investors actually put in and took out (the average dollar)

Inputs (receipts_data/):
  arkk_flows.csv               creations ("sales") and redemptions in $, per period, each row citing
                               its SEC filing: semi-annual/annual reports (N-CSRS/N-CSR) 2014-10 to
                               2020-01, monthly N-PORT flow fields 2020-02 to 2026-07
  arkk_reported_net_assets.csv the fund's reported net assets at each report date (validation)
  arkk_prices.csv              daily close (written on first run from Yahoo Finance via yfinance, then
                               reused). Year-end closes match the fund's reported market value to the cent.
Distributions come from DISTRIBUTIONS below, checked against each year's Financial Highlights, NOT from
Yahoo's dividend column: Yahoo lists a $0.364 payment on 2023-09-08 that the FY2024 report shows never
happened (its adjusted close is off by 0.75% because of it).

Method: flows are spread evenly over the trading days of their period. Assets roll forward daily on
the unadjusted close (so a distribution leaves the fund on its ex-date and is paid to investors as
cash). The roll-forward is re-anchored to every reported net-asset figure, and the error just before
each re-anchor is printed so you can see how well the reconstruction tracks the filings.
The terminal value at each end date is the fund's assets that day: investors are treated as if they
cashed out at market value, the standard investor-return convention.

  python3 behavior_gap_recompute.py
"""
import csv, os
from datetime import date, datetime

HERE = os.path.dirname(os.path.abspath(__file__))
D = os.path.join(HERE, "receipts_data")
INCEPTION = date(2014, 10, 31)
ENDS = [date(2025, 12, 31), date(2026, 7, 31)]
# ex-date: $ per share, each matching "Total distributions" in that fiscal year's N-CSR Financial Highlights
DISTRIBUTIONS = {date(2015, 12, 24): 0.465,   # FY2016 report: 0.47
                 date(2017, 12, 27): 0.488,   # FY2018: 0.49
                 date(2018, 12, 27): 1.168,   # FY2019: 1.17
                 date(2019, 12, 27): 0.191,   # FY2020: 0.19
                 date(2020, 12, 29): 2.044,   # FY2021: 2.04
                 date(2021, 12, 29): 0.783}   # FY2022: 0.78; FY2023-FY2026: none


def d(s):
    return datetime.strptime(s[:10], "%Y-%m-%d").date()


def prices():
    p = os.path.join(D, "arkk_prices.csv")
    if not os.path.exists(p):
        import yfinance as yf
        h = yf.Ticker("ARKK").history(start="2014-10-01", end="2026-08-01", auto_adjust=False, actions=True)
        with open(p, "w", newline="") as f:
            w = csv.writer(f); w.writerow(["date", "close", "adj_close", "dividend"])
            for ix, r in h.iterrows():
                w.writerow([ix.date().isoformat(), r["Close"], r["Adj Close"], r["Dividends"]])
    rows = list(csv.DictReader(open(p)))
    return [(d(r["date"]), float(r["close"]), DISTRIBUTIONS.get(d(r["date"]), 0.0)) for r in rows]


def xirr(cfs):
    """Annual rate r with sum(cf / (1+r)^(days/365.25)) = 0, by bisection."""
    t0 = cfs[0][0]
    npv = lambda r: sum(c / (1 + r) ** ((t - t0).days / 365.25) for t, c in cfs)
    lo, hi = -0.99, 5.0
    for _ in range(300):
        mid = (lo + hi) / 2
        if npv(lo) * npv(mid) <= 0:
            hi = mid
        else:
            lo = mid
    return (lo + hi) / 2


def main():
    px = [r for r in prices() if r[0] >= INCEPTION]
    days = [r[0] for r in px]
    flows = list(csv.DictReader(open(os.path.join(D, "arkk_flows.csv"))))
    reported = {d(r["date"]): float(r["net_assets_usd"])
                for r in csv.DictReader(open(os.path.join(D, "arkk_reported_net_assets.csv")))}

    daily_flow = {t: 0.0 for t in days}
    for r in flows:
        a, b = d(r["period_start"]), d(r["period_end"])
        span = [t for t in days if a <= t <= b]
        net = float(r["sales_usd"]) - float(r["redemptions_usd"])
        for t in span:
            daily_flow[t] += net / len(span)

    # roll assets forward; investor cash flows: deposits negative, redemptions + distributions positive
    assets, prev_close = 0.0, None
    cash = []                                   # (date, investor cash flow)
    paid = []                                   # (date, distribution cash paid to shareholders)
    path = {}
    print("reconstruction vs the fund's reported net assets (error before re-anchoring):")
    rep_dates = sorted(reported)
    tr = {}                                     # total-return index: close plus reinvested distributions
    idx = 1.0
    for t, close, div in px:
        if prev_close is not None:
            assets *= close / prev_close
            idx *= (close + div) / prev_close
            if div > 0:                         # paid out of the fund to whoever held shares
                shares = assets / close if close else 0
                cash.append((t, div * shares))
                paid.append((t, div * shares))
        assets += daily_flow[t]
        cash.append((t, -daily_flow[t]))
        # report dates can fall on a weekend: anchor on the last trading day on or before it
        for rd in rep_dates:
            if rd <= t and (rd not in path) and (t == days[-1] or days[days.index(t) + 1] > rd):
                err = assets / reported[rd] - 1
                print(f"  {rd}  reported ${reported[rd] / 1e9:6.2f}B  rebuilt ${assets / 1e9:6.2f}B  {err:+6.1%}")
                assets = reported[rd]
                path[rd] = assets
        path[t] = assets
        tr[t] = idx
        prev_close = close
    print()
    for end in ENDS:
        te = max(t for t in days if t <= end)
        cfs = [(t, c) for t, c in cash if t <= te and c != 0] + [(te, path[te])]
        irr = xirr(cfs)
        yrs = (te - INCEPTION).days / 365.25
        net_in = sum(daily_flow[t] for t in days if t <= te)
        dist = sum(c for t, c in paid if t <= te)
        end_val = path[te]
        twr = tr[te] - 1
        print(f"inception {INCEPTION} to {te}  ({yrs:.1f} years)")
        print(f"  time-weighted (one share, the headline):   {twr:+.0%} total, {(1 + twr) ** (1 / yrs) - 1:+.1%} a year")
        # not compounded over the whole span: most of the money was only in for the last few years
        print(f"  money-weighted (the average dollar, IRR):  {irr:+.1%} a year")
        print(f"  net money in ${net_in / 1e9:.1f}B; fund worth ${end_val / 1e9:.1f}B at the end; "
              f"${dist / 1e9:.2f}B paid out as distributions: {(end_val + dist - net_in) / 1e9:+.1f}B for investors as a group")
        print()


if __name__ == "__main__":
    main()
