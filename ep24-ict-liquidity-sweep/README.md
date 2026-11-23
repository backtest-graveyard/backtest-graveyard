# Ep24 — The ICT liquidity sweep

**Verdict: WORSE THAN RANDOM. On ten years of Nasdaq-100 minute bars the sweep-and-reclaim
rule wins 68% of its trades and still loses, before and after costs, and its entries rank below all 200
random-entry runs. The one real piece, a VIX + Mag-7 direction filter, picks the better side by a few
hundredths of an R and then fails its own pre-registered holdout on SPY and IWM.**

**Video:** The Backtest Graveyard, Episode 24 (2026-12-08).

*All numbers are copied from the research write-ups listed under "Sources" and were not re-run or re-tuned.*

## Where the rules came from

A viral clip of an AI trading bot that was up $10K on its first trade. Spoken rules, in short: wait for
price to sweep the liquidity above or below the **previous day's high/low** or the **previous 4-hour open/close**,
then trade the first reaction back the other way. Take **20–30 Nasdaq futures points**. Only go long when the
VIX is moving down and the Mag-7 are moving up (mirror for shorts). The on-screen rule adds: a 15-minute
**close** back through the level, no wick entries.

What the clip showed was one open, unrealised position on a **demo** account, sized at 40 NQ contracts
(about $22.5M notional), so the $10K was a move of about 13 points. No closed trades, no stop, no record.
*Spoken wording should be "was up ten thousand dollars on its first trade", not "made".*

The creator is not named or shown, and none of the clip's footage, audio or screenshots are used.

## Proxies used (read this before the numbers)

| Real thing | What we used | Why it matters |
|---|---|---|
| NQ (Nasdaq-100 futures) | **QQQ** 1-minute bars, Alpaca SIP, split-adjusted, 04:00–20:00 ET | QQQ tracks NQ intraday at ~0.99 correlation. Targets converted at NQ 28,000: 25 pts = 0.0893% of entry. Results are per-share QQQ, not MNQ contracts. |
| VIX | **VIXY** 15-minute closes | Alpaca has no index bars. VIXY is contango-distorted, so only its intraday *direction* is used. |
| "The Mag-7" | **Today's** list (AAPL, MSFT, NVDA, AMZN, GOOGL, META, TSLA) for the whole window | Survivorship: in 2016 nobody called these seven the Mag-7. |
| Stop (never stated) | Below/above the reclaim bar (structure stop), capped at 1× ATR(14) on 15m bars | Our choice; the clip gave none. |
| Gamma sizing, "whale flow", the don't-trade zone, Asia/London levels, Setups A/B | **Not modelled** | Not testable on free data, or never defined. Sizing is fixed: 0.5% of equity risked per trade. |

Thin early data: QQQ pre-market had ~35 one-minute prints per morning in 2016–17, so the 4-hour levels are
noisier in the early in-sample years.

## Method

- Window: 2016-01-01 → 2026-11-04. In-sample 2016–2021, out-of-sample (OOS) 2022-01-01 → 2026-11-04.
  Each split starts at $25,000. Rules were frozen before the first run and not changed after.
- **PRIMARY** = the full rule with both filters. **CORE** = the trigger with no filters.
- Costs: $0.01/share per side, plus $0.01/share extra on stop exits. Half-days dropped.
- Pass bar: **MAR (CAGR ÷ max drawdown) ≥ 0.5 and Sortino ≥ 1.0**, net, plus ≥150 trades, beats ≥90% of
  random-entry runs, positive after deleting the 5 best trades, and ≥5 of 9 sensitivity cells pass.

## 1. The famous rule fails, and is worse than random

| Gate (PRIMARY, OOS) | Value | Pass |
|---|---|---|
| Net MAR ≥ 0.5 | −0.18 | NO |
| Net Sortino ≥ 1.0 | −1.16 | NO |
| ≥150 trades | 1,451 | yes |
| Beats random entry (≥90th pct) | **0th pct** | NO |
| Positive after strip-top-5 | −$5,934 | NO |
| ≥5/9 grid cells pass | 0/9 | NO |

**Verdict in the source: ABANDON.**

| Config (net) | Trades | Total | CAGR | Max DD | MAR | Sortino | Win rate | Avg win R / avg loss R | Exp R | Median stop (NQ pts) |
|---|---|---|---|---|---|---|---|---|---|---|
| PRIMARY in-sample | 1,724 | −52.7% | −11.75% | 53.7% | −0.22 | −2.54 | 63.9% | 0.46 / −1.17 | −0.125 | 49.6 |
| **PRIMARY OOS** | **1,451** | **−22.1%** | −5.02% | 27.5% | **−0.18** | **−1.16** | **67.9%** | **0.42 / −1.06** | **−0.055** | **61.7** |
| CORE in-sample | 2,660 | −72.0% | −19.16% | 72.9% | −0.26 | −3.50 | 59.9% | 0.55 / −1.23 | −0.163 | 41.6 |
| CORE OOS | 2,165 | −39.4% | −9.84% | 40.2% | −0.24 | −1.89 | 63.4% | 0.52 / −1.08 | −0.066 | 52.5 |

