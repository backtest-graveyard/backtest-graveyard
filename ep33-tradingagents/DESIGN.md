# TradingAgents: Backtest Graveyard test design (pre-registered 2026-10-31)

**Source of the idea:** the FB reel the owner messaged himself on 2026-10-30 at 02:59, "This open-source
project runs a whole trading firm with AI agents." The project is TauricResearch/TradingAgents, and we
audit commit `c4544913` (2026-10-27, v0.7). The paper is arXiv 2412.20138 (Xiao et al.).
**Rule:** never real money. A live paper trade is considered only if every kill criterion below passes.

## What it is (the steelman, for the "explain it before you kill it" beat)
TradingAgents is a simulated trading firm built from about 12 LLM agents:
- 4 analysts: market/technicals, social sentiment, news, fundamentals.
- A bull researcher and a bear researcher who debate, with a research manager judging.
- A trader.
- A 3-agent risk team (aggressive, neutral, conservative).
- A portfolio manager who makes the call.

The output is a 5-tier rating (Buy / Overweight / Hold / Underweight / Sell). Each decision takes roughly
18 to 30 LLM calls (the audit estimate is about 100-300K input tokens). The code is hardened against
look-ahead data leaks:
- SEC EDGAR statements are filtered by **filing** date.
- FRED macro data uses ALFRED vintages.
- Every tool clamps its dates to the trade date.

## The paper's claim
Window: Jan 1 – Mar 29 2024 (about 3 months). Models: gpt-4o / 4o-mini, with o1-preview as the deep model.

| | TradingAgents (paper) | Buy & hold, same window (our yfinance pull) |
|---|---|---|
| AAPL | +26.6%, Sharpe 8.21, MDD 0.91% | **−7.5%**, MDD −13.3% |
| GOOGL | +24.4%, Sharpe 6.39 | +9.2% |
| AMZN | +23.2%, Sharpe 5.60 | +20.3% |

The text says 5 tickers were simulated, but the table shows 3. The paper's own footnote concedes that the
Sharpe ratios reflect the short window; even SPY's Sharpe was 4.07 over those 3 months. A +26.6% gain with a
0.91% drawdown on a stock that fell 7.5% and drew down 13% would need near-perfect timing of every swing.
That is the claim to test.

## Known biases, and how this test handles each one
1. **Training-data memory, the big one.** An LLM may "know" what happened after the trade date. The code
   can't fix this. **Fix:** the evidence window is **2026-07-10 → 2026-10-16** (15 Fridays). That is after
   the training cutoff of the models we run: Claude Haiku 5.5 (quick) and Sonnet 5.5 (deep). Both have a
   reliable-knowledge and training-data cutoff of Jun 2026, per the platform.claude.com models overview
   (checked 2026-10-31). The pilot ran on Haiku 4.5 + Sonnet 5; the switch to the 5.5 pair was made on
   cost (about $0.09 vs $0.40 per decision) before any scored result. The paper window is also re-run as a
   **contamination probe**: if the firm looks much smarter in 2024 than in 2026, that gap is memory, not skill.
2. **The firm is news-blind in a backtest.** yfinance news and Reddit/StockTwits only serve recent posts,
   so historical dates get "unavailable". **Fix:** run with `--news-vendor alpha_vantage`, which has real
   historical news, if a key is available. Otherwise report the result as "technicals + filings only".
3. **Non-determinism.** Temperature is unset, so outputs vary run to run. **Fix:** 3 repeats per cell, and
   we report how much the ratings disagree.
4. **REVIEW/ERROR outputs.** They are counted as flat and their number is reported. They are not dropped.
5. **No sizing in the framework.** Our map: Buy/Overweight → long; Hold/Underweight/Sell → flat
   (long-only, the way a retail viewer would run it). We also report the variant where Underweight/Sell
   go short.
6. **Adjusted prices** (yfinance `auto_adjust`) are back-filled. This is minor at weekly horizons, and no
   split hit the clean-window tickers. Verify before publishing.
7. **Memory/reflection.** Each run gets its own `memory_log_path`, so lessons can't cross configurations.

## Grid
8 tickers: AAPL GOOGL AMZN (the paper's 3), NVDA MSFT META TSLA JPM.
Weekly: decide at the Friday close, enter at the Monday close, hold 5 trading days. This matches the
framework's own settlement.

| Run | Decisions |
|---|---|
| Clean window | 15 Fridays × 8 tickers × 3 repeats = 360 |
| Paper window | 12 Fridays × 3 tickers × 1 repeat = 36 |
| Ablation | Same model, ONE prompt, same price/filing data = the clean-window grid at about 1/25 of the cost |

The ablation answers whether a 12-agent firm beats a single question to the same model. Costs: 10 bp per
side, charged on every 5-day bet.

## Kill criteria (written before any result)
TradingAgents is **viable for a paper-trading forward test** only if ALL of these hold on the clean window:
1. Mean 5-day alpha vs SPY on long bets > 0, with a 95% bootstrap CI that excludes 0.
2. It beats buy-and-hold on total return net of the 10 bp costs.
3. It beats ≥ 95% of 500 coin-flip books.
4. It beats the single-prompt ablation (otherwise the "firm" is theatre).
5. Its edge exceeds its LLM bill at a realistic account size. Example: 8 tickers × 52 weeks × $/decision,
   compared against the alpha in dollars on a $10K book.

If any criterion fails, the verdict follows from it, and there is no "maybe with tweaks" re-run on the
same window. Tweaks get a fresh forward window.

**If all criteria pass (owner decision, 2026-10-31):** start a forward paper test. Every Friday, same 8
tickers, same models and config, logged before Monday's open. Score it with the same rules after 13+ weeks.
This is the only longer test free of training-data memory, and it is the follow-up episode. Real money
stays off the table until that forward test passes too.

## Files
- `run_tradingagents.py` runs the grid. It is resumable, writes JSONL, and has a hard $ budget stop.
- `score.py` handles ratings → forward alpha, the portfolio book, the baselines and the coin flips.
  It was smoke-tested on random signals on 2026-10-31.
- `_upstream/` is the cloned repo (gitignored). Pin `c4544913`.
- `VERDICT.md`: the scored result (2026-10-31).
