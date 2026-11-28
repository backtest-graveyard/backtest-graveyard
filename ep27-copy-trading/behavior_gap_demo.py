#!/usr/bin/env python3
"""Ep27 receipts: the behavior gap, worked by hand. stdlib only, no data, no fund named.

A toy fund whose price-per-share more than triples, and whose investors still lose money as a group,
because most of the money arrives after the run. Shows the two returns the episode contrasts:
  - time-weighted (the fund's headline number: what one share did, flows ignored)
  - money-weighted (what the average dollar did: an IRR on the actual cash in and out)
The year-by-year numbers are ILLUSTRATIVE, not any real fund's. Change them and re-run.

  python3 behavior_gap_demo.py
"""

# year-by-year return of one share, and the money investors added (+) or pulled (-) at the START
# of each year, in $M. A slow start, one huge year, then the crowd arrives and the theme cools.
RETURNS = [0.10, 0.25, 0.50, 1.70, -0.25, -0.20, -0.08]
FLOWS   = [10,   10,   20,   40,   400,   300,   -100]


def irr(cash, lo=-0.99, hi=10.0):
    """Annual rate r where sum(cash[t] / (1+r)^t) = 0 (bisection; cash[0] is a deposit, negative)."""
    npv = lambda r: sum(c / (1 + r) ** t for t, c in enumerate(cash))
    for _ in range(200):
        mid = (lo + hi) / 2
        if npv(lo) * npv(mid) <= 0:
            hi = mid
        else:
            lo = mid
    return (lo + hi) / 2


def main():
    nav, assets = 1.0, 0.0
    cash = []                                   # investor's view: deposits negative, withdrawals positive
    print(f"{'yr':>2} {'share':>8} {'flow $M':>8} {'assets $M':>10}")
    for yr, (r, f) in enumerate(zip(RETURNS, FLOWS), 1):
        assets += f
        cash.append(-f)
        assets *= 1 + r
        nav *= 1 + r
        print(f"{yr:>2} {r:>+8.0%} {f:>8} {assets:>10.0f}")
    cash.append(assets)                         # everyone cashes out at the end, at market value

    put_in = sum(f for f in FLOWS if f > 0)
    took_out = -sum(f for f in FLOWS if f < 0) + assets
    mw = irr(cash)
    print()
    print(f"time-weighted (one share, the headline):  {nav - 1:+.0%} total")
    print(f"money-weighted (the average dollar):      {mw:+.1%} a year")
    print(f"investors put in ${put_in}M and ended with ${took_out:.0f}M: {took_out - put_in:+.0f}M as a group")


if __name__ == "__main__":
    main()
