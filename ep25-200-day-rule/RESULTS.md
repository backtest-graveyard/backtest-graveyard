# The 200-Day Rule on SPY and Bitcoin — Kill-Test (Backtest Graveyard source, Ep25)

**Date:** 2026-10-22, revised 2026-10-23 after review (bear windows now cover each arm's whole episode; round trips are closed counts; Ep16 split now computed in code) · **Channel:** The Backtest Graveyard
**Question:** the most-quoted line in technical analysis, *"nothing good happens below the 200-day moving average."* The rule: own the market while its price is above its 200-day average, sell to cash when it closes below, and buy back when it closes above again. Does it beat simply holding the S&P 500? Does it beat holding Bitcoin, the other place people swear by it?
**Code:** `backtest_200day.py`. It's re-runnable, keys are never printed, and it's PII-clean. `curve_data.json` holds every number below.
**Relation to Ep16 (golden cross):** Ep16 tested the plain price-above-the-200-day line as its twist, on 100 years of Fama-French market data, and found it *beat* buy-and-hold (11.2% vs 10.3%). This episode tests the same line on the fund you can actually buy, SPY, since 1993, and on Bitcoin. **The two results agree.** On Ep16's own 100-year data, the line returned **8.6% a year vs 10.9%** for buy-and-hold over 1993-11-11 to 2026-07, and **12.4% vs 10.0%** over 1926-07 to 1993-11-11 (12.41/9.94 and 8.60/10.93; `ep16_split()` in `backtest_200day.py` reruns Ep16's own engine, imported read-only from `../ep16-golden-cross/`, and writes them to `curve_data.json` → `ep16_split`). **The line's whole century of outperformance came before 1993.**

## Data and method

- **Fetch:** first run fetched 2026-10-22. The cache was not kept, so the 2026-10-23 revision re-fetched (`--refresh`, timestamp `2026-10-23T00:21:19-04:00` in `curve_data.json`) and cut every series at the first run's last bars (`END` in the code: SPY 2026-10-22, Bitcoin 2026-10-21). Both last bars are finished sessions as of that fetch. Every non-bear number reproduced; the largest drift was $0.73 on the rule's ending $10k ($164,511.76 → $164,512.49), Yahoo adjusted-close rounding.
- **SPY**: Yahoo Finance daily via yfinance, 1993-01-29 to 2026-10-22. The signal uses the plain closing price, the way everyone draws the line. Returns use the adjusted close, so dividends are reinvested.
- **Bitcoin**: Yahoo BTC-USD daily close, 2014-09-17 to 2026-10-21. Bitcoin trades every day, so its 200-day average is 200 daily candles. **Cross-check:** against Alpaca's BTC/USD daily bars from 2021-01-01 (2,120 days), the median price gap is 0.04% and the max is 3.7%. Above/below-the-line readings agree on **99.9%** of days.
- **Cash** earns the 13-week T-bill rate (Yahoo ^IRX), not 0%.
- **No lookahead.** The signal is read at day t's close and acted on at the **next** close. Same-close execution is shown as a sensitivity: it's what most backtests assume, and here it does slightly *worse*.
- **Costs:** 5 bps one-way per switch for SPY, 25 bps for Bitcoin (exchange fee plus spread).
- **Window:** both rule and buy-and-hold start the first day the 200-day average exists. SPY runs 1993-11-11 to 2026-10-22 (33 years). Bitcoin runs 2015-04-04 to 2026-10-21 (11.5 years).
- Ranked by **MAR = CAGR / MaxDD** (channel standard). The pass bar is MAR ≥ 0.50 AND Sortino ≥ 1.00.

## Headline

**On the S&P 500 the 200-day rule is a seatbelt that costs half the trip.** Since 1993 it cut the worst drawdown from **−55% to −22%**, and **$10,000 grew to $164,512 vs $295,551** just holding SPY. That's **56% of the money, 1.95 pts a year behind**. After tax it's **7.1% vs 10.3%**.

**The quantified surprise: the same rule works better on Bitcoin than on the S&P 500.** On Bitcoin it kept **93% of buy-and-hold's money** ($3.09M vs $3.31M per $10k, 64.3% vs 65.3% a year) while cutting the worst drop from **−83% to −64%**. In the 2021–22 crash it held Bitcoin's loss to **−55% against −77%**. It's the only market tested where the rule clears the channel's bar (MAR 1.00, Sortino 1.84). Buy-and-hold Bitcoin also clears it, at a lower MAR of 0.78.

**Verdict: half the crash, half the money** (S&P). On Bitcoin, the seatbelt is nearly free.

