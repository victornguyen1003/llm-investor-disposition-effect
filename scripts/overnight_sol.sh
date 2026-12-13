#!/usr/bin/env bash
# Sol (7.6) after the other stages (Victor sent the standard-tier price, 2026-12-13). Waits for
# scripts/overnight_stages.sh, runs only if every earlier stage ended with exit 0, then
# analyze-final, commit (no push) and a phone notification. Output: logs/overnight_sol.out
set -u
cd "$(dirname "$0")/.."
B=.venv/bin
note() { $B/python -c "import sys; from llm_investors.notify import notify; notify(sys.argv[1], sys.argv[2])" "$1" "$2"; }
while pgrep -f overnight_stages.sh > /dev/null; do sleep 60; done
for s in rep1 B goals bull bear sideways high_vol; do
  grep -q "^exit 0" "logs/${s}_run.out" 2>/dev/null || { note "Sol: not started" "Stage $s did not end with exit 0."; exit 1; }
done
$B/run-final --stage sol --yes > logs/sol_run.out 2>&1
code=$?; echo "exit $code" >> logs/sol_run.out; echo "$(date -Is) sol exit $code"
$B/analyze-final > logs/analyze_final.out 2>&1; a=$?
git add results published cache/final docs AI_USE_LOG.md config 2>/dev/null
git commit -q -m "Stage sol: exit $code; analyze-final exit $a; results, published logs, reply cache

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
note "Sol done" "Sol exit $code, analyze-final exit $a. All stages finished."
