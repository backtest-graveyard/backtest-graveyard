"""Re-ask the Portfolio Manager for a 0-100 conviction score on saved TradingAgents decisions (PREREG_V2.md, part 2).

Rebuilds the upstream PM prompt (agents/managers/portfolio_manager.py) from each saved full_states_log and adds
one request: a 0-100 score for the stock's 5-trading-day return vs the market. Same deep model (Sonnet 5.5).
The analysts and debates are not re-run. Append-only JSONL, so a budget stop resumes where it left off.

  .venv/bin/python pm_score.py --budget-usd 8 --dry-run      # count tokens, spend nothing
  .venv/bin/python pm_score.py --budget-usd 8
"""
import argparse
import glob
import json
import re
from pathlib import Path

import anthropic

from tradingagents.agents.context import (
    get_instrument_context_from_state,
    get_language_instruction,
    get_portfolio_context_from_state,
)
from tradingagents.agents.structured import NO_EXTERNAL_TOOLS

from run_tradingagents import PRICES

HERE = Path(__file__).resolve().parent
OUT = HERE / "results" / "pm_scores.jsonl"
SOURCES = ["results/wide32_g*/ta_results/*/TradingAgentsStrategy_logs/full_states_log_*.json",
           "results/cleannews_*/ta_results/*/TradingAgentsStrategy_logs/full_states_log_*.json"]


def prompt_for(state):
    """The upstream PM prompt, verbatim, plus the score request (no lessons: the saved state has none)."""
    return f"""As the Portfolio Manager, synthesize the risk analysts' debate and deliver the final trading decision.

{get_instrument_context_from_state(state)}

{get_portfolio_context_from_state(state)}

---

**Rating Scale** (use exactly one):
- **Buy**: Strong conviction to enter or add to position
- **Overweight**: Favorable outlook, gradually increase exposure
- **Hold**: Maintain current position, no action needed
- **Underweight**: Reduce exposure, take partial profits
- **Sell**: Exit position or avoid entry

**Context:**
- Research Manager's investment plan: **{state["investment_plan"]}**
- Trader's transaction proposal: **{state["trader_investment_plan"]}**

**Risk Analysts Debate History:**
{state["risk_debate_state"]["history"]}

---

Ground every conclusion in specific evidence from the analysts. The risk debate always contains conflicting stances; deciding which is stronger is the job, so conflict alone is not a reason to Hold. Commit to the stronger case, sized by how decisively it wins. Choose Hold only when the evidence is still balanced after that weighing, or too thin to support a call; do not force a direction to appear decisive. Weigh the analysts on their merits, independent of speaking order.

## Output

Write these sections, in this order, starting with the rating on its own line:

- **Rating**: exactly one of Buy / Overweight / Hold / Underweight / Sell
- **Score**: an integer 0-100 for how the stock will do over the next 5 trading days RELATIVE TO THE MARKET (0 = strongest underperform, 50 = neutral, 100 = strongest outperform). Use the whole range; the score is ranked against other stocks, so a Hold can still be 40 or 60.
- **Executive Summary**: the call and how to act on it, in at most 3 sentences

{NO_EXTERNAL_TOOLS}{get_language_instruction()}"""


def parse(text):
    rating = re.search(r"Rating\**:?\**\s*\**(Buy|Overweight|Hold|Underweight|Sell)", text)
    score = re.search(r"Score\**:?\**\s*\**(\d{1,3})", text)
    return (rating.group(1) if rating else None), (int(score.group(1)) if score else None)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="claude-sonnet-5-5")
    ap.add_argument("--budget-usd", type=float, required=True)
    ap.add_argument("--dry-run", action="store_true", help="count input tokens only (free endpoint)")
    ap.add_argument("--sources", nargs="+", default=SOURCES, help="state-log globs (forward test: results/fwd_*/...)")
    ap.add_argument("--out", default=str(OUT))
    ap.add_argument("--shard", default="0/1", help="i/n: run every n-th remaining decision (parallel processes)")
    a = ap.parse_args()

    p_in, p_out = next(v for k, v in PRICES.items() if a.model.startswith(k))
    out = Path(a.out)
    done, spent = set(), 0.0
    if out.exists():
        for line in out.read_text().splitlines():
            r = json.loads(line)
            done.add((r["ticker"], r["date"]))
            spent += r["cost_usd"]
    i, n = map(int, a.shard.split("/"))
    files = sorted(f for pat in a.sources for f in glob.glob(str(HERE / pat)))[i::n]  # shard before resume filter
    todo = []
    for f in files:
        s = json.loads(Path(f).read_text())
        if (s["company_of_interest"], s["trade_date"]) not in done:
            todo.append(s)
    print(f"{len(files)} saved decisions, {len(done)} scored, {len(todo)} to go, spent so far ${spent:.2f}")

    client = anthropic.Anthropic()
    if a.dry_run:
        n = [client.messages.count_tokens(model=a.model, messages=[{"role": "user", "content": prompt_for(s)}]
                                          ).input_tokens for s in todo]
        est = sum(n) / 1e6 * p_in + len(n) * 120 / 1e6 * p_out
        print(f"input tokens: {sum(n):,} (mean {sum(n) / max(len(n), 1):,.0f}); est. cost ${est:.2f} "
              f"assuming 120 output tokens each")
        return

    per = None
    for s in todo:
        if per and spent + 1.5 * per > a.budget_usd:
            print(f"budget stop: spent ${spent:.2f}")
            break
        msg = client.messages.create(model=a.model, max_tokens=120,  # rating + score come first; the summary is cut, cost capped (2026-11-05)
                                     messages=[{"role": "user", "content": prompt_for(s)}])
        text = "".join(b.text for b in msg.content if b.type == "text")
        rating, score = parse(text)
        cost = msg.usage.input_tokens / 1e6 * p_in + msg.usage.output_tokens / 1e6 * p_out
        spent += cost
        per = cost if per is None else 0.7 * per + 0.3 * cost
        rec = dict(ticker=s["company_of_interest"], date=s["trade_date"], orig_rating=s["final_rating"],
                   rating=rating, score=score, input_tokens=msg.usage.input_tokens,
                   output_tokens=msg.usage.output_tokens, cost_usd=round(cost, 5), text=text)
        with out.open("a") as f:
            f.write(json.dumps(rec) + "\n")
        print(f"{rec['ticker']:5s} {rec['date']}: {s['final_rating']:11s} -> {rating} {score}  total ${spent:.2f}")


if __name__ == "__main__":
    main()