## Results (ranked within each market by MAR)

| Strategy | Window | CAGR | MAR | Sortino | MaxDD | Worst yr | Vol | In mkt | Round trips | $10k → | Bar |
|---|---|--:|--:|--:|--:|--:|--:|--:|--:|--:|:--:|
| **SPY 200-day rule** | 1993-11..2026-10 | **8.9%** | **0.40** | 1.08 | **−22.1%** | 2022 −15.5% | 12% | 75% | 111 | **$164,512** | fail |
| SPY buy & hold | 1993-11..2026-10 | **10.8%** | 0.20 | 0.92 | −55.2% | 2008 −36.8% | 19% | 100% | 0 | **$295,551** | fail |
| **BTC 200-day rule** | 2015-04..2026-10 | **64.3%** | **1.00** | 1.84 | **−64.3%** | 2018 −43.8% | 52% | 61% | 37 | **$3,088,921** | PASS |
| BTC buy & hold | 2015-04..2026-10 | 65.3% | 0.78 | 1.63 | −83.4% | 2018 −73.6% | 65% | 100% | 0 | $3,311,508 | PASS |

**SPY:** the rule doubles the MAR (0.40 vs 0.20) and roughly halves the volatility, and it still fails the bar. It gives up 1.95 pts a year, which compounds over 33 years into 44% less money.

**Bitcoin:** the rule gives up about 1 pt a year out of 65, keeps 93% of the money, and takes 19 pts off the worst drawdown. Both pass. The rule passes by more.

## Kill-Test 1: bear by bear (did it dodge the crashes?)

**How the windows are set (revised 2026-10-23).** The first version cut each bear at the market's own top and bottom, which chopped off the rule's own drawdowns and flattered it. The rule often peaks *before* the market (SPY 1999-07-16 and 2007-07-19, Bitcoin 2021-04-13), because whipsaw starts in the choppy top, and it keeps losing *after* the market's low (spring 2009, Bitcoin into 2023), because it gets whipsawed on the way back up. Each window now opens before both arms' last high and closes after both arms' troughs, and each arm is measured from its own high to its own low inside it. Each high is that arm's all-time high, except Bitcoin 2020, where neither arm had regained its 2017 high, so the window starts at the pre-crash high. For both arms, moving any start 6 to 12 months earlier, or any end 6 months later, changes nothing. Bitcoin 2020 is the exception both ways: an earlier start picks up the 2019 high, and a later end runs into the 2021 top.

| Bear | Window | Buy & hold (peak → trough) | 200-day rule (peak → trough) | Saved |
|---|---|--:|--:|--:|
| SPY 2000–02 dot-com | 1999-07..2003-12 | −47.5% (2000-03-24 → 2002-10-09) | −21.5% (1999-07-16 → 2000-05-23) | +26.1 pts |
| SPY 2008 crisis | 2007-07..2009-12 | −55.2% (2007-10-09 → 2009-03-09) | **−22.1%** (2007-07-19 → 2009-07-09) | **+33.1 pts** |
| SPY 2020 COVID | 2020-01..2020-12 | −33.7% (2020-02-19 → 2020-03-23) | −12.5% (2020-02-19 → 2020-03-02) | +21.2 pts |
| SPY 2022 rate shock | 2022-01..2023-06 | −24.5% (2022-01-03 → 2022-10-12) | −21.5% (2022-01-03 → 2023-03-22) | +3.0 pts |
| BTC 2018 crypto winter | 2017-12..2019-06 | −83.4% (2017-12-16 → 2018-12-15) | −64.3% (2017-12-16 → 2018-02-05) | +19.1 pts |
| BTC 2020 COVID | 2020-01..2020-12 | −51.9% (2020-02-12 → 2020-03-12) | −25.5% (2020-02-12 → 2020-05-11) | +26.4 pts |
| BTC 2021–22 bear | 2021-04..2023-03 | −76.6% (2021-11-08 → 2022-11-21) | **−55.2%** (2021-04-13 → 2023-03-10) | +21.4 pts |

Old (market-top-to-bottom windows) → new: SPY dot-com rule −17.0% → −21.5%, 2008 −12.7% → −22.1%, 2022 −14.6% → −21.5%; BTC 2020 −24.8% → −25.5%, 2021–22 −36.0% → −55.2%. SPY 2020 and BTC 2018 unchanged. Buy-and-hold unchanged everywhere.

