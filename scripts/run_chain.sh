#!/usr/bin/env bash
# Run paid stages in order without waiting for replies (each authorised by Victor in advance).
#   scripts/run_chain.sh bear sideways high_vol A_bare ...
# Each stage runs under its budget-group limit; the chain commits after every stage (no push:
# scripts/auto_update.sh analyses, commits and pushes), stops at the first non-zero exit and
# notifies the phone. Output: logs/run_chain.out
set -u
cd "$(dirname "$0")/.."
B=.venv/bin
note() { $B/python -c "import sys; from llm_investors.notify import notify; notify(sys.argv[1], sys.argv[2])" "$1" "$2"; }
commit() {
  while [ -e .git/index.lock ]; do sleep 5; done
  git add results published cache/final docs AI_USE_LOG.md config 2>/dev/null
  git commit -q -m "$1

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>" && echo "$(date -Is) committed: $1"
}
for s in "$@"; do
  echo "$(date -Is) start $s"
  $B/run-final --stage "$s" --yes > "logs/${s}_run.out" 2>&1
  code=$?
  echo "exit $code" >> "logs/${s}_run.out"
  echo "$(date -Is) $s exit $code"
  commit "Stage $s: exit $code; results, published logs, reply cache"
  if [ "$code" != "0" ]; then
    note "Chain stopped at $s" "run-final exit $code. Later stages not started. See logs/${s}_run.out"
    exit 1
  fi
done
note "Chain done" "Stages complete: $*"
