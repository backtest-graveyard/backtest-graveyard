"""Run TradingAgents (TauricResearch, commit c4544913) over a grid of weekly decision dates.

One decision = one full "firm" run (4 analysts, bull/bear debate, trader, risk team, PM) for one
ticker on one Friday close. Output is append-only JSONL, so a crashed or budget-stopped run resumes
where it left off. Scoring lives in score.py; this script never looks at future prices.

Needs: the repo installed in ./.venv (pip install -e ./_upstream) and ANTHROPIC_API_KEY in the env.
Optional: ALPHA_VANTAGE_API_KEY -> news vendor with real historical news (yfinance news is empty
for past dates, so without it the firm is news-blind in a backtest; see DESIGN.md).

Example (pilot, 3 decisions, hard $ cap):
  .venv/bin/python run_tradingagents.py --window clean --tickers AAPL --max-decisions 3 \
      --price-in 1.0 --price-out 5.0 --budget-usd 5
"""
import argparse
import json
import time
from datetime import date, timedelta
from pathlib import Path

from langchain_core.callbacks import UsageMetadataCallbackHandler

from tradingagents.default_config import DEFAULT_CONFIG
from tradingagents.graph.trading_graph import TradingAgentsGraph

import alpaca_news_vendor  # noqa: F401  registers the "alpaca" news vendor

HERE = Path(__file__).resolve().parent
WINDOWS = {
    # Paper's own window (arXiv 2412.20138): Jan 1 - Mar 29 2024. Inside every current model's
    # training data -> a contamination probe, not evidence.
    "paper": (date(2024, 1, 5), date(2024, 3, 22)),
    # After the training cutoff of the models we run (verify per model before a full run).
    # Last Friday leaves Monday entry + 5 trading days of forward prices before 2026-10-30.
    "clean": (date(2026, 7, 10), date(2026, 10, 16)),
}
DEFAULT_TICKERS = ["AAPL", "GOOGL", "AMZN", "NVDA", "MSFT", "META", "TSLA", "JPM"]
# $ per 1M tokens (input, output), platform.claude.com models overview, checked 2026-10-31.
# Matched by prefix because the API reports dated snapshot IDs (claude-haiku-4-5-20251001).
PRICES = {
    "claude-haiku-5-5": (0.10, 0.50),
    "claude-sonnet-5-5": (2.00, 10.00),
    "claude-haiku-4-5": (1.00, 5.00),
    "claude-sonnet-5": (2.00, 10.00),
    "claude-opus-5-5": (4.00, 20.00),
}


def model_cost(model, u, fallback):
    p_in, p_out = next((v for k, v in PRICES.items() if model.startswith(k)), fallback)
    return u.get("input_tokens", 0) / 1e6 * p_in + u.get("output_tokens", 0) / 1e6 * p_out


# Spend from runs whose logs were deleted (5.5 test decision + ablation smoke test, 2026-10-31).
UNLOGGED_SPEND = 0.24


def global_spent():
    """Real $ spent across every run in results/, recomputed from per-model usage (the pilot's own
    cost_usd was logged at an inflated safety rate). This is what --global-budget is checked against."""
    total = UNLOGGED_SPEND
    for f in (HERE / "results").glob("*/decisions.jsonl"):
        for line in f.read_text().splitlines():
            r = json.loads(line)
            total += sum(model_cost(m, u, (4.0, 20.0)) for m, u in r.get("usage_by_model", {}).items())
    return total