**It comes out ahead in every bear on both markets, by 3 to 33 pts.** SPY 2008 was −22% instead of −55%, which is the rule's worst drawdown of the whole 33 years. SPY 2022 is the weak one: the rule was whipsawed through 2022 and into March 2023 and saved only 3 pts. **The one honest catch is Bitcoin 2018.** Bitcoin's price had run so far above its 200-day line in December 2017 that the line was too far below to help. The rule rode the first −64% before the price ever crossed it. The line is 200 days behind, so a parabolic top leaves it a long way back.

## Kill-Test 2: does it beat buy-and-hold on money?

- **SPY: no.** 8.9% vs 10.8% a year. $164,512 vs $295,551 per $10k, so **56% of the money**. The rule beat SPY in only **5 of 34** calendar years (2001, 2002, 2008, 2018, 2022, every one a down year), tied 5 (in the market all year) and lost 24. Being out 25% of the time, mostly earning T-bills, is a big compounding drag in a market that went up.
- **Bitcoin: nearly.** 64.3% vs 65.3%, so 93% of the money. It beat buy-and-hold in only **3 of 12** calendar years (2018, 2022 and 2026 through Oct 21), tied 2 and lost 7. It lost most of the up years (and the choppy 2025) and won huge in the two crash years: **2018 −44% vs −74%, 2022 +2% vs −64%.**
- **Subperiods.** SPY 1993–2009: rule **8.2%** vs 7.5% (it *won*, with a −22% vs −55% drawdown). SPY 2010–2026: rule **9.4% vs 14.0%**, losing 4.6 pts a year in a market with few long bears. BTC 2015–20: 128.5% vs 128.2%, a tie with −64% vs −83%. BTC 2021–26: 18.3% vs 19.9%, with −55% vs −77%.

## Kill-Test 3: whipsaw (the part nobody puts on the chart)

- **SPY: 111 closed round trips in 33 years. 65 of them (59%) lost money. 78 lasted 30 days or less. The median trip lasted 9 days and lost 0.3%.** Most of the time the price crosses the line, you act, and it crosses back. You pay the spread both ways and usually sell lower than you bought.
- **Bitcoin: 37 round trips. 22 (59%) lost money, 28 lasted 30 days or less, and the median trip lasted 5 days and lost 1.0%.**
- **Both markets lose on most trips and make it all back on a handful of long ones.** SPY's best five ran 1995-01 (+41%), 1996-08 (+66%), 2012-11 (+40%), 2016-06 (+33%) and 2020-07 (+46%). **Miss those five and sit in T-bills instead, and SPY's rule drops to 3.5% a year** ($31,533). Bitcoin's best trip, 2015-10 to 2018, was +2,962%. Without its top five, Bitcoin's rule *loses* money (−4.7% a year). The same is true of buy-and-hold, which also needs those runs. But the rule pays whipsaw tolls between them.

## Kill-Test 4: the knobs (lag, EMA, bands, monthly, costs)

| Variant | SPY CAGR / MaxDD / trips | BTC CAGR / MaxDD / trips |
|---|--:|--:|
| Base: SMA-200, act next close | 8.9% / −22.1% / 111 | 64.3% / −64.3% / 37 |
| Act the same close (no lag) | 8.2% / −24.5% / 111 | 59.9% / −70.4% / 37 |
| EMA-200 instead of SMA | 8.4% / −26.4% / 127 | 60.1% / −64.3% / 49 |
| Need 1% through the line | 9.3% / −22.3% / 48 | 62.9% / −64.3% / 25 |
| Need 3% through the line | 10.4% / −21.0% / 16 | 65.8% / −64.3% / 15 |
| **Check once a month (month-end)** | **10.3% / −26.3% / 21** | 53.8% / −65.0% / 12 |
| Zero costs | 9.2% / −21.2% / 111 | 67.0% / −64.3% / 37 |
| 4× costs | 7.8% / −24.7% / 111 | 56.5% / −64.3% / 37 |

Trips are closed round trips (the first version printed switches ÷ 2, which counted the open trip as a half and rounded 111.5 up to 112).

- **Fewer, slower decisions fix most of the S&P damage.** A buffer or a once-a-month check cuts the trips from 111 to 16–21 and gets back most of the lost return. The 3% band was picked *after* seeing the data, so treat it as a direction, not a number. It lands at MAR 0.497, a hair under the bar.
- **On Bitcoin, the monthly check is worse** (53.8% vs 64.3%). Bitcoin moves too fast for a once-a-month look.
- EMA vs SMA barely matters. Costs matter more for Bitcoin (25 bps per side) than for SPY.

## Kill-Test 5: the monthly version, out-of-sample

