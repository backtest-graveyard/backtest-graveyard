#!/bin/zsh
# Full pre-registered run: one process per ticker (clean window, 3 repeats) + the paper-window probe
# + the single-prompt ablation. Owner-approved total: $50 including earlier spend. Every process checks
# the shared ledger (global_spent) before each call; $48.50 leaves room for calls already in flight.
# caffeinate keeps the Mac awake; a sleeping Mac kills jobs silently. Resumable: re-run to continue.
cd "${0:A:h}"
mkdir -p results/logs
G=48.5
for t in AAPL GOOGL AMZN NVDA MSFT META TSLA JPM; do
  caffeinate -i .venv/bin/python -u run_tradingagents.py --window clean --tickers $t --repeats 3 \
    --budget-usd 6 --global-budget $G --tag clean55_$t >> results/logs/clean55_$t.log 2>&1 &
done
caffeinate -i .venv/bin/python -u run_tradingagents.py --window paper --tickers AAPL GOOGL AMZN \
  --budget-usd 5 --global-budget $G --tag paper55 >> results/logs/paper55.log 2>&1 &
caffeinate -i .venv/bin/python -u single_prompt.py --repeats 3 --budget-usd 10 --global-budget $G \
  --tag ablation55 >> results/logs/ablation55.log 2>&1 &
wait
echo "all done"
