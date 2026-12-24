"""Same input, same result; and a repeated result is not recorded twice."""

import json
from pathlib import Path
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from biopath.candidates import all_walkable
from biopath.mapio import load_map_data
from biopath.run_pipeline import SolveOptions, build_benchmark_payload, run_solve
from run_history import compare_latest, fingerprint, read_history, site_rows

MAP = {
    "name": "Tiny yard",
    "cell_size_m": 1.0,
    "ascii": [
        "#########",
        "#.......#",
        "#..##...#",
        "#.......#",
        "#########",
    ],
}


def _run(runs_root: Path, *, seed: int = 7, k: int = 2) -> str:
    options = SolveOptions(
        k=k,
        objective="robust_capture",
        local_improve=True,
        mc_runs=20,
        time_horizon_steps=8,
        seed=seed,
        create_run=True,
    )
    result = run_solve(MAP, runs_root=runs_root, options=options)
    grid_map = load_map_data(MAP)
    build_benchmark_payload(
        result=result,
        grid_map=grid_map,
        candidates=all_walkable(grid_map),
        options=options,
        baseline_samples=3,
        baseline_mode="heuristic",
        heuristic_spacing_cells=2,
    )
    return result["run_id"]


def test_same_input_gives_same_result_and_is_recorded_once():
    with tempfile.TemporaryDirectory() as tmp:
        runs = Path(tmp)
        first = _run(runs)
        assert compare_latest(runs, record=True) == (True, first)
        before = (runs / "history.csv").read_bytes()

        second = _run(runs)
        assert second != first
        assert compare_latest(runs, record=True) == (False, second)
        assert (runs / "history.csv").read_bytes() == before


def test_changed_result_is_recorded():
    with tempfile.TemporaryDirectory() as tmp:
        runs = Path(tmp)
        _run(runs, seed=7)
        compare_latest(runs, record=True)
        changed = _run(runs, seed=8)
        assert compare_latest(runs, record=False) == (True, changed)
        assert len(read_history(runs / "history.csv")) == 1
        assert compare_latest(runs, record=True) == (True, changed)
        assert [row["run_id"] for row in read_history(runs / "history.csv")][-1] == changed


def test_fingerprint_ignores_only_id_time_and_paths():
    metrics = {"run_id": "a", "created_at": "x", "artifacts": {"run_dir": "a"}, "score": 34.9625}
    same = {"run_id": "b", "created_at": "y", "artifacts": {"run_dir": "b"}, "score": 34.9625}
    assert fingerprint(metrics, None) == fingerprint(same, None)
    assert fingerprint(metrics, None) != fingerprint({**metrics, "score": 34.962500001}, None)
    assert fingerprint(metrics, None) != fingerprint(metrics, {"baseline": 0.15})


def test_other_configurations_do_not_hide_the_previous_run():
    with tempfile.TemporaryDirectory() as tmp:
        runs = Path(tmp)
        _run(runs, k=2)
        compare_latest(runs, record=True)
        _run(runs, k=1)
        assert compare_latest(runs, record=True)[0] is True
        _run(runs, k=2)
        assert compare_latest(runs, record=True)[0] is False


def test_site_rows_come_from_history_and_unrecorded_runs():
    with tempfile.TemporaryDirectory() as tmp:
        runs = Path(tmp)
        first = _run(runs)
        compare_latest(runs, record=True)
        saved = json.loads((runs / first / "metrics.json").read_text())
        for path in (runs / first).iterdir():
            path.unlink()
        (runs / first).rmdir()
        second = _run(runs)

        rows = site_rows(runs)
        assert {row["run_id"] for row in rows} == {first, second}
        old = next(row for row in rows if row["run_id"] == first)
        assert old["robust_score"] == saved["robust_score"]
        assert old["created_at"] == saved["created_at"]
        assert len(site_rows(runs, limit=1)) == 1
