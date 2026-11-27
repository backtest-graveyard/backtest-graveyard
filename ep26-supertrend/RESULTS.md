# Supertrend — Kill-Test (Backtest Graveyard source, Ep26)

**Date:** 2026-10-22, revised 2026-10-23 (review fixes; then KT2's bear windows re-cut to each arm's whole episode, as in Ep25) · **Channel:** The Backtest Graveyard
**Question:** Supertrend is TradingView's built-in trend indicator: a line that sits under the price in green while the trend is up and flips over it in red when the trend breaks. The trade people post is simple: green = own it, red = get out (or go short). Does it beat just holding? And does it beat the slower 200-day rule from Ep25, which it's usually sold as an upgrade on?
**Code:** `backtest_supertrend.py`. It's re-runnable, PII-clean and places no orders. `curve_data.json` holds every number below, and `trades_spy.csv` / `trades_qqq.csv` / `trades_btc.csv` hold every closed trade (entry, exit, net return after costs, days held).

## Data and method

- **Indicator:** Pine's `ta.supertrend` with TradingView's defaults, **ATR length 10, factor 3** (Wilder ATR). The bands ratchet only toward the price, and the trend flips when the close crosses the current final band. The code reproduces Pine's logic line for line.
- **Markets, primary (no survivorship issue):**
  - SPY, 1993-11-11 to 2026-10-22
  - QQQ, 1999-12 to 2026-10
  - Bitcoin (BTC-USD), 2015-04-04 to 2026-10-21 (Yahoo had no completed 10-22 Bitcoin bar at the original fetch; the 2026-10-23 rerun is truncated to 10-21 to match)
  - Every market starts on the first day its 200-day line exists, so the windows match Ep25 exactly. SPY buy-and-hold is $295,551 per $10k and the 200-day rule $164,512 in both episodes.
- **Secondary:** the channel's 55 large US stocks (same list as the RSI-2 and MACD tests), 2010–2026. **These are today's large caps, so this leg is survivorship-biased.** Every one of them went up over the window, and that flatters buy-and-hold. It's used only for "how often did Supertrend beat holding the same stock", never as a headline return.
- **Same engine as Ep25:**
  - The signal is read at the close and traded at the **next** close.
  - Cash earns T-bills (^IRX).
  - Costs are 5 bps one-way per switch for ETFs and stocks, 25 bps for Bitcoin.
  - Returns are total return. The indicator uses the plain chart high/low/close.
- **Data:** Yahoo Finance via yfinance. Ranked by **MAR** (channel standard). The pass bar is MAR ≥ 0.50 AND Sortino ≥ 1.00.

## Headline

**Supertrend kept 29% of the money on the S&P 500.** $10,000 in SPY since 1993 grew to **$295,551** held, **$164,512** with Ep25's 200-day rule, and **$84,700** with Supertrend (6.7% a year vs 10.8%). **The "faster, smarter" trend line did worse than the slow one it's supposed to improve on.** In a taxable account it made **4.6% a year vs 10.3%**, because all 128 of its trades were short-term.

**The quantified surprise is how good it looks while it loses.** It wins about half its trades (51% on SPY), the average win is twice the average loss (+5.8% vs −2.8%), and the profit factor is above 2. Those are the kind of numbers TradingView's Strategy Tester shows you (its profit factor is on dollar P&L, ours on trade returns), and it all looks profitable. It still lost to holding by 4 pts a year, because it spent 40% of the time in cash while the market went up. **And on 55 large US stocks it beat holding the same stock on return 0 times out of 55.** (Survivorship flatters holding here. Even so, zero.)

**Verdict: it wins the trades and loses the money.**

## Results (same windows as Ep25)