def fridays(start, end):
    d = start + timedelta(days=(4 - start.weekday()) % 7)
    while d <= end:
        yield d
        d += timedelta(days=7)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--window", choices=WINDOWS)
    ap.add_argument("--dates", nargs="+", default=None, help="explicit decision Fridays (forward test); overrides --window")
    ap.add_argument("--tickers", nargs="+", default=DEFAULT_TICKERS)
    ap.add_argument("--repeats", type=int, default=1, help="samples per cell (LLM output is not deterministic)")
    ap.add_argument("--quick-model", default="claude-haiku-5-5")
    ap.add_argument("--deep-model", default="claude-sonnet-5-5")
    ap.add_argument("--news-vendor", default="yfinance", help="alpaca,yfinance for real historical news (Benzinga via Alpaca)")
    ap.add_argument("--max-decisions", type=int, default=None)
    ap.add_argument("--price-in", type=float, default=4.0, help="$ per 1M input tokens, for models not in PRICES")
    ap.add_argument("--price-out", type=float, default=20.0, help="$ per 1M output tokens, for models not in PRICES")
    ap.add_argument("--budget-usd", type=float, required=True, help="stop before exceeding this spend")
    ap.add_argument("--global-budget", type=float, default=None, help="stop before ALL runs together exceed this")
    ap.add_argument("--tag", default=None)
    a = ap.parse_args()

    tag = a.tag or f"{a.window}_{a.quick_model}_{a.deep_model}_{a.news_vendor}"
    out_dir = HERE / "results" / tag
    out_dir.mkdir(parents=True, exist_ok=True)
    log = out_dir / "decisions.jsonl"
    done, spent = set(), 0.0
    if log.exists():
        for line in log.read_text().splitlines():
            r = json.loads(line)
            done.add((r["ticker"], r["date"], r["repeat"]))
            spent += r["cost_usd"]

    cfg = DEFAULT_CONFIG.copy()
    cfg.update(
        llm_provider="anthropic",
        quick_think_llm=a.quick_model,
        deep_think_llm=a.deep_model,
        results_dir=str(out_dir / "ta_results"),
        data_cache_dir=str(HERE / "results" / "_data_cache"),
        # Per-run memory log: lessons must not leak between configurations (audit item 2).
        memory_log_path=str(out_dir / "memory_log.jsonl"),
    )
    cfg["data_vendors"] = dict(cfg.get("data_vendors", {}))
    for k in list(cfg["data_vendors"]):
        if "news" in k:
            cfg["data_vendors"][k] = a.news_vendor

    days = a.dates or [d.isoformat() for d in fridays(*WINDOWS[a.window])]
    grid = [(t, d, r) for r in range(a.repeats) for d in days for t in a.tickers]
    todo = [g for g in grid if g not in done]
    if a.max_decisions:
        todo = todo[: a.max_decisions]
    print(f"{tag}: {len(grid)} cells, {len(done)} done, running {len(todo)}, spent so far ${spent:.2f}")

    per_decision = None
    for ticker, d, rep in todo:
        if per_decision and spent + 1.5 * per_decision > a.budget_usd:
            print(f"budget stop: spent ${spent:.2f}, next decision ~${per_decision:.2f}")
            break
        if a.global_budget and global_spent() + 1.5 * (per_decision or 0.15) > a.global_budget:
            print(f"global budget stop: all runs ${global_spent():.2f} of ${a.global_budget:.2f}")
            break
        usage = UsageMetadataCallbackHandler()
        graph = TradingAgentsGraph(
            selected_analysts=("market", "social", "news", "fundamentals"), config=cfg, callbacks=[usage]
        )
        t0 = time.time()
        try:
            _, signal = graph.propagate(ticker, d)
            err = None
        except Exception as e:  # keep the grid moving; failures are reported, not hidden
            signal, err = "ERROR", f"{type(e).__name__}: {e}"[:500]
        tin = sum(u.get("input_tokens", 0) for u in usage.usage_metadata.values())
        tout = sum(u.get("output_tokens", 0) for u in usage.usage_metadata.values())
        cost = sum(model_cost(m, u, (a.price_in, a.price_out)) for m, u in usage.usage_metadata.items())
        spent += cost
        per_decision = cost if per_decision is None else 0.7 * per_decision + 0.3 * cost
        rec = dict(ticker=ticker, date=d, repeat=rep, signal=signal, error=err, input_tokens=tin,
                   output_tokens=tout, cost_usd=round(cost, 4), seconds=round(time.time() - t0, 1),
                   usage_by_model=usage.usage_metadata)
        with log.open("a") as f:
            f.write(json.dumps(rec, default=str) + "\n")
        print(f"{ticker} {d} r{rep}: {signal:10s} {tin:>8,} in {tout:>7,} out ${cost:.3f}  total ${spent:.2f}")


if __name__ == "__main__":
    main()
