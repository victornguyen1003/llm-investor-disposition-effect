#!/usr/bin/env bash
# Overnight chain after Batch A (Victor, 2026-12-12: "after the run finishes, consider if more
# paths needed; if needed, start running"). Waits for stage A to end, analyses it, applies the
# pre-set rule (`paths-rule`, plan §5.4b) and, only if the rule says so, runs stage
# A_paths10_19 (12 fixed personas x 3 arms x paths 10-19; $0.77 typical, $1.98 worst case).
# No commit, no push. Output: logs/overnight_paths.out
set -u
cd "$(dirname "$0")/.."
B=.venv/bin
note() { $B/python -c "import sys; from llm_investors.notify import notify; notify(sys.argv[1], sys.argv[2])" "$1" "$2"; }

until grep -q "^exit " logs/A_run.out 2>/dev/null; do sleep 60; done
code=$(grep "^exit " logs/A_run.out | tail -1 | awk '{print $2}')
echo "$(date -Is) stage A ended with exit $code"
if [ "$code" != "0" ]; then
  note "Overnight: stopped" "Batch A exit $code; extra paths not started."
  exit 1
fi

$B/analyze-final --no-robustness || { note "Overnight: stopped" "analyze-final failed after Batch A."; exit 1; }
$B/paths-rule; rule=$?
echo "$(date -Is) paths-rule exit $rule"
if [ "$rule" = "10" ]; then
  note "Overnight: no extra paths" "Rule: all 11 fixed-persona contrasts conclusive at 10 paths. Nothing started."
  $B/analyze-final
  exit 0
elif [ "$rule" != "0" ]; then
  note "Overnight: stopped" "paths-rule exit $rule; extra paths not started."
  exit 1
fi

note "Overnight: extra paths starting" "Rule says extend (see results/final/paths_rule.json). Starting A_paths10_19, ~\$0.77."
$B/run-final --stage A_paths10_19 --yes > logs/A_paths10_19_run.out 2>&1
ext=$?
echo "exit $ext" >> logs/A_paths10_19_run.out
echo "$(date -Is) A_paths10_19 exit $ext"
$B/analyze-final
echo "$(date -Is) analyze-final exit $?"