| Strategy | Window | CAGR | MAR | Sortino | MaxDD | Worst yr | In mkt | Round trips | $10k → | Bar |
|---|---|--:|--:|--:|--:|--:|--:|--:|--:|:--:|
| **SPY Supertrend (10, 3)** | 1993-11..2026-10 | **6.7%** | 0.26 | 0.91 | −25.3% | 2000 −14.9% | 60% | 128 | **$84,700** | fail |
| SPY 200-day rule (Ep25) | 1993-11..2026-10 | 8.9% | 0.40 | 1.08 | −22.1% | 2022 −15.5% | 75% | 112 | $164,512 | fail |
| SPY buy & hold | 1993-11..2026-10 | **10.8%** | 0.20 | 0.92 | −55.2% | 2008 −36.8% | 100% | 0 | **$295,551** | fail |
| **QQQ Supertrend (10, 3)** | 1999-12..2026-10 | 6.8% | 0.17 | 0.71 | −39.3% | 2002 −21.6% | 58% | 104 | $58,915 | fail |
| QQQ 200-day rule | 1999-12..2026-10 | 9.6% | 0.23 | 0.87 | −42.0% | 2022 −15.0% | 73% | 86 | $117,380 | fail |
| QQQ buy & hold | 1999-12..2026-10 | 8.7% | 0.10 | 0.64 | −83.0% | 2008 −41.7% | 100% | 0 | $93,574 | fail |
| **BTC Supertrend (10, 3)** | 2015-04..2026-10 | 50.7% | 0.85 | 1.78 | −59.7% | 2022 −47.5% | 50% | 58 | $1,138,709 | PASS |
| BTC 200-day rule | 2015-04..2026-10 | 64.3% | 1.00 | 1.84 | −64.3% | 2018 −43.8% | 61% | 38 | $3,088,921 | PASS |
| BTC buy & hold | 2015-04..2026-10 | 65.3% | 0.78 | 1.63 | −83.4% | 2018 −73.6% | 100% | 0 | $3,311,508 | PASS |

- **SPY:** 29% of the money held, 51% of the 200-day rule's.
- **QQQ:** 63% of the money held. QQQ's window starts at the top of the dot-com bubble, so holding it was brutal (−83%). Even there, Supertrend finished behind the 200-day rule ($59k vs $117k).
- **Bitcoin:** 34% of the money held. Bitcoin's rule passes the bar, as everything on Bitcoin did in this window, but at a third of the money. **2021–2026 it made 0.3% a year while holding made 19.9%.**

## Kill-Test 1: the Strategy Tester illusion (win rate, profit factor)

| | Trades | Win rate | Avg win | Avg loss | Profit factor | Median hold |
|---|--:|--:|--:|--:|--:|--:|
| SPY | 128 | 51% | +5.8% | −2.8% | 2.17 | 42 days |
| QQQ | 104 | 52% | +7.6% | −4.5% | 1.83 | 41 days |
| Bitcoin | 58 | 48% | +35.2% | −9.1% | 3.63 | 29 days |

(Profit factor here is the simple sum of winning trade returns over losing ones. TradingView uses dollar P&L, but the sign and the story are the same.) **Every one of these would look like a winning system in a strategy tester. None of them beat holding.** The tester compares the strategy to zero, not to the market it's sitting out of. Supertrend was in cash 40–50% of the time, and the market went up during plenty of that.

## Kill-Test 2: bear by bear (the real positive)

**How the windows are set (revised 2026-10-23, same method as Ep25).** The first version cut each bear at the market's own top and bottom (SPY 2008 was 2007-10..2009-03). That chopped off the trend lines' own losses: they often peak before the market does and keep getting whipsawed after its low. Each window now opens before every arm's last high ahead of the bear and closes after every arm's trough, through the recovery, and each arm is measured from its own high to its own low inside it. SPY and Bitcoin use Ep25's windows, with three starts moved earlier so the window holds Supertrend's own high: SPY dot-com 1999-07 → 1999-01 (Supertrend's high was 1999-05-13), SPY 2008 2007-07 → 2007-01 (2007-06-04), SPY 2022 2022-01 → 2021-07 (2021-11-18), Bitcoin 2021–22 2021-04 → 2020-10 (2021-01-08). None of those moves changes a buy-and-hold or 200-day number, so every 200-day figure below is Ep25's published one. QQQ wasn't in Ep25. It gets the SPY windows, except dot-com, which starts with the data (QQQ's 200-day line first exists 1999-12-21). Moving any start 6 months earlier, or any end 6 months later, changes nothing, except Bitcoin 2020 both ways (as in Ep25). Peak and trough dates for every arm are in `curve_data.json` → `bears`.

