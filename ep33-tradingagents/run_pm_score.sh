#!/bin/zsh
# PREREG_V2.md part 2: 0-100 PM score re-ask on all 598 saved with-news decisions. Owner cap $13 (2026-11-05),
# split across 4 parallel shards; each shard writes its own file, merged into results/pm_scores.jsonl after.
cd "${0:A:h}"
mkdir -p results/logs
for i in 0 1 2 3; do
  caffeinate -i .venv/bin/python -u pm_score.py --budget-usd 3.2 --shard $i/4 --out results/pm_scores_s$i.jsonl \
    >> results/logs/pm_score_s$i.log 2>&1 &
done
wait
cat results/pm_scores_s*.jsonl > results/pm_scores.jsonl
echo "all done: $(wc -l < results/pm_scores.jsonl) scores"
