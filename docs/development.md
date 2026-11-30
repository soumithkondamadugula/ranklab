# Development and reproduction

Run the commands from the repository root after [cloning RankLab](../README.md#quick-start). Use Python 3.10+ and Node.js 22 for the full test suite.

## Repository structure

| Path | Role |
|---|---|
| [`src/ranklab/__init__.py`](../src/ranklab/__init__.py) | Public Python exports |
| [`src/ranklab/core.py`](../src/ranklab/core.py) and [`cli.py`](../src/ranklab/cli.py) | Scoring, sampling, report assembly, and CLI |
| [`demo/`](../demo/) | Static results interface in `app.mjs`, worker in `worker.mjs`, and simulation model in `model.mjs` |
| [`tests/`](../tests/) | Python unit tests, Python–JavaScript parity tests, and Playwright browser regressions |
| [`examples/`](../examples/) | Synthetic sponsorship dataset and reproducible baseline reports |
| [`validation/`](../validation/) | Reference comparisons, sensitivity and convergence studies, benchmarks, and figures |

## Local demo

```sh
python -m http.server 8000 --directory demo
```

Open [http://localhost:8000](http://localhost:8000) while the server is running.

## Tests

```sh
python -m pip install -e '.[dev]'
python -m pytest -q
npm ci
npx playwright install --with-deps chromium firefox webkit
npm run test:browser
```

The browser installation line includes Linux system packages. On macOS, use `npx playwright install chromium firefox webkit`. Node 22 on your PATH enables the browser parity tests within pytest. Those tests compare scores and diagnostic shares on identical draws. The Playwright suite also checks displayed values under identical scenarios, including a tie.

Playwright serves `demo/` locally. Run one engine with `npm run test:browser -- --project=chromium`. Set `RANKLAB_PYTHON` to choose the Python executable. To smoke-test the public demo:

```sh
RANKLAB_TEST_URL=https://ranklab-demo.vercel.app/ npm run test:browser -- --project=chromium
```

[GitHub Actions](https://github.com/soumithkondamadugula/ranklab/actions/workflows/tests.yml) runs Python 3.10–3.12 and Chromium, Firefox, and WebKit jobs on pushes and pull requests. Browser failures retain screenshots and traces. The maximum-size test records runtime and animation frames during the simulation. Timings vary by browser and hardware.

The tests pin Playwright 1.63.0 to use a Firefox build that predates the [accessibility crash in Playwright #44135](https://github.com/microsoft/playwright/issues/44135). All three engines use the same axe-core rules and assertions. The suite uses emulated viewports, keyboard interactions, and axe scans. Physical-device and assistive-technology testing remain open.

## Reproduce the published experiments

```sh
python examples/run_experiment.py
```

The script writes the [sponsorship results file](../examples/experiment_results.json) using four fictional alternatives, three uncertainty settings, and both scoring methods. Each setting uses 10,000 draws with seed 42. Concentration and utility noise both vary between settings. Results illustrate how rankings change under those combined assumptions.

For the larger experiments, reference-library comparisons, and performance measurements, follow the pinned environments and commands in the [validation report](../validation/README.md#reproduction). Some scripts rewrite their checked-in result files.

## Provenance

AI assisted the implementation, tests, demo, experiments, benchmarks, figures, and documentation. Reported results come from executed code. Independent human review and external replication remain pending. The browser redesign draws on [Unslop by Damir Sokolovsky](https://github.com/heydamir/unslop).
