# RankLab

**How stable is a ranking when the assumptions behind it change?**

RankLab is an experimental Python toolkit for decision ranking under uncertain preferences and criterion values. It compares weighted-sum scoring with a fixed-anchor TOPSIS-style method, then estimates how frequently each alternative occupies each rank under explicitly modeled uncertainty.

## Interactive web demo

[Open the live RankLab demo](https://ranklab-demo.vercel.app/)

![RankLab desktop workspace showing simulation intervals, rank heatmaps, and pairwise shares](docs/ranklab-desktop.webp)

<details>
<summary>Mobile results screenshot</summary>

![RankLab mobile results showing winner intervals, Anchored TOPSIS ranks, and pairwise shares](docs/ranklab-mobile.webp)

</details>

The demo compares Weighted Sum and Anchored TOPSIS on the same seeded draws. It runs entirely in a browser worker and needs no API keys, account, or runtime dependencies.

1. Choose **Sponsorship selection**, **Startup evaluation**, or **Business prioritization**.
2. Edit the alternatives, criteria, weights, and utilities. Assign higher utility to better outcomes using a fixed 0–1 scale. Set a criterion's weight to zero to exclude it.
3. Adjust preference concentration, measurement noise, draws, and seed. Select **Run simulation** to refresh both methods.
4. Compare the baseline winners and their first-place shares. Switch methods to inspect rank distributions, expected ranks, and the pairwise matrix. Select any colored cell for its interpretation, Monte Carlo standard error, and pointwise confidence interval.

To run the demo locally, start a static server from the repository root and open [http://localhost:8000](http://localhost:8000).

```bash
python -m http.server 8000 --directory demo
```

### Browser regression tests

Use Node 22 and Python 3.10 or later. On Linux, install the Playwright browsers and their system dependencies with the command below. On macOS, use `npx playwright install`.

```sh
python -m pip install -e '.[dev]'
npm ci
npx playwright install --with-deps chromium firefox webkit
npm run test:browser
```

Playwright serves `demo/` locally. Run a single engine with `npm run test:browser -- --project=chromium`. Use `RANKLAB_PYTHON` to specify the Python executable. To run the smoke test against production:

```sh
RANKLAB_TEST_URL=https://ranklab-demo.vercel.app/ npm run test:browser -- --project=chromium
```

The browser tests pin Playwright 1.63.0 because its Firefox build predates the accessibility crash reported in [Playwright #44135](https://github.com/microsoft/playwright/issues/44135). The same axe-core rules and assertions run on all three engines.

GitHub Actions runs the Python suite and all three Playwright engines on pushes and pull requests. Failed tests retain traces and screenshots. The maximum-size test records runtime and animation frames while the worker is calculating. It checks responsiveness and completion within a guard timeout. Results depend on the browser and hardware.

The browser suite includes viewport emulation, sampled keyboard interactions, and axe-core scans on desktop and mobile. These checks cover common failures. Physical-device and assistive-technology testing remain open. The Python comparison injects four identical scenarios, including a tie, so it checks displayed values independently of cross-runtime random streams.

### Browser parity

Run `python -m pytest -q` with Node.js 22+ available on your PATH to include the browser parity tests. They compare scores, winner shares, expected ranks, rank distributions, pairwise shares, and mean sampled scores against Python on identical draws. Separate checks cover sampling moments and compare the browser's three sponsorship runs with the published Python experiments within a four-percentage-point tolerance for rank and pairwise shares. Given a seed, the browser reruns its own sample stream deterministically. NumPy and JavaScript use different random generators.

## Install and run

Python 3.10+; NumPy is the only runtime dependency. No API keys or paid services required.

```bash
python -m pip install -e '.[dev]'
python -m pytest -q
ranklab examples/sponsors.json --draws 10000 --seed 42
python examples/run_experiment.py
```

## Python API

```python
from ranklab import evaluate

report = evaluate(
    [[0.95, 0.40, 0.80], [0.76, 0.82, 0.65]],
    [0.50, 0.25, 0.25],
    names=["A", "B"],
    draws=10000,
    concentration=30,
    noise=0.05,
    seed=42,
)
print(report["alternatives"])
```

Provide utilities on a fixed 0–1 scale where higher is better. Convert costs to utilities using meaningful external anchors before passing them in; do not normalize against the current candidate pool if you need candidate-set-independent scores.

## Method

1. Normalize nonnegative criterion weights to sum to one.
2. Score each alternative using weighted sum (sum of utility × weight), or anchored TOPSIS (distance to a fixed all-zero nadir divided by the sum of distances to the nadir and all-one ideal, using weighted Euclidean distances).
3. Sample preference weights from a Dirichlet distribution centered on the normalized weights. Each active criterion has shape equal to its normalized weight times concentration. Higher concentration reduces dispersion. Zero-weight criteria stay excluded.
4. Perturb each normalized utility with independent Gaussian noise and clip it to [0, 1]. The same sampled preference weights apply to all alternatives in a scenario.
5. Recompute ranking per scenario. Rank groups compare each score with the highest score in its group, using an absolute tolerance of 1e-12. The group splits its occupied rank positions evenly. Pairwise comparisons apply the same tolerance to each pair independently and award ties half a win.

The report contains nominal scores, rank shares, expected rank, pairwise win shares, and the total first-rank share of the nominal winner(s). All estimates are conditional on the specified sampling model. The report adds standard errors and pointwise 95% Hoeffding intervals for rank shares, nominal winner stability, and pairwise win shares. These describe sampling error under the chosen model. Use `uncertainty=False` in Python or `--no-uncertainty` in the CLI for the original schema. A tied baseline winner set can retain all first-place mass even when no single member consistently comes first.

## Controlled example

Four fictional sponsorship candidates, three criteria, 10,000 scenarios per setting, seed 42. The same scenario distribution is used for both methods. Both preference and utility uncertainty change across settings, so this is an illustration rather than an isolated causal comparison.

| Uncertainty setting | Concentration | Utility noise SD | Weighted sum: nominal winner share | Anchored TOPSIS: nominal winner share |
|---|---:|---:|---:|---:|
| Low | 300 | 0.01 | 93.5% | 93.9% |
| Moderate | 30 | 0.05 | 56.5% | 51.3% |
| High | 5 | 0.12 | 39.8% | 35.9% |

These are actual simulation outputs, not observations of real organizations. Reproduce them with `python examples/run_experiment.py`; raw results are in `examples/experiment_results.json`. A lower winner share reflects instability under the chosen scenario model, not necessarily a worse scoring method.

## Validation and performance

RankLab scores matched PyMCDM 1.4.0 and Scikit-Criteria 0.9 within `1e-14` after aligning their scales, anchors, and weights. PySensMCDA 2.0.0 reproduced rank shares exactly on 512 shared, untied draws. The unmodified TOPSIS calls chose a different winner on the same sponsorship matrix.

In a case with an exact solution, winner-share RMSE fell from 3.46 to 0.23 percentage points for Weighted Sum and from 3.62 to 0.20 for Anchored TOPSIS as draws increased from 128 to 32,768 across 12 seeds. In the largest utility-memory benchmark (48 alternatives, 24 criteria, 20,000 draws), the audited version used 559.3 MiB and took 5.469 seconds. The batched version with intervals used 41.4 MiB and took 2.163 seconds on the same setup.

See the [validation report](validation/README.md) for formulas, charts, library comparisons, isolated uncertainty studies, raw benchmark results, and reproduction commands. All cases are synthetic.

## Related work and scope

- [PyMCDM](https://pymcdm.readthedocs.io/) implements many multi-criteria decision methods.
- [Scikit-Criteria](https://scikit-criteria.quatrope.org/) provides decision analysis and rank reversal diagnostics.
- [PySensMCDA](https://pysensmcda.readthedocs.io/) already implements sensitivity and stochastic multicriteria acceptability analysis (SMAA).
- [ranx](https://github.com/AmenRa/ranx) focuses on ranking evaluation and fusion, especially information retrieval.

RankLab is a small educational and practical robustness workflow, not a novel ranking algorithm, a replacement for those libraries, or a validated research contribution. Its fixed-anchor scoring and scenario-based rank shares are established ideas. A next step is to compare numerical outputs against existing tools under matched assumptions.

## Limitations and next steps

- Independent, clipped Gaussian errors and Dirichlet weights are modeling assumptions. Clipping pulls utilities near 0 or 1 toward the interior in expectation. The Dirichlet uses one concentration for all criteria, with negative covariances imposed by the unit-sum constraint.
- Reported shares have Monte Carlo sampling error. For any rank or pairwise share, the standard error is at most `0.5 / sqrt(draws)`, about 0.5 percentage points at 10,000 independent draws.
- Python seeds must be nonnegative integers. The browser accepts 32-bit unsigned seeds. Simulations with multiple active criteria require each Dirichlet shape to be at least `1e-300`. Very small concentrations naturally produce weights near the simplex vertices.
- No learned ranking model, real labels, response predictions, or empirical validation yet.
- Pairwise diagnostics require O(draws × alternatives²) work and O(alternatives²) report space. Python batches utility scoring while retaining the sampled weight matrix. The browser streams scenarios and caps draws and matrix dimensions.
- Correlated weights and alternative bounded utility models were evaluated experimentally. Model calibration, public datasets, and real sponsorship outcome validation remain open.

## Development and provenance

The initial implementation, tests, experiment and documentation were generated with AI assistance. Local tests and the synthetic experiment were executed in the development environment. The web demo, its parity tests, and its documentation were also developed with AI assistance. The validation experiments, benchmarks, figures, tests, and accompanying documentation were developed with AI assistance. The preset cases and experimental outputs are synthetic simulations. Real-world validation, independent human review, and external replication are pending.
