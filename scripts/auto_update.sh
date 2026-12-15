#!/usr/bin/env bash
# After every stage commit: analyze-final (tables, figures, summary.md, interpretation.md),
# commit, push final-run so the deployed viewer shows the new results (Victor, 2026-12-13).
# Also pushes any other new commit. Checks every 2 minutes; ends after the stage chain ends.
# Output: logs/auto_update.out
set -u
cd "$(dirname "$0")/.."
B=.venv/bin
note() { $B/python -c "import sys; from llm_investors.notify import notify; notify(sys.argv[1], sys.argv[2])" "$1" "$2"; }
last=""
wait_git() { while [ -e .git/index.lock ]; do sleep 5; done; }
step() {
  subj=$(git log -1 --format=%s)
  head=$(git rev-parse HEAD)
  if [[ "$subj" == Stage* ]] && [ "$head" != "$last" ]; then
    last=$head
    echo "$(date -Is) analysing after: $subj"
    if $B/analyze-final > logs/analyze_final.out 2>&1; then
      wait_git
      git add results docs 2>/dev/null
      git commit -q -m "analyze-final after: $subj (tables, figures, summary, interpretation)

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>" && echo "$(date -Is) committed analysis"
      last=$(git rev-parse HEAD)
    else
      note "analyze-final failed" "After: $subj. See logs/analyze_final.out. Runs continue."
    fi
  fi
  wait_git
  if [ -n "$(git rev-list origin/final-run..HEAD 2>/dev/null)" ]; then
    if git push -q origin final-run 2>&1; then echo "$(date -Is) pushed $(git log --oneline -1)"
    else echo "$(date -Is) push FAILED"; note "Push failed" "git push of final-run failed; results stay local."; fi
  fi
}
while pgrep -f "scripts/(overnight_(stages|sol)|run_chain).sh" > /dev/null; do step; sleep 120; done
sleep 10; step
echo "$(date -Is) done"
