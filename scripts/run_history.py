#!/usr/bin/env python3
"""Keep one line per benchmark run in runs/history.csv and skip repeated results.

check   compare the run in runs/latest.json with the last recorded run of the
        same map, objective and trap count
record  the same, and append the run to runs/history.csv if the result differs

Both print changed=true|false and run_id=... on stdout, in the form GitHub
Actions reads from $GITHUB_OUTPUT. Everything else goes to stderr.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
FIELDS = [
    "run_id",
    "created_at",
    "map",
    "objective",
    "k",
    "capture_probability",
    "robust_score",
    "fingerprint",
]
# These differ between two runs of the same code on the same input.
VOLATILE = {"run_id", "created_at", "artifacts", "run"}


def _stable(value):
    if isinstance(value, dict):
        return {k: _stable(v) for k, v in value.items() if k not in VOLATILE}
    if isinstance(value, list):
        return [_stable(v) for v in value]
    return value


def fingerprint(metrics: dict, benchmark: dict | None) -> str:
    """Hash of a result without its id, timestamp and paths.

    Numbers are compared exactly. The heatmap is left out: it is drawn from the same numbers, and its bytes
    depend on the matplotlib version.
    """
    text = json.dumps([_stable(metrics), _stable(benchmark)], sort_keys=True)
    return hashlib.sha256(text.encode()).hexdigest()[:16]


def row_for(run_dir: Path) -> dict[str, str]:
    metrics = json.loads((run_dir / "metrics.json").read_text())
    bench_path = run_dir / "benchmark.json"
    benchmark = json.loads(bench_path.read_text()) if bench_path.exists() else None
    row = {
        "run_id": metrics["run_id"],
        "created_at": metrics["created_at"],
        "map": metrics["map"]["name"],
        "objective": metrics["objective"]["name"],
        "k": len(metrics["traps"]),
        "capture_probability": metrics["capture_probability"],
        "robust_score": metrics["robust_score"],
        "fingerprint": fingerprint(metrics, benchmark),
    }
    return {name: str(value) for name, value in row.items()}


def read_history(path: Path) -> list[dict[str, str]]:
    if not path.exists():
        return []
    with path.open(newline="") as handle:
        return list(csv.DictReader(handle))


def append_history(path: Path, rows: list[dict[str, str]]) -> None:
    is_new = not path.exists()
    with path.open("a", newline="") as handle:
        writer = csv.DictWriter(handle, FIELDS, lineterminator="\n")
        if is_new:
            writer.writeheader()
        writer.writerows(rows)


def previous_run(history: list[dict[str, str]], row: dict[str, str]) -> dict[str, str] | None:
    """Last recorded run with the same map, objective and trap count."""
    for old in reversed(history):
        if all(old[name] == row[name] for name in ("map", "objective", "k")):
            return old
    return None


def site_rows(runs_root: Path, limit: int = 120) -> list[dict]:
    """Newest runs for site/data/runs.json: the history plus unrecorded local runs."""
    rows = {row["run_id"]: row for row in read_history(runs_root / "history.csv")}
    for path in runs_root.glob("*/metrics.json"):
        if path.parent.name not in rows:
            try:
                rows[path.parent.name] = row_for(path.parent)
            except (OSError, ValueError, KeyError, TypeError):
                continue
    return [
        {
            "run_id": row["run_id"],
            "created_at": row["created_at"],
            "capture_probability": float(row["capture_probability"]),
            "robust_score": float(row["robust_score"]),
            "objective": row["objective"],
        }
        for _, row in sorted(rows.items(), reverse=True)[:limit]
    ]


def compare_latest(runs_root: Path, *, record: bool) -> tuple[bool, str]:
    run_id = json.loads((runs_root / "latest.json").read_text())["run_id"]
    row = row_for(runs_root / run_id)
    history_path = runs_root / "history.csv"
    history = read_history(history_path)
    if any(old["run_id"] == run_id for old in history):
        print(f"{run_id} is already in the history", file=sys.stderr)
        return False, run_id

    old = previous_run(history, row)
    changed = old is None or old["fingerprint"] != row["fingerprint"]
    if old is None:
        print(f"{run_id}: first run for this map, objective and trap count", file=sys.stderr)
    elif changed:
        print(f"{run_id}: result differs from {old['run_id']}", file=sys.stderr)
    else:
        print(f"{run_id}: same result as {old['run_id']}, nothing to record", file=sys.stderr)
    if changed and record:
        append_history(history_path, [row])
    return changed, run_id


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("command", choices=["check", "record"])
    parser.add_argument("--runs-root", type=Path, default=ROOT / "runs")
    args = parser.parse_args()
    changed, run_id = compare_latest(args.runs_root, record=args.command == "record")
    print(f"changed={'true' if changed else 'false'}")
    print(f"run_id={run_id}")


if __name__ == "__main__":
    main()
