# Pre-registration: TradingAgents on 32 new stocks (written 2026-10-31, before any of these decisions were run)

**Question:** was the news run's small edge just NVDA, or does it show up across stocks the firm was never
tested on?

**Owner approval (2026-10-31):** "Do the 32 stock run", against an estimate of ~$55. The hard cap is $55 of
new spend. If the cap stops the run before all 480 cells finish, the missing cells are reported, not filled
in by guesswork.

## Fixed before running
- **Tickers (32, none of the original 8), large caps across sectors:**

  | Sector | Tickers |
  |---|---|
  | Financials | BAC GS V MA |
  | Health | UNH LLY JNJ MRK ABBV PFE |
  | Energy | XOM CVX COP |
  | Industrials | CAT GE HON UNP BA |
  | Staples | PG KO PEP WMT COST |
  | Consumer | HD MCD NKE |
  | Communications | NFLX DIS |
  | Tech | AVGO ORCL AMD |
  | Utilities | NEE |

  Price data for all 32 was checked complete over the window before launch.
- **Window:** the same clean window, decision Fridays 2026-07-10 → 2026-10-16, after the Jun 2026 model cutoff.
  It is the same 15 weeks of market conditions, but these are new names, so it is a fresh cross-section and
  not a fresh period.
- **Setup:** identical to the news run.
  - Models: Haiku 5.5 / Sonnet 5.5.
  - News: Alpaca/Benzinga with a 16:00 ET cutoff.
  - All 4 analysts, 1 repeat per cell.
  - No ablation arm, to save cost.
- **Position rule (the tilt map, chosen 2026-10-31 after the 8-stock results, which is why it is tested only
  on new names):**
  - Every stock is held every week.
  - Raw weights: Buy 1.5, Overweight 1.25, Hold 1.0, Underweight 0.75, Sell 0. REVIEW/ERROR count as 1.0.
  - Weights are normalized each week to sum to 100%, so the book is fully invested and never levered.
- **Benchmark:** equal-weight buy & hold of the same 32, over the same weeks.
- **Costs:** 10 bp per side on every weight change, plus entry and exit.
- **Scorer:** `score_tilt.py`, committed with this file and tested on the old 8-stock run before launch.

## Pass criteria (ALL must pass)
1. The tilt book beats equal-weight buy & hold on total return, net of costs.
2. The tilt book beats ≥ 95% of 500 books built from the same ratings shuffled across cells. This tests
   whether the ratings landed on the right stocks in the right weeks, or whether any tilt of this mix would
   have done as well.
3. The ratings predict next-week alpha: Spearman rank correlation > 0, with a 95% bootstrap CI excluding 0.
4. The tilt still beats buy & hold with its single largest contributor removed. This is the "was it just one
   stock?" test.

MAR, Sortino, Sharpe and drawdown are reported for both books. They are not pass criteria, because 15 weeks
is too short to annualize honestly.

**If it passes:** a 13-week forward paper test of the same rule. Paper only, never real money. That still
needs owner approval and a separate dollar cap.
**If it fails:** TradingAgents is finished for the channel, and there are no further re-runs on this window.

**Reference result, the 8 original stocks under this exact scorer** (already seen; it is why this test exists):
- Tilt +4.91% vs B&H +4.72%: criterion 1 passes.
- Beats 68% of shuffles: criterion 2 fails.
- Rho +0.054, CI [−0.131, +0.242]: criterion 3 fails.
- Without NVDA, +4.23% vs +4.25%: criterion 4 fails.
