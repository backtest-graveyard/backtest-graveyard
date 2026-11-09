# Pre-registration: TradingAgents v2 (ranking + event filter + risk sizing), written 2026-11-05 before scoring

**Owner request (2026-11-05):** "Implement 2,3,4,5 and backtest again". The numbers are the
recommendations in our 2026-11-05 review.

## Status of the evidence
**The backtest part is EXPLORATORY, not evidence.**
- The clean window (2026-07-10 → 10-16) has already been used about 10 times.
- `PREREG_WIDE32.md` said there would be no further re-runs on it.
- This re-run happens because the owner asked for it. Its result can only say "worth a forward test" or
  "not worth one". It cannot say "it works".

**Only part 5, the forward paper test, can produce evidence.**

## Fixed before scoring

### Universe and inputs
- **Universe:** the 32 stocks of `PREREG_WIDE32.md` plus the 8 originals (AAPL AMZN GOOGL JPM META MSFT NVDA
  TSLA), 40 names in all.
- **Inputs:** the existing with-news decisions. The 32 names come from `results/wide32_g*`, and the 8 come from
  `results/cleannews_*`.
- **Gaps:** COST and HD on 2026-10-16 were never run, so they are absent that week.

### 2. Ranking (`pm_score.py`)
**How the score is produced:**
- The Portfolio Manager step is re-asked for every saved decision.
- It uses the same model (Sonnet 5.5) and the same prompt text, built from the saved research plan, trader
  plan and risk-debate history.
- It adds one request: a **0–100 conviction score** for the stock's 5-trading-day return relative to the
  market (0 = strongest underperform, 50 = neutral, 100 = strongest outperform).

**Deviations from the original PM call, both unavoidable:**
- The saved states carry no `past_context` (lessons) and no resolved company identity. The prompt therefore
  uses the ticker-only identity and no lessons.
- The upstream analysts and debate are not re-run, so their text is the original text.

**Book construction:**
- The base is equal weight, 1/N, where N = the names available that week.
- Each week, the top quintile by score (floor(N/5) names) gets +2% and the bottom quintile gets −2%.
- Ties break by ticker, alphabetically.

### 3. Event filter
- **A cell is an event if either:**
  - an earnings date (yfinance) falls within 3 calendar days either side of the decision Friday, or
  - there are ≥ 5 Benzinga headlines for the ticker in the 7 days to 16:00 ET on the Friday.
- **Non-event cells reuse** the ticker's most recent event-cell score. Before the first event, the score is
  50 (neutral).
- **The saving is reported** as the share of cells that would be run.

### 4. Risk sizing
- Each active weight is scaled by (median σ / σᵢ). σ is the 60-trading-day daily-return volatility to the
  decision date.
- Each name's active weight is capped at ±3%. The total weight must be ≥ 0, so a name's −2% is capped at its
  base weight.
- After the caps, the long and short active sums are rebalanced to net zero by scaling down the larger side.
- **Single-name cap:** no name may exceed 25% of Σ|aᵢ|σᵢ. Any excess is clipped once, then the book is
  re-netted.
- **Tracking-error cap:** if ex-ante tracking error (60-day covariance, ×√252) exceeds 3%, all active weights
  are scaled down to hit 3%.

### Costs and timing
- 10 bp per side on every weight change, including entry and exit.
- Monday-close entry, 5-day hold, the same as `score.py`.

## Criteria for the full v2 book (2 + 3 + 4 together), all must pass
1. Beats equal-weight buy & hold net of costs.
2. Beats ≥ 95% of 500 books built from the same scores shuffled across cells.
3. Score → next-week alpha: Spearman > 0, with a 95% bootstrap CI excluding 0.
4. Still beats buy & hold with the top contributor removed.
5. No single name contributes more than 25% of the positive active return.

**Also reported, not criteria:**
- Each part on its own: ranking only; ranking + events; ranking + risk.
- The share of cells the event filter runs.
- Realized tracking error, MAR and Sortino.

## 5. Forward paper test (`forward/`)
- The v2 rules above, frozen: the same models and prompts, the 40 names, and the event filter deciding which
  cells to run.
- At least 26 weekly decisions, from the first Friday after the owner sets a dollar cap.
- Scored once at the end against criteria 1–5.
- **Paper only, never real money.**
- **Nothing is scheduled until the owner approves a dollar cap.**