The once-a-month version is the published one: Mebane Faber, *A Quantitative Approach to Tactical Asset Allocation* (2007), using a 10-month average, about the same as 200 days. **After publication (2007-06 to 2026-10), SPY monthly made 8.9% a year with a −26% max drawdown. Buy-and-hold made 10.6% with −55%, and the daily rule 8.0% with −22%.** The monthly rule kept its drawdown edge out-of-sample, and it still trailed buy-and-hold by 1.75 pts a year. Its full-window near-tie (10.3% vs 10.8%) leans on the 1990s and 2000s: over the full window it gets back 1.42 of the daily rule's 1.95-pt gap a year, but after publication only 0.83 of 2.58. The script says so ("most of that catch-up happened before it was published"). Monthly bears (same windows as KT1): 2000–02 −11.4%, 2008 −10.1%, 2020 −12.4%, **2022 −26.3%, which is worse than buy-and-hold's −24.5%** and is the monthly rule's worst drawdown of the whole window.

## Kill-Test 6: taxes

The model taxes each exit's gain at 32% if held a year or less and 15% if longer, carries losses forward, and taxes T-bill interest at 32%. Buy-and-hold is taxed once, at 15% long-term, on the final sale. SPY's dividends are taxed in both and are left out of both.

| | Pre-tax | After-tax |
|---|--:|--:|
| SPY 200-day rule (daily) | 8.87% | **7.05%** |
| SPY monthly check | 10.30% | 8.72% |
| SPY buy & hold | 10.83% | **10.28%** |
| BTC 200-day rule | 64.29% | 55.64% |
| BTC buy & hold | 65.28% | 62.60% |

**104 of SPY's 111 closed trips (and 35 of Bitcoin's 37) were held a year or less, so every winner was taxed as short-term income.** In a taxable account the S&P gap widens from 1.95 to 3.2 pts a year. **Run it in an IRA or not at all.**

## What survives (salvage beat, the strategy positives)

1. **The crash protection is real and big, in every bear on both markets.** SPY in 2008 fell −22% instead of −55%, and in 2000–02 −21% instead of −48%. Bitcoin in 2021–22 fell −55% instead of −77%. The weak spot is SPY 2022, only 3 pts saved (and the monthly version did worse than holding there). If a −55% drawdown is what would make you sell at the bottom and never come back, the line keeps you in the game. It roughly doubles the S&P's MAR (0.20 to 0.40).
2. **On Bitcoin the seatbelt is nearly free.** It kept 93% of the money, took 19 pts off the worst drop, and passes the bar by more than holding does. Bitcoin's crashes are deep and slow enough for a 200-day line to matter. The S&P's mostly aren't.
3. **If you use it on the S&P, check it once a month and do it in an IRA.** The month-end check (the published Faber 2007 version) cut the trips from 111 to 21, recovered most of the return (10.3% vs 8.9%), held the worst drawdown to −26%, and kept its drawdown edge after publication. It still trails buy-and-hold by about 1.75 pts a year since 2007. That's the price of the seatbelt, and it's the honest number to weigh.

## Honest caveats

- **This is the same line Ep16 said beat buy-and-hold over a century.** Both are true. The century edge came from 1926–1993 (the Depression, long grinding bears). Since 1993 the line has lost on money.
- **Bitcoin has one history, and it's 11.5 years.** Its best trip (+2,962%, 2015–2018) is most of everyone's return, rule or not. Bitcoin's rule passes the bar, but on a sample this short and this dominated by one run, "passes" is a description, not a promise.
- The S&P 3% band looks great and was picked after the fact. Treat it as data-mined.
- SPY's dividends are taxed identically in both arms and left out of the tax model, so after-tax numbers slightly overstate both. The gap between them is what matters.

## Verdict

**HALF THE CRASH. HALF THE MONEY.** On the S&P 500 since 1993, the 200-day rule cut the worst crash by more than half and left you with 56% of the money, and 59% of its trades lost. In a taxable account it's worse. **On Bitcoin, the same rule nearly matched buy-and-hold while taking 19 to 26 pts off every crash.** If you want the seatbelt on the S&P, check it monthly, in an IRA, and accept that it costs you about 1.75 pts a year. Of the two markets tested, Bitcoin is where this line earned its reputation: it clears the bar there, but so does just holding Bitcoin, so it is a keeper, not a survivor.

*Not investment advice. SPY and BTC-USD from Yahoo Finance (yfinance). Bitcoin cross-checked against Alpaca BTC/USD (2021–2026, 99.9% same-side agreement). T-bills from ^IRX. One person's research, and it could be wrong. If you find an error, open an issue.*