| Bear | Window | Hold | Supertrend (peak → trough) | 200-day (peak → trough) |
|---|---|--:|--:|--:|
| SPY 2000–02 | 1999-01..2003-12 | −47.5% | −25.3% (1999-05-13 → 2003-03-31) | **−21.5%** (1999-07-16 → 2000-05-23) |
| SPY 2008 | 2007-01..2009-12 | −55.2% | −24.7% (2007-06-04 → 2009-03-20) | **−22.1%** (2007-07-19 → 2009-07-09) |
| SPY 2020 COVID | 2020-01..2020-12 | −33.7% | −16.5% (2020-01-17 → 2020-03-09) | **−12.5%** (2020-02-19 → 2020-03-02) |
| **SPY 2022** | 2021-07..2023-06 | −24.5% | **−15.5%** (2021-11-18 → 2022-07-26) | −21.5% (2022-01-03 → 2023-03-22) |
| **QQQ 2000–02** | 1999-12..2003-12 | −83.0% | **−39.3%** (2001-12-06 → 2002-09-05) | −42.0% (2000-03-27 → 2003-03-31) |
| QQQ 2008 | 2007-01..2009-12 | −53.4% | −22.6% (2008-06-05 → 2009-01-20) | **−20.8%** (2007-10-31 → 2009-05-22) |
| **QQQ 2020 COVID** | 2020-01..2020-12 | −28.6% | **−19.7%** (2020-09-02 → 2020-11-10) | −21.9% (2020-02-19 → 2020-03-27) |
| **QQQ 2022** | 2021-07..2023-06 | −35.1% | **−15.3%** (2022-03-29 → 2023-01-19) | −19.9% (2021-12-27 → 2023-03-10) |
| **BTC 2018** | 2017-12..2019-06 | −83.4% | **−41.0%** (2017-12-16 → 2019-01-13) | −64.3% (2017-12-16 → 2018-02-05) |
| **BTC 2020 COVID** | 2020-01..2020-12 | −51.9% | **−21.3%** (2020-02-12 → 2020-04-15) | −25.5% (2020-02-12 → 2020-05-11) |
| BTC 2021–22 | 2020-10..2023-03 | −76.6% | −59.7% (2021-01-08 → 2022-11-10) | **−55.2%** (2021-04-13 → 2023-03-10) |

