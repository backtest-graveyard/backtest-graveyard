# TradingAgents, the Open-Source AI Hedge Fund: Kill-Test (Backtest Graveyard source)

**Episode:** Ep33 · **Channel:** The Backtest Graveyard
**Question:** [TradingAgents](https://github.com/TauricResearch/TradingAgents) (audited at commit `c4544913`, paper: Xiao et al., arXiv 2412.20138) runs a simulated trading firm out of about 12 AI agents. Four analysts (charts, social media, news, financials), a bull and a bear who debate, a research manager, a trader, a 3-agent risk team, and a portfolio manager who makes the call. The output is a rating: Buy, Overweight, Hold, Underweight or Sell. The paper reports **AAPL +26.6%** over Jan 1 to Mar 29 2024 with a 0.91% max drawdown. Holding AAPL over those months was **−7.5%** with a −13.3% drawdown. So does it work once the model can't have already read about the window?
**Data:** yfinance adjusted closes (live pull). Filings from SEC EDGAR by **filing** date, FRED macro through ALFRED vintages, and every framework tool clamps its dates to the trade date. Historical news is Benzinga through the Alpaca API, with nothing published after **16:00 ET on the decision Friday** (`alpaca_news_vendor.py`).
**Why this window:** an LLM may "know" what happened after a trade date, and no code fixes that. So the evidence window is **15 decision Fridays, 2026-07-10 → 2026-10-16**, after the Jun 2026 training cutoff of the models I ran, Claude Haiku 5.5 (quick) and Sonnet 5.5 (deep). The paper used gpt-4o, 4o-mini and o1-preview, so this isn't their exact setup.
**Method:** decide at the Friday close, enter at the Monday close, hold 5 trading days (the framework's own settlement). Buy or Overweight = long, anything else = flat. Alpha = stock return minus SPY. 10 bp per side, charged only when a position changes. Idle cash earns 0% in the scorer. REVIEW and ERROR outputs count as flat, and there weren't any. Kill criteria were written down before the first scored result (`DESIGN.md`). All of them have to pass before a forward paper test. Paper money only, never real money.

## Headline

**946 decisions after the training cutoff. Zero Buys. Zero Sells.** News-blind, the firm lost 0.6% while holding the same 8 stocks made 4.7%. With real headlines it made +1.9% with a worst drop of 0.9%, invested 8% of the time. Holding still made 4.7%, and 7 of its 9 bets were Nvidia. On 32 new stocks, with the rules written down first, it failed 3 of 4 tests and the edge it did have was AMD. A later test that **isn't in the video** failed 4 of 5, and that has its own section below.

## Test 1: news-blind, 8 stocks

AAPL GOOGL AMZN (the paper's 3) plus NVDA MSFT META TSLA JPM. 15 Fridays × 8 tickers × 3 repeats, because the output isn't deterministic. **348 of 360** decisions finished. The budget ceiling stopped 12 third-repeat cells, and every ticker-week has at least 1. No Alpha Vantage key was set, so this is technicals plus as-filed financials. The control is the same model asked ONE question with the same data (`single_prompt.py`, called the ablation in the code).

![Test 1 curves and rating tally](charts/chart_main.png)

| Strategy | Bets | Exposure | Total | Sharpe | Max DD | Mean alpha/bet |
|---|--:|--:|--:|--:|--:|--:|
| TradingAgents (long-only) | 17 | 5% | **−0.6%** | −0.86 | −1.1% | −82 bp |
| TradingAgents (short allowed) | 72 | 21% | −0.9% | −0.44 | −4.6% | −57 bp |
| Single prompt (same model, 1 call) | 53 | 15% | −2.8% | −2.52 | −3.5% | −149 bp |
| Buy & hold | 348 | 100% | **+4.7%** | 0.86 | −4.7% | +26 bp |
| SMA20 trend | 212 | 61% | +0.1% | 0.09 | −4.5% | +5 bp |
| Coin flip, 500 books | | | median +1.7% | | | |

What happened in the 5 days after each call:

| Rating | n | Mean 5-day alpha | 95% CI |
|---|--:|--:|--:|
| Hold | 276 | +41 bp | [−15, +96] |
| Overweight | 17 | −65 bp | [−258, +124] |
| Underweight | 55 | −8 bp | [−165, +153] |

So the stocks it held back on beat the ones it bet on.

| # | Kill criterion | Result |
|--:|---|---|
| 1 | Mean long alpha > 0, CI excludes 0 | **FAIL**: −65 bp, CI spans 0, n = 17 |
| 2 | Beats buy & hold net of costs | **FAIL**: −0.6% vs +4.7% |
| 3 | Beats ≥95% of coin flips | **FAIL**: beats 18% |
| 4 | Beats the single prompt | PASS: −0.6% vs −2.8%, mostly by trading less |
| 5 | Edge exceeds the LLM bill | **FAIL**: 8 tickers × 52 weeks × $0.106 ≈ $44/yr for a negative return |

**Fails 4 of 5.** The ratings are basically fixed stances per ticker. GOOGL and JPM were Hold 44 of 44 and 45 of 45. TSLA was Underweight 40 of 43. NVDA was Overweight 14 of 43. All 3 repeats agreed in 83% of ticker-weeks, so noise isn't the problem. The calls just don't predict anything: the rating's rank correlation with next-week alpha is −0.02 at n = 348.

## Back on the paper's own window

Same firm, 12 Fridays × AAPL GOOGL AMZN, 36 decisions. This window is inside the models' training data, so it's a memory probe and not evidence. It made **+5.0%** against buy and hold's **+8.5%**. Even with a chance at hindsight it trailed holding, and it's nowhere near the paper's AAPL +26.6%, GOOGL +24.4%, AMZN +23.2%.

| | Paper's TradingAgents | Buy & hold, same window (my yfinance pull) |
|---|--:|--:|
| AAPL | +26.6%, Sharpe 8.21, MDD 0.91% | −7.5%, MDD −13.3% |
| GOOGL | +24.4%, Sharpe 6.39 | +9.2% |
| AMZN | +23.2%, Sharpe 5.60 | +20.3% |

The paper's own footnote concedes the Sharpes reflect the short window. Even SPY's Sharpe was 4.07 over those 3 months.

## Test 2: with real headlines

The first run wasn't fair to it. The news source it ships with returns nothing for past dates, and I already had a historical feed and didn't use it. Missing news was a known bias in `DESIGN.md` before any result, so this is a fix and not a tweak. Same window, 1 repeat, 120 decisions, and the single prompt got the same headlines. Cost: $0.114 a decision for the firm, $0.026 for the single prompt.

![Test 2 curves with long-bet markers](charts/chart_news.png)

| Strategy | Bets | Exposure | Total | Sharpe | Max DD | Mean alpha/bet |
|---|--:|--:|--:|--:|--:|--:|
| **TradingAgents + news (long-only)** | 9 | 8% | **+1.9%** | 2.21 | −0.9% | **+138 bp** |
| TradingAgents + news (short allowed) | 28 | 23% | +1.5% | 0.90 | −2.3% | +23 bp |
| Single prompt + news | 15 | 12% | −2.7% | −2.11 | −4.1% | −174 bp |
| Buy & hold | 120 | 100% | **+4.7%** | 0.86 | −4.7% | +21 bp |
| TradingAgents news-blind, repeat 0 only (same size) | 5 | 4% | −1.0% | −1.44 | −1.4% | −119 bp |

| # | Kill criterion | Result |
|--:|---|---|
| 1 | Long alpha > 0, CI excludes 0 | **FAIL**: Overweight +149 bp, CI [−66, +325], n = 9 |
| 2 | Beats buy & hold net of costs | **FAIL**: +1.9% vs +4.7% |
| 3 | Beats ≥95% of coin flips | **FAIL**: beats 54% |
| 4 | Beats the single prompt | PASS: +1.9% vs −2.7% |
| 5 | Edge exceeds the LLM bill | PASS on the point estimate, about $180 on $10K over 15 weeks vs $13.66 of LLM spend. It rests on criterion 1's unproven edge. |

**Fails 3 of 5.** 7 of the 9 long bets were NVDA, and 6 of those 7 beat SPY while one lost 616 bp. NVDA compounded +17.1% in the weeks it held it vs +6.9% held every week. That's one stock in one quarter. Across all 120 decisions the rank correlation with next-week alpha is 0.05. Long bets averaged +363 bp in SPY-up weeks (n = 4) and −22 bp in SPY-down weeks (n = 5), so it didn't show protection when the market fell. And a Sharpe from 15 weekly points has a standard error of roughly ±1.9 (my inference, Lo 2002 approximation), so 2.21 vs 0.86 is inside the noise.

## Test 3: 32 new stocks, rules written first

Was the news run's small edge just NVDA? I wrote `PREREG_WIDE32.md` before running any of these, on names the firm had never seen: 15 weeks, with news, every stock held every week. Buy 1.5, Overweight 1.25, Hold 1.0, Underweight 0.75, Sell 0, normalized to 100%. **478 of 480** decisions. The budget ceiling stopped COST and HD on 2026-10-16, and both books drop them that week. Ratings: Hold 403, Underweight 69, Overweight 6. It's the same 15 weeks of market though, so this is a fresh cross-section and not a fresh period.

![Test 3 tilt vs hold and active return by ticker](charts/chart_wide.png)

| Book | Total | Sharpe | Max DD | MAR | Sortino |
|---|--:|--:|--:|--:|--:|
| Tilt (TradingAgents) | **+2.01%** | 0.84 | −5.2% | 1.38 | 1.49 |
| Equal-weight buy & hold | +1.88% | 0.79 | −5.2% | 1.28 | 1.39 |

MAR and Sortino are annualized from 15 weeks, so they're reported and aren't criteria.

| # | Criterion | Result |
|--:|---|---|
| 1 | Tilt beats buy & hold net of costs | PASS: +2.01% vs +1.88% (+13 bp) |
| 2 | Beats ≥95% of shuffled-rating books | **FAIL**: beats 81% |
| 3 | Rating predicts next-week alpha | **FAIL**: Spearman +0.049, CI [−0.045, +0.135] |
| 4 | Still beats buy & hold without the top contributor | **FAIL**: without AMD, +1.71% vs +1.71% |

**Fails 3 of 4.** The whole +13 bp is AMD (+12 bp) and NKE (+10 bp), and ORCL and LLY gave back −8 bp each. The pre-registration said a failure here ends it, with no further re-runs on this window.

## The test that isn't in the video

**There was a further re-run on this window anyway, and the video doesn't cover it.** The video stops at Test 3 and an AI bill of about $120. On 2026-11-05 I asked for one more version: a 0-100 score in place of the 5-tier rating, news-only runs, and risk sizing, on all 40 names. Rules are in `PREREG_V2.md`, written before scoring, and the code is `pm_score.py`, `events.py` and `score_v2.py`. The doc marks this EXPLORATORY up front. The window had already been used about 10 times, so it could only say "worth a forward test" or "not worth one." Cost: **$9.47**.

| Book (40 names, 10 bp/side) | Total | Sharpe | Max DD | MAR | Sortino | Tracking error |
|---|--:|--:|--:|--:|--:|--:|
| Equal-weight buy & hold | +2.54% | 1.21 | −2.9% | 3.12 | 2.37 | 0 |
| Ranking only | +3.35% | 1.62 | −2.9% | 4.20 | 3.03 | 3.1% |
| Ranking + news-only runs | +1.67% | 0.84 | −4.2% | 1.42 | 1.50 | 2.6% |
| Ranking + risk sizing | +2.85% | 1.43 | −2.8% | 3.71 | 2.69 | 2.0% |
| **v2 full (all three)** | **+1.33%** | 0.68 | −4.1% | 1.14 | 1.21 | 1.7% |

| # | Criterion (v2 full) | Result |
|--:|---|---|
| 1 | Beats buy & hold net of costs | **FAIL**: +1.33% vs +2.54% |
| 2 | Beats ≥95% of shuffled scores | **FAIL**: beats 22% |
| 3 | Score → next-week alpha, CI > 0 | **FAIL**: Spearman −0.006, CI [−0.084, +0.076] |
| 4 | Beats buy & hold without its top name | **FAIL**: without AMD, +1.15% vs +2.43% |
| 5 | Top name ≤ 25% of positive active return | PASS: AMD 18% |

**Fails 4 of 5.** It backs the video's verdict and it doesn't change it.

Ranking only is the number that looks good, +3.35% vs +2.54%. **It's noise.** It beats 86% of shuffles, under the 95% bar. The raw score's Spearman is +0.035, CI [−0.043, +0.121]. Mean 5-day alpha by score quintile, low to high, is −27, +32, +10, +32, −22 bp, so the top-scored fifth did worse than the middle. A real signal rises from low to high. That check wasn't pre-registered.

How the score got made: the Portfolio Manager step was re-asked on all 598 saved with-news decisions, and all 598 parsed. The analysts and debates weren't re-run. The saved states carry no lessons or company identity, so the prompt runs without them. Answers were cut at 120 output tokens to hold the cap, and the score comes before the cut. The re-asked rating matched the original 597 of 598 times. The scores are bunched, mostly 42 to 48. The news-only filter ran 78% of cells, so it saves just 22% of the bill, and carrying stale scores forward cost 1.7 points.

`PREREG_V2.md` also describes a 26-week forward paper test. It never ran, and I'm not recommending it. It would cost about $107 to test a signal with no measurable edge.

## Two scorer bugs

Both are fixed in the code here, and every number above is from the fixed version.

- `score.py` first charged buy & hold a 20 bp round trip every week instead of once, which showed it at +1.9%. The real number is **+4.7%**. No verdict changed, but the with-news run went from "ties buy & hold" to clearly trailing it.
- In ranking mode, `score_v2.py`'s first buy & hold book ranked 40 tied neutral scores alphabetically, so it wasn't actually flat and showed +4.73%. The real number is **+2.54%**. Caught before reporting.

## The GREEN keeper

**News is where any signal lives.** Without it the ratings told you nothing about next week. With it they aren't shown to be worthless, just unproven.

The debate did something too. Same headlines, and the firm made +1.9% while the single prompt lost 2.7%. That's its best showing in the whole project, at about four times the cost per decision. Whether the debate really filters news better or those 9 bets got lucky, the data can't tell you.

And the plumbing is good. Dates by filing, vintaged macro and clamped tools are the right way to build this, and the firm also sat out most of the risk: a fifth of buy & hold's drawdown in Test 2. Use it as a research assistant and not as a trader. And check the dates on every AI trading result you see.

## Caveats

- 15 weeks is short. The CIs are wide and that cuts both ways. Nothing here is a significant positive.
- I looked at this same window many times, and picking the best of those flatters whatever looks best. History after the models' cutoff is only these 15 weeks, so the only clean out-of-sample data left is the future.
- Claude models, not the paper's OpenAI models. A different brain could do differently.
- Reddit rate-limited requests (HTTP 429) through the news runs, so the social analyst was mostly reading headlines.
- Idle cash earns 0% in the scorer. The 13-week T-bill averaged 3.85% over the window. Crediting it moves Test 2 to about +2.9% and the news-blind run (repeat 0) to about +0.1% (my calculation). That's real money but it isn't alpha, since anything sitting in cash earns it.
- Taxes aren't modeled. Those 1-2 week holds would generally be short-term gains in a taxable account, which favors holding.
- Pre-registration timestamps: `DESIGN.md` (`7294e13`), `PREREG_WIDE32.md` (`b6c0a9c`) and `PREREG_V2.md` (`7e3e8d4`) were committed in my working repo, which isn't public, so you can't check those from here. The kill criteria in `DESIGN.md` haven't changed since `7294e13`. The later edits are the swap to the 5.5 models, made on cost before any scored result, and the note on what happens if everything passes.
- Total LLM spend: **$129.65**. That's $49.29 first run, $16.81 news rerun, $54.08 on 32 stocks, $9.47 on v2. The total overshot a $120.10 ceiling by $0.08 before v2, because calls in flight finish after the stop fires.

## Verdict

**A COMMITTEE THAT WON'T COMMIT.** 946 decisions and it never said Buy. It's a fixed opinion per ticker with a weak rank correlation to next week, and the results that looked best came down to one or two stocks or to noise. Should you let it trade for you? Absolutely not.

## News text redacted

The news runs (`cleannews_*` and `wide32_g*`, 598 state logs) read Benzinga headlines through Alpaca. That text is licensed, so it can't be republished here, even summarized. In those logs the news analyst's report and the social analyst's report (it was mostly reading the same headlines) are replaced with a redaction note. 45 sentences where the bull, bear or risk analysts quoted a headline are replaced with `[redacted headline]` (90 counting the combined debate history). Nothing else was touched. Every rating, every `decisions.jsonl`, the scorers and the code are unchanged, so every number above still reproduces. The news-blind runs never had news text and are untouched. With your own Alpaca news access, `run_news.sh` and `run_wide32.sh` fetch the same feed. One side effect: the v2 re-scores were made from the full logs, and 5 logs have a redacted sentence in the risk debate that `pm_score.py` reads, so re-running it on those 5 sends a slightly different prompt.

## What's in this folder

| Path | What it is |
|---|---|
| `DESIGN.md`, `PREREG_WIDE32.md`, `PREREG_V2.md` | The rules, as written. "Owner" in these docs means me. `DESIGN.md` points at a `VERDICT.md`, which is my working notes, and its numbers are in this README. |
| `run_tradingagents.py`, `single_prompt.py`, `alpaca_news_vendor.py`, `run_all.sh`, `run_news.sh`, `run_wide32.sh` | Runs the firm and the single prompt. Keys come from the environment or `~/.alpaca/credentials`, none are in here. |
| `score.py`, `score_tilt.py`, `score_v2.py`, `pm_score.py`, `events.py`, `run_pm_score.sh` | Scoring |
| `results/*/decisions.jsonl` | Every decision. `clean55_*` Test 1, `ablation55` its control, `paper55` the paper window, `cleannews_*` Test 2, `ablationnews` its control, `wide32_g*` Test 3, `pilot_clean` 3 pilot calls on older models (not scored). |
| `results/pm_scores.jsonl`, `pm_scores_s0-s3.jsonl`, `results/events.json` | v2 scores (the merged file and its 4 shards hold the same rows) and event flags |
| `results/*/ta_results/**/full_states_log_*.json.gz` | The firm's full state log per decision: analyst reports, debates, the trader, the risk team and the final call. **Gzipped to keep the folder small** (757 files). Those logs are keyed by ticker and date, so Test 1 only keeps the last repeat that ran for each cell. All 3 repeats' ratings are in `decisions.jsonl`. The single-prompt runs have no state logs. |
| `curve_data.json`, `charts/` | Chart data and the charts from the video (the empty lower half is where captions go). Floats in this copy are rounded to 10 decimals. |

Not here: the upstream repo (use `c4544913`), the price and filing cache, run logs, per-run memory logs, and `make_charts.py`, which needs fonts that live outside this folder. That script built `curve_data.json` by importing `score.py` and `score_tilt.py`, so the scorers below print the same numbers. The forward-test runner isn't here either, since that test never ran.

## Reproduce

```bash
pip install pandas numpy scipy yfinance

# Test 1, its control, and the paper window (add --allow-short for the short rows)
python3 score.py results/clean55_*/decisions.jsonl
python3 score.py results/ablation55/decisions.jsonl
python3 score.py results/paper55/decisions.jsonl

# Test 2 and its control
python3 score.py results/cleannews_*/decisions.jsonl
python3 score.py results/ablationnews/decisions.jsonl

# Test 3, then v2
python3 score_tilt.py results/wide32_*/decisions.jsonl
python3 score_v2.py

# unpack the state logs
find results -name '*.json.gz' -exec gunzip -k {} +
```

No API key needed to score, only free yfinance prices. It's a live pull of adjusted closes, so a later re-run could drift a little. I re-ran the scorers from this folder on 2026-11-09 and they printed the same result tables and criteria. The ranking-only noise check (86% of shuffles, the raw Spearman, the quintiles) was a one-off, so `score_v2.py` doesn't print it, and neither do the scorers print the per-ticker stances or the NVDA and up-week/down-week breakdowns. You can get those from the decision logs.

Re-running the decisions costs real money. Clone upstream at `c4544913`, `pip install -e` it into `./.venv`, set `ANTHROPIC_API_KEY`, and for news set `ALPACA_KEY` and `ALPACA_SECRET` (or use `~/.alpaca/credentials`). The runners resume from whatever's in `results/`, so move that folder aside first or they'll think they're done. They'd also come out different, because the output isn't deterministic. That's why the logs are here.

Not investment advice. One person's research, could be wrong. If you find an error, open an issue.
