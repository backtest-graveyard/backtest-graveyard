"""Ablation: the same deep model asked ONE question with the same point-in-time data, no agent firm.

If the 12-agent TradingAgents firm can't beat this, the firm is theatre (kill criterion 4 in DESIGN.md).
Data comes from TradingAgents' own date-clamped vendor router, so both arms see the same inputs:
90 days of OHLCV, the verified market snapshot (indicators), and as-filed quarterly statements (SEC EDGAR).
Same grid, same JSONL schema as run_tradingagents.py, so score.py scores it unchanged.

No server-side refusal fallback on purpose: a fallback would answer with a different model. A refusal is
logged as REVIEW (scored flat), like the firm's.

  .venv/bin/python single_prompt.py --repeats 3 --budget-usd 15
"""
import argparse
import json
import time
from datetime import date, timedelta
from pathlib import Path

import anthropic

from tradingagents.agents.rating import parse_rating
from tradingagents.dataflows.config import run_config
from tradingagents.dataflows.router import route_to_vendor
from tradingagents.dataflows.vendors.yahoo.snapshot import build_verified_market_snapshot
from tradingagents.default_config import DEFAULT_CONFIG

import alpaca_news_vendor
from run_tradingagents import DEFAULT_TICKERS, WINDOWS, fridays, global_spent, model_cost

HERE = Path(__file__).resolve().parent
PROMPT = """You are a portfolio manager. Today is {d}, after the close. Using only the data below, give a
rating for {t} over the next 5 trading days, measured against SPY.

Reply with a short rationale, then a final line exactly of the form:
FINAL RATING: <Buy|Overweight|Hold|Underweight|Sell>

## Daily prices, last 90 calendar days
{prices}

## Market snapshot and indicators
{snapshot}

## Quarterly income statement (as filed on or before {d})
{income}

## Quarterly balance sheet (as filed on or before {d})
{balance}
{news}"""


def gather(t, d, cfg, news=False):
    start = (date.fromisoformat(d) - timedelta(days=90)).isoformat()
    with run_config(cfg):
        out = {}
        for key, fn in [
            ("prices", lambda: route_to_vendor("get_stock_data", t, start, d)),
            ("snapshot", lambda: build_verified_market_snapshot(t, d, 30)),
            ("income", lambda: route_to_vendor("get_income_statement", t, "quarterly", d)),
            ("balance", lambda: route_to_vendor("get_balance_sheet", t, "quarterly", d)),
        ]:
            try:
                out[key] = str(fn())
            except Exception as e:  # missing data is shown to the model, same as the firm's tools do
                out[key] = f"unavailable ({type(e).__name__})"
        out["news"] = ""
        if news:  # same feed and 16:00 ET cutoff the firm's news analyst gets
            wk = (date.fromisoformat(d) - timedelta(days=7)).isoformat()
            out["news"] = (f"\n## Company news, last 7 days\n{alpaca_news_vendor.get_news_alpaca(t, wk, d)}"
                           f"\n## Market news, last 7 days\n{alpaca_news_vendor.get_global_news_alpaca(d)}")
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--window", choices=WINDOWS, default="clean")
    ap.add_argument("--tickers", nargs="+", default=DEFAULT_TICKERS)
    ap.add_argument("--repeats", type=int, default=3)
    ap.add_argument("--model", default="claude-sonnet-5-5")
    ap.add_argument("--budget-usd", type=float, required=True)
    ap.add_argument("--global-budget", type=float, default=None, help="stop before ALL runs together exceed this")
    ap.add_argument("--news", action="store_true", help="add Alpaca/Benzinga headlines, as the firm gets")
    ap.add_argument("--tag", default=None)
    a = ap.parse_args()

    out_dir = HERE / "results" / (a.tag or f"ablation_{a.window}_{a.model}")
    out_dir.mkdir(parents=True, exist_ok=True)
    log = out_dir / "decisions.jsonl"
    done, spent = set(), 0.0
    if log.exists():
        for line in log.read_text().splitlines():
            r = json.loads(line)
            done.add((r["ticker"], r["date"], r["repeat"]))
            spent += r["cost_usd"]

    cfg = DEFAULT_CONFIG.copy()
    cfg["data_cache_dir"] = str(HERE / "results" / "_data_cache")
    client = anthropic.Anthropic()
    start, end = WINDOWS[a.window]
    grid = [(t, d.isoformat(), r) for r in range(a.repeats) for d in fridays(start, end) for t in a.tickers]
    todo = [g for g in grid if g not in done]
    print(f"{out_dir.name}: {len(grid)} cells, {len(done)} done, running {len(todo)}, spent ${spent:.2f}")

    data_cache = {}
    for t, d, rep in todo:
        if spent > a.budget_usd:
            print(f"budget stop at ${spent:.2f}")
            break
        if a.global_budget and global_spent() + 0.05 > a.global_budget:
            print(f"global budget stop: all runs ${global_spent():.2f} of ${a.global_budget:.2f}")
            break
        if (t, d) not in data_cache:
            data_cache[(t, d)] = gather(t, d, cfg, a.news)
        t0 = time.time()
        err = None
        try:
            resp = client.messages.create(
                model=a.model,
                max_tokens=16000,
                messages=[{"role": "user", "content": PROMPT.format(t=t, d=d, **data_cache[(t, d)])}],
            )
            text = "".join(b.text for b in resp.content if b.type == "text")
            signal = "REVIEW" if resp.stop_reason == "refusal" else parse_rating(text)
            usage = {a.model: {"input_tokens": resp.usage.input_tokens, "output_tokens": resp.usage.output_tokens}}
        except anthropic.APIStatusError as e:
            signal, err, usage = "ERROR", f"{e.status_code}: {e.message}"[:500], {}
        except anthropic.APIConnectionError as e:
            signal, err, usage = "ERROR", f"connection: {e}"[:500], {}
        cost = sum(model_cost(m, u, (4.0, 20.0)) for m, u in usage.items())
        spent += cost
        u = usage.get(a.model, {})
        rec = dict(ticker=t, date=d, repeat=rep, signal=signal, error=err,
                   input_tokens=u.get("input_tokens", 0), output_tokens=u.get("output_tokens", 0),
                   cost_usd=round(cost, 4), seconds=round(time.time() - t0, 1), usage_by_model=usage)
        with log.open("a") as f:
            f.write(json.dumps(rec) + "\n")
        print(f"{t} {d} r{rep}: {signal:10s} ${cost:.3f}  total ${spent:.2f}")


if __name__ == "__main__":
    main()
