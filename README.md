# RankLab

[![Tests on main](https://github.com/soumithkondamadugula/ranklab/actions/workflows/tests.yml/badge.svg?branch=main&event=push)](https://github.com/soumithkondamadugula/ranklab/actions/workflows/tests.yml?query=branch%3Amain)
[![MIT license](docs/mit-license.svg)](LICENSE)

**How stable is a ranking when the assumptions behind it change?**

RankLab is a Python toolkit and browser demo for ranking alternatives when criterion weights and utility estimates are uncertain. It compares Weighted Sum with Anchored TOPSIS and reports how often alternatives occupy each rank across simulated draws.

## Interactive web demo

[Open the live RankLab demo](https://ranklab-demo.vercel.app/). Choose a preset, edit the utilities or weights, and run the simulation. Switch methods to compare results and select a heatmap cell to see its share, standard error, and interval. Simulations run in your browser.

![RankLab desktop workspace showing simulation intervals, rank heatmaps, and pairwise shares](docs/ranklab-desktop.webp)

<details>
<summary>Mobile results screenshot</summary>

![RankLab mobile results showing winner intervals, Anchored TOPSIS ranks, and pairwise shares](docs/ranklab-mobile.webp)

</details>

## Quick start

Clone the repository and run these commands from its root with Python 3.10 or later. NumPy is the only Python runtime dependency.

```sh
git clone https://github.com/soumithkondamadugula/ranklab.git
cd ranklab
python -m pip install -e .
ranklab examples/sponsors.json --draws 10000 --seed 42
```

Enter utilities on a fixed 0–1 scale where higher is better. Use external reference points when converting costs to utilities. A criterion with weight zero contributes nothing to scoring.

## Architecture

```mermaid
flowchart TB
    CLI["Python API and CLI"] --> PY["Python simulation engine"]
    UI["Browser inputs and results interface"] -->|Run configuration| Worker["Browser worker"]
    Worker --> JS["JavaScript simulation engine"]
    JS -->|Reports via worker| UI
```

The Python engine is in `src/ranklab/core.py`. The browser worker runs the JavaScript implementation in `demo/model.mjs`. Parity tests compare both implementations on identical inputs and draws.

## Verified results

- **Reference agreement.** Scores matched PyMCDM and Scikit-Criteria within `1e-14` under matched scales, anchors, and weights. PySensMCDA reproduced both rank-share matrices exactly on 512 shared, untied draws.
- **Monte Carlo convergence.** Against a closed-form case, winner-share RMSE fell from 3.46 to 0.23 percentage points for Weighted Sum and from 3.62 to 0.20 for Anchored TOPSIS as draws increased from 128 to 32,768 across 12 seeds.
- **Batched simulation.** For 48 alternatives, 24 criteria, and 20,000 draws, median runtime fell from 5.469 to 2.163 seconds and median peak memory fell from 559.3 to 41.4 MiB, with intervals enabled in the batched run. Results depend on the workload and host.

## Documentation

| Guide | Contents |
|---|---|
| [Methodology](docs/methodology.md) | Scoring formulas, uncertainty models, worked examples, and limits of interpretation |
| [Python API and CLI](docs/api.md) | Function signatures, input shapes, and report fields |
| [Development and reproduction](docs/development.md) | Package structure, local demo, tests, and commands to reproduce the examples |
| [Validation report](validation/README.md) | Reference comparisons, sensitivity experiments, benchmark data, and charts |

Preference and measurement uncertainty follow explicit modeling assumptions. The reported intervals describe finite simulation sampling error under those assumptions. The presets and validation experiments are synthetic. Real-world calibration and outcome validation remain open.

## Provenance

AI assisted the implementation, tests, demo, experiments, benchmarks, figures, and documentation. Reported results come from executed code. Independent human review and external replication remain pending. The browser redesign draws on [Unslop by Damir Sokolovsky](https://github.com/heydamir/unslop).
