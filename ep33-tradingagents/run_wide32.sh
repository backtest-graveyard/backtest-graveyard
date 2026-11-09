#!/bin/zsh
# 32-stock cross-section (PREREG_WIDE32.md). Owner-approved 2026-10-31, hard cap $55 of new spend.
# 8 processes x 4 tickers, 1 repeat, news on. Shared ceiling = spend at launch ($66.10) + $54 (margin for
# calls in flight). Resumable: re-run to continue.
cd "${0:A:h}"
mkdir -p results/logs
G=120.10
groups=("BAC GS V MA" "UNH LLY JNJ MRK" "ABBV PFE XOM CVX" "COP CAT GE HON" "UNP BA PG KO"
        "PEP WMT COST HD" "MCD NKE NFLX DIS" "AVGO ORCL AMD NEE")
i=1
for g in "${groups[@]}"; do
  caffeinate -i .venv/bin/python -u run_tradingagents.py --window clean --tickers ${=g} --repeats 1 \
    --news-vendor alpaca,yfinance --budget-usd 7.5 --global-budget $G --tag wide32_g$i \
    >> results/logs/wide32_g$i.log 2>&1 &
  i=$((i+1))
done
wait
echo "all done"
