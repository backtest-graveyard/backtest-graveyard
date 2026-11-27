# Ep26: Supertrend on SPY, QQQ and Bitcoin

**Verdict: it wins the trades and loses the money.**

- **The rule.** TradingView's built-in Supertrend with its default settings (ATR length 10, factor 3), coded to match Pine's `ta.supertrend`. Green, own it; red, go to cash (earning T-bills). Signal at the close, trade at the next close, 5 bps a switch on SPY, QQQ and stocks and 25 bps on Bitcoin. Same windows and engine as Ep25's 200-day rule.
- **What a strategy tester shows you (SPY).** 128 trades, a 51% win rate, an average win twice the average loss (+5.8% vs -2.8%), a profit factor of 2.2.
- **What happened to the money (SPY, 1993-11 to 2026-10).** $10,000 grew to $84,700 with Supertrend, $164,512 with Ep25's 200-day rule and $295,551 just holding (6.7% vs 8.9% vs 10.8% a year). It was in cash about 40% of the time. Every trade was held under a year, so after tax in a regular account: 4.6% vs 10.3%.
- **Not just the S&P.** QQQ kept 63% of the money held ($58,915 vs $93,574), Bitcoin 34% ($1.14M vs $3.31M per $10k). On 55 large US stocks (2010-2026, survivorship-biased toward holding) it beat holding the same stock on return 0 times out of 55. Going short on red turned $10k in SPY into $8,261.
- **What's real.** It cut all 11 crashes tested on SPY, QQQ and Bitcoin (SPY 2008: -25% vs -55% held). Against the 200-day rule it was shallower in 6 of 11; the clear wins were Bitcoin's fast crashes (2018: -41% vs -64% vs -83% held). On the S&P's 2000-02, 2008 and COVID bears the 200-day held up better. From the 2000 Nasdaq top through 2012 it made 4.3% a year on QQQ while holding lost 2.0%.
- **18 settings, 1 winner.** 6 settings on 3 markets; exactly one beat holding on return, (7, 3) on Bitcoin, 65.7% vs 65.3%.

Files: `backtest_supertrend.py` (re-runnable, free Yahoo data, no keys), `curve_data.json` (every number), `trades_spy.csv` / `trades_qqq.csv` / `trades_btc.csv` (every closed trade: entry, exit, net return after costs, days held), `RESULTS.md` (method, every kill-test, caveats), `charts/`.

Not investment advice.
