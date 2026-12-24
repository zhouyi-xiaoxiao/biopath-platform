"""The record job commits a result only next to the code that produced it."""

import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import textwrap

ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = ROOT / ".github" / "workflows" / "benchmark.yml"


def _record_script() -> str:
    step = WORKFLOW.read_text().split("- name: Commit the new result\n", 1)[1]
    return textwrap.dedent(step.split("run: |\n", 1)[1])


def _git(cwd: Path, *args: str) -> str:
    command = ["git", "-c", "user.name=Test", "-c", "user.email=test@example.com", *args]
    return subprocess.run(command, cwd=cwd, env=_env(), check=True, capture_output=True, text=True).stdout.strip()


def _env(**extra: str) -> dict[str, str]:
    return {**os.environ, "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1", **extra}


def _write_run(runs: Path, run_id: str, score: float) -> None:
    run_dir = runs / run_id
    run_dir.mkdir(parents=True)
    metrics = {
        "run_id": run_id,
        "created_at": run_id,
        "map": {"name": "Tiny yard"},
        "objective": {"name": "robust_capture"},
        "traps": [{"row": 1, "col": 1}],
        "capture_probability": score,
        "robust_score": score,
        "artifacts": {"run_dir": f"runs/{run_id}"},
    }
    for path in (run_dir / "metrics.json", runs / "latest.json"):
        path.write_text(json.dumps(metrics))


def _record_after(tmp: Path, change: str | None) -> tuple[str, str, str]:
    """Benchmark one commit, change a file on main, then run the record step.

    Returns main before and after the step, and the step's output.
    """
    remote, dev, job = tmp / "remote.git", tmp / "dev", tmp / "job"
    _git(tmp, "init", "-q", "--bare", str(remote))
    _git(remote, "symbolic-ref", "HEAD", "refs/heads/main")
    _git(tmp, "init", "-q", str(dev))
    _git(dev, "checkout", "-q", "-b", "main")
    (dev / "scripts").mkdir()
    for name in ("run_history.py", "publish_site.sh"):
        shutil.copy(ROOT / "scripts" / name, dev / "scripts" / name)
    (dev / ".gitignore").write_text("__pycache__/\n")
    (dev / "biopath").mkdir()
    (dev / "biopath" / "solver.py").write_text("version = 1\n")
    _write_run(dev / "runs", "run-1", 0.4)
    subprocess.run(["python3", "scripts/run_history.py", "record"], cwd=dev, check=True, capture_output=True)
    _git(dev, "add", ".")
    _git(dev, "commit", "-q", "-m", "benchmarked")
    _git(dev, "push", "-q", str(remote), "main")
    benchmarked = _git(dev, "rev-parse", "HEAD")

    _write_run(tmp / "benchmark-run", "run-2", 0.5)

    if change:
        path = dev / change
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("changed\n")
        _git(dev, "add", ".")
        _git(dev, "commit", "-q", "-m", "main moved")
        _git(dev, "push", "-q", str(remote), "main")
    before = _git(remote, "rev-parse", "main")

    _git(tmp, "clone", "-q", "--depth", "1", remote.as_uri(), str(job))
    step = subprocess.run(
        ["bash", "-e", "-c", _record_script()],
        cwd=job,
        env=_env(BENCHMARKED=benchmarked, RUNNER_TEMP=str(tmp)),
        capture_output=True,
        text=True,
    )
    assert step.returncode == 0, step.stdout + step.stderr
    return before, _git(remote, "rev-parse", "main"), step.stdout


def test_record_job_and_trigger_use_the_same_paths():
    text = WORKFLOW.read_text()
    trigger = text.split("    paths:\n", 1)[1].split("  schedule:", 1)[0]
    inputs = text.split("inputs=(\n", 1)[1].split(")\n", 1)[0]
    assert re.findall(r"'([^']+)'", trigger) == re.findall(r"'([^']+)'", inputs)


def test_result_is_dropped_when_the_solver_changed_meanwhile():
    with tempfile.TemporaryDirectory() as tmp:
        before, after, output = _record_after(Path(tmp), "biopath/solver.py")
        assert after == before
        assert "result not recorded" in output


def test_result_is_recorded_when_only_other_files_changed():
    with tempfile.TemporaryDirectory() as tmp:
        before, after, _ = _record_after(Path(tmp), "docs/notes.md")
        remote = Path(tmp) / "remote.git"
        assert after != before
        assert _git(remote, "rev-parse", "main^") == before
        assert "Benchmarked at " in _git(remote, "log", "-1", "--format=%B", "main")
        assert json.loads(_git(remote, "show", "main:runs/latest.json"))["run_id"] == "run-2"
        assert "run-2" in _git(remote, "show", "main:runs/history.csv")