Old (market-top-to-bottom windows) → new, Supertrend: SPY 2000–02 −23.5% → −25.3%, 2008 −20.7% → −24.7%, COVID −16.3% → −16.5%, 2022 −14.6% → −15.5%; QQQ 2000–02 −39.3% (same), 2008 −22.6% (same), COVID −11.1% → −19.7%, 2022 −13.5% → −15.3%; BTC 2018 −39.3% → −41.0%, COVID −14.8% → −21.3%, 2021–22 −55.2% → −59.7%. 200-day: SPY 2000–02 −17.0% → −21.5%, 2008 −12.7% → −22.1%, 2022 −14.6% → −21.5%; QQQ 2000–02 −39.1% → −42.0%, 2008 −16.4% → −20.8%, 2022 −17.7% → −19.9%; BTC COVID −24.8% → −25.5%, 2021–22 −36.0% → −55.2% (SPY, BTC match Ep25's revision). Buy-and-hold unchanged everywhere.

**Supertrend cut every one of these 11 crashes on SPY, QQQ and Bitcoin.** (Not every stock: on the 55-stock leg its max drawdown was shallower in 43 of 55 and deeper in 12.) **Against the 200-day rule it's close to a coin flip: shallower in 6 of the 11, deeper in 5.** The clear wins are Bitcoin's fast crashes: Bitcoin 2018, where the 200-day line was too far below the price to help (−41% vs −64%), and Bitcoin COVID (−21% vs −25%). It also won SPY 2022 and three of the four QQQ bears, but QQQ COVID is thin (−19.7% vs −21.9%), and Supertrend's worst drop there came in Sept–Nov 2020, after the crash, not in it. **On the S&P the 200-day held up better in 2000–02, 2008 and COVID**, and on Bitcoin in 2021–22, where Supertrend gave back −60% from its January 2021 high.

## Kill-Test 3: does it beat holding? Calendar years and subperiods

- Calendar years where Supertrend beat holding: **SPY 7 of 34** (2001, 2002, 2008, 2009, 2012, 2016, 2022). **QQQ 7 of 28. Bitcoin 4 of 12.**
- **Subperiods (CAGR / MaxDD):**

| Window | Supertrend | Hold | 200-day |
|---|--:|--:|--:|
| SPY 1993–2009 | 5.9% / −25% | 7.5% / −55% | 8.2% / −22% |
| SPY 2010–2026 | 7.4% / −17% | 14.0% / −34% | 9.4% / −21% |
| QQQ 1999–2012 | **4.3%** / −39% | −2.0% / −83% | 3.2% / −42% |
| QQQ 2013–2026 | 9.2% / −23% | 19.5% / −35% | 16.0% / −23% |
| BTC 2015–2020 | 126.8% / −41% | 128.2% / −83% | 128.5% / −64% |
| BTC 2021–2026 | **0.3%** / −60% | 19.9% / −77% | 18.3% / −55% |

The one window where Supertrend won outright was QQQ from the bubble top through 2012, a decade when holding the Nasdaq lost money. Anywhere the market trended up, it trailed badly.

## Kill-Test 4: 55 large US stocks (2010–2026, survivorship-biased)

**Supertrend beat holding the same stock on return in 0 of 55. It beat holding on MAR in 11 of 55, and had a shallower max drawdown in 43 of 55.** Median CAGR was 6.5% vs 13.6%, and median max drawdown −41% vs −45%. The median win rate was 45% over a median of 65 trades. The closest calls were Disney (8.1% vs 8.9%), Boeing (6.9% vs 9.0%) and Exxon (7.3% vs 9.8%). The worst were the big winners: Nvidia 27% vs 45%, Broadcom 21% vs 39%, Amazon 7% vs 24%. **Every list of today's large caps is full of stocks that went up, which makes holding look great.** That's the bias, and it's why this leg is a count, not a headline. Still, 0 of 55.

## Kill-Test 5: the knobs, and how a YouTube backtest gets made

| Setting | SPY CAGR / MaxDD | QQQ CAGR / MaxDD | BTC CAGR / MaxDD |
|---|--:|--:|--:|
| **(10, 3) default** | 6.7% / −25% | 6.8% / −39% | 50.7% / −60% |
| (7, 3) | 7.2% / −24% | 5.6% / −40% | **65.7%** / −58% |
| (10, 2) | 6.8% / −30% | 6.6% / −50% | 51.1% / −71% |
| (10, 4) | 6.1% / −29% | **8.5%** / −33% | 52.2% / −65% |
| (14, 3) | 6.5% / −38% | 6.1% / −47% | 51.4% / −62% |
| (20, 5) | 6.9% / −28% | 7.7% / −40% | 53.7% / −49% |
| Hold | 10.8% / −55% | 8.7% / −83% | 65.3% / −83% |

**Out of 18 setting-and-market combinations, exactly one beats holding: (7, 3) on Bitcoin, 65.7% vs 65.3%.** Run enough settings and one always wins. That's how a "Supertrend beats buy and hold" thumbnail gets made. No setting beat holding SPY, and no setting beat the 200-day rule on SPY.

- **Short when red:** the long/short version loses money outright on SPY (−0.6% a year, $8,261 from $10k) and QQQ (−0.7%), and on Bitcoin it hit a **−95% drawdown**.
- **Same-close execution** (the backtest that trades at the close it just saw) does *worse* on SPY (5.2%). The next-day lag isn't what's hurting it.
- **Costs:** zero costs takes SPY to only 7.1%, so costs aren't the problem either. The problem is the time spent out.
- **Miss the 5 best trips:** SPY drops to 4.4% a year, QQQ to 3.2%, Bitcoin to 8.7%.

## Kill-Test 6: taxes

**Every closed trade on every market was held under a year** (SPY 128/128, QQQ 104/104, Bitcoin 58/58), so every gain is short-term. Same lot model as Ep25:

| | Supertrend | 200-day | Hold |
|---|--:|--:|--:|
| SPY | **4.6%** | 7.1% | **10.3%** |
| QQQ | 4.7% | 7.6% | 8.1% |
| Bitcoin | 36.5% | 55.6% | 62.6% |

## What survives (salvage beat)

1. **It cuts crashes, and on Bitcoin's fast ones it beats the 200-day line.** Every one of the 11 crashes on SPY, QQQ and Bitcoin came in shallower than holding. Against Ep25's 200-day rule it won 6 of 11, and the clear wins were Bitcoin's:
   - Bitcoin 2018: −41% vs −64% (held: −83%)
   - Bitcoin COVID: −21% vs −25% (held: −52%)
   - Smaller wins: SPY 2022 −15% vs −21%, QQQ 2022 −15% vs −20%, QQQ 2000–02 −39% vs −42%, QQQ COVID −20% vs −22%

   A line that sits a few ATRs under the price reacts in days, not months. On the S&P's 2000–02, 2008 and COVID, though, the slower 200-day line held up better.
2. **On return per unit of pain it beat holding everywhere, just not the 200-day rule.** MAR, Supertrend vs hold: SPY 0.26 vs 0.20, QQQ 0.17 vs 0.10, Bitcoin 0.85 vs 0.78, and Bitcoin Supertrend passes the bar (MAR 0.85, Sortino 1.78). The 200-day rule scored higher on all three (0.40, 0.23, 1.00). On the 55 stocks it beat holding on MAR in 11.
3. **It shines in a decade that goes nowhere.** From the 2000 Nasdaq top through 2012, Supertrend on QQQ made 4.3% a year while holding *lost* 2.0% a year. If you're in a market that's chopping sideways with deep drops, the line earns its keep.
4. **The honest use is as a trailing stop on a position you already have, not as a reason to get in or out of the whole market.** The data supports its exits: in 43 of 55 stocks the drawdown was shallower. What kills it is everything else, sitting out while the market climbs and paying short-term tax on every trade. *(This is a reading of the results, not a separately tested system.)*

## Honest caveats

- The 55-stock leg is survivorship-biased in favor of holding. It's there as a count (0 of 55 on return, 43 of 55 shallower drawdown), not a return figure.
- Bitcoin's window is 11.5 years and one history. (7, 3) beating holding there is a coincidence of settings, and it's presented as exactly that.
- Profit factor here is computed on trade returns, not dollars.

## Verdict

**IT WINS THE TRADES AND LOSES THE MONEY.** Supertrend wins about half its trades, its wins are twice its losses, and a strategy tester will call it a winner. Against just holding, it kept 29% of the S&P's money since 1993, 34% of Bitcoin's, and beat 0 of 55 big stocks. It lost to the slower 200-day rule it's sold as an upgrade on. It does cut crashes on SPY, QQQ and Bitcoin, and beat the 200-day line in Bitcoin's fast ones (on the S&P's big three bears the 200-day was better), and on MAR it beat holding on all three (the 200-day rule beat it there too). **Use it as a trailing stop if you want a seatbelt. Don't use it to time the market.**

*Not investment advice. SPY, QQQ, BTC-USD and 55 stocks from Yahoo Finance (yfinance). T-bills from ^IRX. Supertrend per Pine's `ta.supertrend` (10, 3). One person's research, and it could be wrong. If you find an error, open an issue.*

## Rerun check (2026-10-23)

The original data cache was gone, so the data was re-fetched (`--refresh --end 2026-10-22 --btc-end 2026-10-21`, fetch stamped 2026-10-23T00:20, after the 10-22 close) to write the trade lists. Every count, date and trade boundary matched `curve_data.json` exactly: 128 / 104 / 58 trades, the same best-5 trips, 0 / 11 / 43 of 55, all Bitcoin figures identical. The only drift is Yahoo's adjusted-close rounding in the sixth significant figure (SPY Supertrend $84,700 → $84,701, 200-day $164,512 → $164,513, PF 2.1729 → 2.1729). No published number changes. That also confirms the 2026-10-22 SPY/QQQ bars in `curve_data.json` were completed closes. `curve_data.json` is left as published. The trade CSVs come from the rerun.

**Bear-window revision (2026-10-23, later).** KT2's windows were re-cut (see KT2) and the backtest re-run on the same 10-23 cache with `--end 2026-10-22 --btc-end 2026-10-21`. `maxdd_in` now returns each arm's peak and trough dates, and the bears table prints them. Every non-bear output reproduced the published `curve_data.json` within Yahoo's adjusted-close rounding (largest relative drift under 0.01%, the same $84,700 → $84,701 as above). Only the three `bears` blocks in `curve_data.json` were replaced from this run, with a `bears_revised` note; every other number in it is still the published one.
