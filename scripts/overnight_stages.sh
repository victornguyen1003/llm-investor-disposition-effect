#!/usr/bin/env bash
# Remaining paid stages without waiting for replies (Victor, 2026-12-12: "set up to run all the
# other stages later without my reply" = G3 for 7.2, 7.3, 7.4, 7.5). Sol (7.6) is left out:
# its price and tier are not confirmed. Waits for scripts/overnight_paths.sh to end, then runs
# rep1, B, goals and the four regimes in plan order, each under its own budget-group limit,
# commits after every stage (no push), stops at the first non-zero exit and notifies the phone.
# Output: logs/overnight_stages.out
set -u
cd "$(dirname "$0")/.."
B=.venv/bin
note() { $B/python -c "import sys; from llm_investors.notify import notify; notify(sys.argv[1], sys.argv[2])" "$1" "$2"; }
commit() {
  git add results published cache/final docs AI_USE_LOG.md config 2>/dev/null
  git commit -q -m "$1

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>" && echo "$(date -Is) committed: $1"
}

while pgrep -f overnight_paths.sh > /dev/null; do sleep 60; done
echo "$(date -Is) overnight_paths ended"
tail -5 logs/overnight_paths.out
if ! grep -q "^exit 0" logs/A_run.out; then
  note "Overnight stages: not started" "Batch A did not end with exit 0."
  exit 1
fi
commit "Batch A 7.1 (and A_paths10_19 if the rule extended it): results, published logs, reply cache"

for s in rep1 B goals bull bear sideways high_vol; do
  echo "$(date -Is) start $s"
  $B/run-final --stage "$s" --yes > "logs/${s}_run.out" 2>&1
  code=$?
  echo "exit $code" >> "logs/${s}_run.out"
  echo "$(date -Is) $s exit $code"
  commit "Stage $s: exit $code; results, published logs, reply cache"
  if [ "$code" != "0" ]; then
    note "Overnight stages: stopped at $s" "run-final exit $code. Later stages not started. See logs/${s}_run.out"
    $B/analyze-final > logs/analyze_final.out 2>&1
    exit 1
  fi
done

$B/analyze-final > logs/analyze_final.out 2>&1
a=$?
echo "$(date -Is) analyze-final exit $a"
commit "analyze-final after rep1, B, goals and regimes"
note "Overnight stages: all done" "rep1, B, goals, bull, bear, sideways, high_vol complete; analyze-final exit $a. Sol waits for its price."
