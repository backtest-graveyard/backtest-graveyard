# Ep22 — 0DTE options, "really quite profitable"

**Verdict: real edge, wrong trade. The volatility premium behind selling 0DTE options is genuine. But unlevered, the trade lost to just holding the index under every pricing assumption tested, five real premium-selling funds all trailed their index, and the "cheap protection" butterfly pays at −15% and nothing in a real crash.**

**Video:** The Backtest Graveyard, Episode 22 (2026-12-01).

The claim: in an interview published 2026-08-27 ([YouTube `EAfZR3qmdJo`](https://www.youtube.com/watch?v=EAfZR3qmdJo)), a well-known options author describes selling same-day index options and says it's been "really quite profitable." Cited here as commentary. Not affiliated, not endorsed. The interview gives no entry time, stop, sizing or track record, so what's tested below is the trade as described.

## The trade, as described

An iron condor on SPY/SPX that expires the same day. Sell an option a little above the market and one a little below for about **$0.50 a share** in total, buy two further-out options as wings, hold to the close. The strike width is set by the credit target, not a fixed distance (narrow on calm days, wide on jumpy ones). He also rolls the challenged side during the day; that isn't modeled.

## 1. Unlevered, it loses to the index under every assumption

SPY, 2018-01 → 2026-09-04, 2,181 trading days, Alpaca SIP daily bars. Each morning solve for the strike width that nets $0.50, enter at the open, hold to the close. Wings 1.0% beyond the shorts, paid for. Costs $0.05/share/day. Fully collateralized, no leverage.

The result hinges on one number you can't see without historical 0DTE chains: how rich implied vol is versus the move that follows. So it's swept, with IV proxied from trailing 20-day realized vol:

| Assumed 0DTE IV | Median strikes | CAGR | Sortino | MaxDD | MAR |
|---|---|---|---|---|---|
| 1.15× trailing RV *(premium assumed)* | ±1.10% | **13.64%** | 5.30 | −4.10% | 3.33 |
| 1.05× | ±0.97% | 8.98% | 3.07 | −6.29% | 1.43 |
| 1.00× *(no premium)* | ±0.91% | 6.37% | 2.05 | −8.01% | 0.80 |
| 0.95× *(adverse)* | ±0.85% | 3.49% | 1.05 | −9.98% | 0.35 |
| **SPY buy & hold (total return)** | — | **14.43%** | 0.96 | −34.18% | 0.38 |

![the sweep](charts/chart_sweep.png)

The modeled risk is genuinely low, and on MAR the condor beats SPY in every row except the adverse one. That's the honest positive, and it's also the trap: the only way past the index on return is leverage. On the tighter days (2024 on, strikes about ±0.66%) SPY touched a short strike intraday on 49.7% of sessions, and the worst simulated days (2025-11-20, −$628/contract; 2025-10-10, −$627) each erased about 13–15 clean days. Those losses cluster on gap days, which is exactly when an equity portfolio is also down. No levered version was backtested.

## 2. The real-money check: five live funds

Total return, dividend-adjusted (Alpaca `adjustment=all`), pulled 2026-09-06.

| Fund | Strategy | Since | CAGR | Benchmark CAGR | Fund maxDD | Bench maxDD |
|---|---|---|---|---|---|---|
| QQQY | 0DTE put-spread selling, NDX | 2023-09 | 15.7% | QQQ 24.9% | −19.0% | −22.8% |
| QDTE | 0DTE covered call, NDX | 2024-03 | 20.3% | QQQ 21.8% | −22.9% | −22.8% |
| XDTE | 0DTE covered call, S&P | 2024-03 | 16.5% | SPY 18.9% | −19.1% | −18.8% |
| PUTW | monthly put-write, S&P | 2019-01 | 7.7% | SPY 14.8% | −28.4% | −33.8% |
| JEPI | covered call, S&P | 2020-05 | 11.2% | SPY 18.1% | −13.7% | −24.5% |

![five funds](charts/chart_funds.png)

All five trailed their index on return. The two 0DTE covered-call funds took about the same drawdown as their index while earning less. (JEPI, PUTW and QQQY did have shallower drawdowns than their index; JEPI is also covered in Ep18.) The simulation says "less return, much less risk." Real execution says less return, and for the 0DTE funds, about the same risk. Where they disagree, the funds win: they carry none of the modeling assumptions.

## 3. The "cheap protection" butterfly

From the end of the interview: a far out-of-the-money put butterfly on SPX as cheap downside protection. Tested as an overlay on buy-and-hold.

**Method.** SPX + VIX 1990-01 → 2026-09 (36.7 years), equity leg = S&P 500 total return, T-bill rates. Far-OTM puts priced off a skew surface fitted to the live SPY chain (1,349 observations, 13 expiries, 2026-09-04; mean absolute error 2.4 IV-ratio points), ATM IV = VIX × 0.908, skew flattening with VIX. 3% half-spread per leg. Monthly entry, sized to an annual premium budget. About 90 configurations.

| Structure (60 DTE, 1%/yr) | CAGR | maxDD | MAR |
|---|---|---|---|
| **Unhedged S&P 500 TR** | **10.93%** | **−55.25%** | **0.20** |
| fly 95/85/75 | 10.54% | −55.04% | 0.19 |
| BWB 95/85/80 | 10.50% | −54.67% | 0.19 |
| BWB 95/85/70 | 10.65% | −55.00% | 0.19 |
| put spread 95/85 | 10.49% | −54.26% | 0.19 |
| plain put 0.90 | 10.04% | −54.74% | 0.18 |

Across the 48-config grid (8 structures × 30/60/90 DTE × 0.5%/1% budgets), 0 beat the baseline. ΔCAGR ran −0.05% to −1.02%; drawdown relief never exceeded 2.02 points. Hedge buyers recovered about **54¢ per $1** of premium.

**It pays at −15%, not in a crash.** Payoff at expiry per $1, fly 95/85/75: 14.7× at −15%, 0 by −25%, 0 at −30% to −50%.

![payoff](charts/chart_payoff.png)

**It did little in the crisis that mattered.** Entered during each crisis, held to expiry: GFC (SPX −56.8%) net **+0.18% of NAV**; dot-com +2.69%; COVID +1.49%; 2022 +1.08%; Q4 2018 +1.04%.

**It pays on a date.** The fly bought 2020-02-19 (cost 16.80 pts) had zero intrinsic value at the 2020-03-23 bottom (SPX −33.9%) and paid 334.95 at the 2020-04-17 expiry (~20×), a month after the bottom.

![covid](charts/chart_covid.png)

**The honest caveat.** Nearly all the potential is in the exit. Hold-to-expiry recovers 54¢; mechanical exits tested recovered 61–82¢; a perfect-foresight exit recovers 172¢ (CAGR 14.15%, MAR 0.34, beats baseline). Getting there means capturing about 57% of a perfect exit, by judgment, over ~440 positions. That's a claim about skill this repo can't verify.

## For your notebook

- The volatility premium is real (54¢ back per $1 for buyers over 36 years). It's small next to the equity premium on the same capital.
- Protection costs real money. Buy it on purpose.
- If a 50%+ drawdown would break your plan, no structure here moved it more than ~3 points. Asset allocation is the lever that works.
- Strikes set by a fixed premium (vol-adaptive) is a good idea. Untested here on its own.

## Method notes / caveats

- No historical option chains: Alpaca options history starts Feb 2024. The 0DTE sim proxies IV from trailing realized vol (hence the sweep); the butterfly uses a skew surface calibrated to one calm day. The butterfly result survives every put being priced 40% below model (recovery 88.8¢, still losing).
- The 0DTE sim is open→close on daily bars: no intraday path, no rolling. It also treats every day from 2018 as tradeable, before every-day SPY expirations existed. It's a model of the trade, not a replay.
- The fund table is live, real-execution evidence and needs none of those assumptions.
- The original analysis scripts weren't preserved in a reproducible form, so this folder publishes the result tables (`source_numbers.json`) and the charts built from them, not code. Evaluated 2026-09-06.

*Nothing here is investment advice. Not licensed for that. One person's research: could be right, could be wrong. If you find an error, open an issue.*
