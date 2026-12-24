# BioPath Platform

BioPath turns a site map into trap coordinates plus a rerunnable proof bundle.

`Map in -> traps out -> proof attached.`

**Try it:** <https://zhouyi-xiaoxiao.github.io/biopath-platform/> places traps on a synthetic farm map in the browser, with the proof beside them.

Status, December 2026: a research prototype, built in 2026 for the University of Bristol Early Career Enterprise Fellowship and presented at the university's Festival of Enterprise on 10 June 2026. Every map in this repository is synthetic; the numbers are demo metrics, not field results.

## What the proof bundle contains

For one fixed run (`run_id`):

- optimized score
- heuristic baseline mean (primary) + random baseline (secondary)
- uplift vs baseline
- robust score (worst-case across stress scenarios)
- Monte Carlo run count

## Reproduce a run

```bash
python -m pip install -e '.[dev]'

python3 scripts/run_benchmark.py \
  --map site/data/cambridge-photo-informed-map.json \
  --k 6 \
  --objective capture_prob \
  --mc-runs 140 \
  --time-horizon-steps 48 \
  --seed 7 \
  --baseline-mode heuristic \
  --baseline-samples 40

bash scripts/publish_site.sh
python3 scripts/sync_pitch_from_latest.py
```

The solver is plain Python, so the benchmark step can take a minute or more. The same map, options and seed give the same result; only the run id, the timestamp and the paths differ.

Then serve the site:

```bash
python -m http.server 8080 --directory site
```

Open `http://127.0.0.1:8080`.

## Recorded runs

`runs/history.csv` has one line per recorded run: id, time, map, objective, trap count, the two headline scores and a fingerprint of the full result without its id, time and paths. Below the header line, the first 2,270 entries cover every run saved between 23 February and 23 December 2026. From the evening of 24 February on, 2,245 of them are the scheduled benchmark on the demo farm, and all 2,245 gave the same result.

The benchmark workflow now runs when the solver, a map or the packaging changes, and once a week. It adds a line, and a directory under `runs/`, only when the result differs from the last recorded run of the same map, objective and trap count. If the solver, a map or the packaging changes on `main` while a run is in progress, that run is not recorded; the new commit gets its own.

`runs/` keeps the full files for the first run of each code version, the first run of each distinct result, the runs the site cites, and the latest one. The other directories are still in the git history. To bring one back in a full clone:

```bash
id=20260321T123416Z-4a71278a   # any run_id from runs/history.csv
git checkout "$(git log --diff-filter=A --format=%H -1 -- "runs/$id/metrics.json")" -- "runs/$id"
```

## API

Run API:

```bash
uvicorn api.main:app --host 0.0.0.0 --port 8001
```

Endpoints:

- `POST /api/solve`
- `POST /api/benchmark`
- `GET /api/runs/latest`
- `GET /api/runs/{run_id}`
- `GET /api/runs`

Example:

```bash
curl -X POST http://127.0.0.1:8001/api/benchmark \
  -H 'Content-Type: application/json' \
  -d '{
    "map_path": "site/data/cambridge-photo-informed-map.json",
    "k": 6,
    "objective": "capture_prob",
    "mc_runs": 140,
    "time_horizon_steps": 48,
    "seed": 7,
    "baseline_mode": "heuristic",
    "baseline_samples": 40
  }'
```

## Documentation

- Public page: `site/index.html`, with the browser port of the placement solver in `site/solver.js` (checked against the Python solver by `tests/test_browser_solver_parity.py`). After changing either, run `node scripts/prerender_home.cjs` to refresh the plan the page shows before scripts load. The February 2026 pitch studio now lives at `site/studio.html`.

- Metrics and proof definitions: `docs/METRICS_AND_PROOF.md`
- Reproducibility workflow: `docs/REPRODUCIBILITY.md`
- Commercial ROI model: `docs/COMMERCIAL_ROI_MODEL.md`
- OpenClaw/Codex multi-agent workflow: `docs/MULTIAGENT_PLAYBOOK.md`
- Pitch quickstart: `docs/PITCH_QUICKSTART.md`
- Judge Q&A bank: `docs/PITCH_QA_BANK.md`

## CLI

```bash
python -m biopath.cli solve --map <path> --k <int> --objective capture_prob --mc-runs 120 --time-horizon-steps 40 --out-json out.json --report report.md
```

## Tests

```bash
python3 -P -m pytest -q tests
```

UI smoke (Playwright):

```bash
npm install
npx playwright install chromium
npm run test:ui
```

## Developer utilities (optional)

Automation and escalation scripts under `scripts/` speed up iteration, but they are not runtime dependencies of the solver/API/product proof flow.

## Related repositories & author

- [BioPath live application](https://zhouyi-xiaoxiao.github.io/biopath-platform/)
- [Valley K-small](https://github.com/zhouyi-xiaoxiao/valley-k-small), a related reproducible random-walk research platform
- [Master dissertation](https://github.com/zhouyi-xiaoxiao/master-dissertation), a companion mathematical research repository
- [Zhouyi Xiaoxiao](https://zhouyixiaoxiao.com/)

### BibTeX

```bibtex
@software{zhouyi_biopath_platform,
  author = {Zhouyi, Xiaoxiao},
  title = {BioPath Platform},
  year = {2026},
  url = {https://github.com/zhouyi-xiaoxiao/biopath-platform}
}
```
