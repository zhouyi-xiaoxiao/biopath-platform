#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
export PYTHONPATH="$ROOT:${PYTHONPATH:-}"

python3 scripts/run_benchmark.py --map site/data/cambridge-photo-informed-map.json --k 6 --objective capture_prob --mc-runs 140 --time-horizon-steps 48 --seed 7 --baseline-mode heuristic --baseline-samples 40
python3 scripts/summarize_delta.py || true
result="$(python3 scripts/run_history.py record)"
run_id="$(sed -n 's/^run_id=//p' <<<"$result")"
bash scripts/publish_site.sh
python3 scripts/sync_pitch_from_latest.py
python3 -P -m pytest -q tests

git rev-parse --is-inside-work-tree >/dev/null 2>&1 || exit 0
if ! grep -qx 'changed=true' <<<"$result"; then
  echo "Same result as the last recorded run: no branch, no commit."
else
  branch="codex/auto-$(date -u +%Y%m%d-%H%M%S)"
  git checkout -b "$branch" >/dev/null 2>&1 || git checkout "$branch"
  git add runs/history.csv runs/latest.json "runs/$run_id" site/data
  git commit -m "auto: benchmark iteration update" || true

  if git remote get-url origin >/dev/null 2>&1; then
    git push -u origin "$branch" || true
    if command -v gh >/dev/null 2>&1; then
      gh pr create --fill --base main --head "$branch" || true
    fi
  fi
fi
