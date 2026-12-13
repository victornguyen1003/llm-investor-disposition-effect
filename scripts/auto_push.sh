#!/usr/bin/env bash
# Push final-run to GitHub after every stage commit, so the deployed viewer sees each result
# (Victor, 2026-12-13). Checks every 2 minutes; ends after the Sol chain ends and the last
# commit is pushed. Output: logs/auto_push.out
set -u
cd "$(dirname "$0")/.."
note() { .venv/bin/python -c "import sys; from llm_investors.notify import notify; notify(sys.argv[1], sys.argv[2])" "$1" "$2"; }
push_if_ahead() {
  [ -e .git/index.lock ] && return
  if [ -n "$(git rev-list origin/final-run..HEAD 2>/dev/null)" ]; then
    if git push -q origin final-run 2>&1; then
      echo "$(date -Is) pushed $(git log --oneline -1)"
    else
      echo "$(date -Is) push FAILED"; note "Push failed" "git push of final-run failed; results stay local."
    fi
  fi
}
while pgrep -f "overnight_(stages|sol).sh" > /dev/null; do push_if_ahead; sleep 120; done
sleep 5; push_if_ahead
echo "$(date -Is) done"
