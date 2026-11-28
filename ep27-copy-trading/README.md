# Ep27 — Copy trading a hot portfolio

**Verdict: BUYING THE TOP, AUTOMATED. The plumbing on the good copy-trading apps is real and fairly safe. What they sell is a one-tap way to buy whatever just went up the most, on a delay, for a subscription.**

This one isn't a backtest. There's no strategy rule to run, because what a copy-trading app copies is one person's discretionary decisions. So the receipt is the mechanism, worked by hand, and the real-world example recomputed from the fund's own SEC filings.

The video names no app, broker, portfolio, fund or person. The point is the pattern, not anyone in it. **This page names one fund, ARK Innovation ETF (ARKK), and only because "check our work" needs something you can check.** It's here as the clearest public example of the behavior gap, not as a call on the fund or its manager.

## The one idea: the number you see isn't the number you get

A fund's headline return is **time-weighted**. It's what one share did from start to finish, and it ignores when money came in or went out.

What investors actually earned is **money-weighted**: an internal rate of return on the real cash flows. If most of the money shows up after the big run, the average dollar can lose while the share price is way up.

A copy-trading app shows you a portfolio *because* it just went up a lot. That's the exact moment the money-weighted return is set up to be bad.

## Worked example (`behavior_gap_demo.py`, stdlib only, illustrative numbers)

```
yr    share  flow $M  assets $M
 1     +10%       10         11
 2     +25%       10         26
 3     +50%       20         69
 4    +170%       40        295
 5     -25%      400        521
 6     -20%      300        657
 7      -8%     -100        513

time-weighted (one share, the headline):  +207% total
money-weighted (the average dollar):      -8.8% a year
investors put in $780M and ended with $613M: -167M as a group
```

The share more than triples. The investors, as a group, lose $167M. $700M of the $780M arrived in years 5 and 6, after the +170% year was already on every leaderboard. These numbers are made up to show the mechanism. Change `RETURNS` and `FLOWS` and re-run it.

## The real-world version, recomputed (`behavior_gap_recompute.py`)

The video's "famous high-flying fund" is ARK Innovation ETF. From its launch (2014-10-31) to 2025-12-31:

| | |
|---|--:|
| One share, distributions reinvested (the headline) | **+315%** total, +13.6% a year |
| The average dollar investors put in (money-weighted IRR) | **−6.3% a year** |
| Net money investors put in, launch to 2025 | $11.9B |
| What the fund was worth at the end of 2025 | $7.0B |
| Distributions paid out along the way | $0.47B |
| **Investors as a group** | **−$4.4B** |

Through 2026-07-31 (the latest filing): +284% for one share, −7.5% a year for the average dollar, −$5.4B for investors as a group.

How it's built, so you can poke at it:

- **Money in and out** (`receipts_data/arkk_flows.csv`): every row cites its SEC filing. 2014-10 to 2020-01 comes from the Statements of Changes in Net Assets in the fund's semi-annual and annual reports (N-CSRS / N-CSR, "proceeds from shares sold" and "cost of shares redeemed"). 2020-02 onward comes from the monthly flow fields in its N-PORT filings. The two sources overlap for Feb–Jul 2020 and agree to the dollar.
- **Price**: daily close from Yahoo Finance. Year-end closes match the fund's reported market value to the cent. Distributions are typed in from each year's Financial Highlights, not taken from Yahoo, which lists a 2023 payment that never happened.
- **Check against the filings**: the script rebuilds the fund's assets day by day from price and flows and prints the error against all 37 reported net-asset figures. Most land within ±1.5%. The worst are mid-2017 (+6.2%, when the fund was under $100M) and January 2026 (+7.6%). It re-anchors to each reported figure, so errors don't pile up.
- **Timing doesn't change the answer**: flows within a period are spread evenly. Putting each period's money on its first day instead gives −6.3% a year; on its last day, −6.5%.
- The time-weighted return reproduces the fund's own reported yearly market-value returns for FY2022–FY2026 exactly (−62.08%, +11.79%, −9.75%, +65.45%, −5.43%).

Why: about $1.6B of net money came in before 2020. Then $14.2B came in during 2020 and 2021, after the big run and near the top. The price fell 81% from its February 2021 high to its December 2022 low, and about $4.0B net left between 2022 and 2025, much of it after the fall.

![behavior gap](charts/chart_behaviorgap.png)

## The rest of the teardown (from the script, not computed)

- **Who you copy.** Usually one person's discretionary book, not a regulated, audited fund with rules and oversight.
- **Up numbers only.** Marketplaces show best-week and best-year returns. Drawdowns and multi-year money-weighted records are usually missing.
- **Lag.** Copies fire after the original trade, at a different price.
- **Fees.** A subscription for trade mirroring, not advice or management.
- **What's fine.** On the better apps your money stays at your own broker, the app can trade but can't withdraw, and you can disconnect anytime.

## What's worth keeping

The advertised return is almost never the return people earn, and the gap is timing. Anything shown to you because it just tripled is being shown at the worst moment to buy. If you want a hot theme, hold it as a small slice of a diversified portfolio (single digits, 10–15% at the very most), never the core.
