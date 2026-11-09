"""Event flags for PREREG_V2.md part 3: a cell is an event if an earnings date is within 3 calendar days of the
decision Friday, or the ticker had >= 5 Benzinga headlines in the 7 days to 16:00 ET that Friday. Free data only.

  .venv/bin/python events.py          # writes results/events.json
"""
import glob
import json
from datetime import date, timedelta
from pathlib import Path

import pandas as pd
import yfinance as yf

import alpaca_news_vendor as news

HERE = Path(__file__).resolve().parent
OUT = HERE / "results" / "events.json"


def main():
    cells = sorted({(r["ticker"], r["date"]) for p in ["results/wide32_g*/decisions.jsonl",
                                                       "results/cleannews_*/decisions.jsonl"]
                    for f in glob.glob(str(HERE / p)) for r in map(json.loads, Path(f).read_text().splitlines())})
    earnings = {}
    for t in sorted({t for t, _ in cells}):
        idx = yf.Ticker(t).get_earnings_dates(limit=12).index
        earnings[t] = [d.date() for d in pd.to_datetime(idx)]
    out = {}
    for t, d in cells:
        day = date.fromisoformat(d)
        near = any(abs((e - day).days) <= 3 for e in earnings[t])
        n = len(news.fetch((day - timedelta(days=7)).isoformat(), d, 50, symbols=t))
        out[f"{t}|{d}"] = dict(earnings=near, headlines=n, event=near or n >= 5)
    OUT.write_text(json.dumps(out, indent=1))
    ev = sum(v["event"] for v in out.values())
    print(f"{len(out)} cells, {ev} events ({ev / len(out):.0%}); earnings {sum(v['earnings'] for v in out.values())}, "
          f">=5 headlines {sum(v['headlines'] >= 5 for v in out.values())}")


if __name__ == "__main__":
    main()
