#!/bin/zsh
# With-news rerun (owner-approved 2026-10-31, new spend capped at $20 on top of the $49.29 first run).
# Same clean window, 1 repeat (the first run's repeats agreed 83%). News = Alpaca/Benzinga with a
# 16:00 ET cutoff on the decision date (alpaca_news_vendor.py). The ablation gets the same headlines.
# Shared ceiling: 49.29 + 18.50 = 67.79, leaving room for calls in flight. Resumable: re-run to continue.
cd "${0:A:h}"
mkdir -p results/logs
G=67.79
for t in AAPL GOOGL AMZN NVDA MSFT META TSLA JPM; do
  caffeinate -i .venv/bin/python -u run_tradingagents.py --window clean --tickers $t --repeats 1 \
    --news-vendor alpaca,yfinance --budget-usd 2.5 --global-budget $G --tag cleannews_$t \
    >> results/logs/cleannews_$t.log 2>&1 &
done
caffeinate -i .venv/bin/python -u single_prompt.py --news --repeats 1 --budget-usd 4 --global-budget $G \
  --tag ablationnews >> results/logs/ablationnews.log 2>&1 &
wait
echo "all done"