**Before costs it still loses.** PRIMARY OOS gross: −5.8%, MAR −0.06, expectancy −0.019 R. CORE OOS gross:
−16.0%. Costs make it worse; they are not the reason it fails.

**Random-entry control (PRIMARY OOS, 200 runs).** Each run keeps every trade's date, direction, stop distance
and target, and moves the entry to a random 15-minute bar open between 09:45 and 15:00. Strategy −0.055 R;
random runs mean −0.005 R, 5th/50th/95th pct −0.037 / −0.006 / +0.027 R. **The strategy sits at the 0th
percentile.** (This randomises entry *time*, not direction.)

**Every year.** Expectancy was negative in every calendar year 2016–2026 for both PRIMARY and CORE. In
*returns*, CORE lost every year; PRIMARY lost every year except 2026 to 11-04 (+3.2%).

**Every setting.** Targets 20/25/30 pts × stop caps 0.75/1.0/1.5 ATR: OOS MAR −0.16 to −0.22, 0 of 9 pass.

**Six post-hoc variants, none pass** (D1 flip to breakout, D2 1R/2R targets, D3 morning only, D4 200-day
regime, D5 daily swing, D6 forward-drift check). Best OOS cell: D1 inverted 2R CORE, MAR 0.02, exp −0.018 R.
These were chosen after seeing the failure, so they are hypotheses, not results.

## 2. The win-rate trap

| PRIMARY OOS | Value |
|---|---|
| Win rate | 67.9% |
| Target | 25 NQ pts |
| Median stop | 61.7 NQ pts (R:R ≈ 0.41) |
| Average win / average loss | +0.42 R / −1.06 R |
| Win rate needed to break even at those sizes | ≈ 72% *(derived: 1.06 ÷ (0.42 + 1.06))* |
| Expectancy | −0.055 R per trade |

Exits: 68% hit the target, 32% hit the stop, 1% flat at end of day. Winning two trades in three doesn't help
when each loss is about two and a half wins.

## 3. The filter is real, but too thin

The VIX + Mag-7 filter was spun out into its own rule, **"alignment-continuation v0"**, and pre-registered
(frozen in a commit before any run): at 10:30 ET, if VIXY is falling and ≥4 of the
Mag-7 are above their open, go long (mirror for short); stop 1 ATR, target 2R, else flat at 15:55. Tested on
instruments never examined for it.

| Gate | SPY holdout | IWM holdout |
|---|---|---|
| Net MAR ≥ 0.5 | 0.20 **NO** | −0.04 **NO** |
| Net Sortino ≥ 1.0 | 1.01 yes | −0.17 **NO** |
| ≥150 trades | 1,493 yes | 1,493 yes |
| Strip-top-5 net P&L > 0 | +$12,907 yes | −$4,145 **NO** |
| Net exp R > always-long | 0.071 vs 0.016 yes | −0.012 vs −0.048 yes |
| **Holdout passes all** | **NO** | **NO** |

**Verdict in the source: FAIL. Closed, no re-tuning.**

| Run | Net total | Gross total | MAR net | MAR gross | Exp R net |
|---|---|---|---|---|---|
| SPY rule | +59.7% | +113.0% | 0.20 | 0.47 | +0.071 |
| SPY always-long 10:30 | +23.6% | +111.2% | 0.09 | 0.44 | +0.016 |
| IWM rule | −11.7% | +30.8% | −0.04 | 0.15 | −0.012 |
| IWM always-long | −51.0% | +0.9% | −0.12 | 0.00 | −0.048 |
| QQQ rule (in-sample reference, not a gate) | +78.0% | +150.5% | 0.29 | 0.66 | +0.081 |

- The filter does pick the better side: **+0.04 to +0.07 R** per trade over always-long on all three.
- Costs eat it: SPY's +113% gross becomes +59.7% net. Futures don't rescue it: MES/MNQ round trips cost about
  1 bp of notional vs about 0.3 bp for SPY at a penny a share.
- The pre-2016 QQQ holdout was dropped: Alpaca minute data starts 2016-01-01 for every symbol.
- Stated in advance as a weakness: SPY and IWM share the same filter days as the QQQ window where the idea
  was found. Fresh instruments, not fresh signal days.

## Audits

- Look-ahead: 5 random PRIMARY trades and 5 random holdout trades hand-checked. Levels used only once
  complete; filter decisions use only bars closed by 10:30.
- Diagnostics parity: the variant simulator reproduces v0's trades and P&L exactly.

## Sources

All numbers come from four write-ups produced before this episode was scripted, none re-run or re-tuned:
- **v0 backtest results:** gates, headline, gross, breakdowns, per-year, sensitivity grid, random-entry
  control, strip-top-5, data quality, look-ahead audit.
- **Post-hoc diagnostics:** the six variants (D1–D6) and the simulator parity check.
- **Pre-registration + holdout results:** the frozen alignment-continuation rules and the SPY/IWM gate table.
- **Rules extraction:** the clip's spoken and on-screen rules, the gaps, and the interpretation tested.

The primary run's trade log is published with this README as [`data/trades_v0_primary.csv`](data/trades_v0_primary.csv) (3,175 trades). The backtest code is not published.

*Not investment advice. Nothing here trades.*
