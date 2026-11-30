# RankLab

**How stable is a ranking when the assumptions behind it change?**

RankLab is an experimental Python toolkit for decision ranking under uncertain preferences and criterion values. It compares weighted-sum scoring with a fixed-anchor TOPSIS-style method, then estimates how frequently each alternative occupies each rank under explicitly modeled uncertainty.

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
3. Sample preference weights from a Dirichlet distribution centered on the normalized weights. Concentration controls dispersion. Zero-weight criteria stay excluded.
4. Perturb each normalized utility with independent Gaussian noise and clip it to [0, 1]. The same sampled preference weights apply to all alternatives in a scenario.
5. Recompute ranking per scenario. Exact or near-equal scores (absolute tolerance 1e-12) share rank mass across the occupied positions; pairwise ties count as half wins.

The report contains nominal scores, rank shares, expected rank, pairwise win shares, and the total first-rank share of the nominal winner(s). All estimates are conditional on the specified sampling model. They are not probabilities that a decision is objectively correct or that a sponsor will respond.

## Controlled example

Four fictional sponsorship candidates, three criteria, 10,000 scenarios per setting, seed 42. The same scenario distribution is used for both methods. Both preference and utility uncertainty change across settings, so this is an illustration rather than an isolated causal comparison.

| Uncertainty setting | Concentration | Utility noise SD | Weighted sum: nominal winner share | Anchored TOPSIS: nominal winner share |
|---|---:|---:|---:|---:|
| Low | 300 | 0.01 | 93.5% | 93.9% |
| Moderate | 30 | 0.05 | 56.5% | 51.3% |
| High | 5 | 0.12 | 39.8% | 35.9% |

These are actual simulation outputs, not observations of real organizations. Reproduce them with `python examples/run_experiment.py`; raw results are in `examples/experiment_results.json`. A lower winner share reflects instability under the chosen scenario model, not necessarily a worse scoring method.

## Related work and scope

- [PyMCDM](https://pymcdm.readthedocs.io/) implements many multi-criteria decision methods.
- [Scikit-Criteria](https://scikit-criteria.quatrope.org/) provides decision analysis and rank reversal diagnostics.
- [PySensMCDA](https://pysensmcda.readthedocs.io/) already implements sensitivity and stochastic multicriteria acceptability analysis (SMAA).
- [ranx](https://github.com/AmenRa/ranx) focuses on ranking evaluation and fusion, especially information retrieval.

RankLab is a small educational and practical robustness workflow, not a novel ranking algorithm, a replacement for those libraries, or a validated research contribution. Its fixed-anchor scoring and scenario-based rank shares are established ideas. A next step is to compare numerical outputs against existing tools under matched assumptions.

## Limitations and next steps

- Independent, clipped Gaussian errors and Dirichlet weights are modeling assumptions; calibrate them against real observations before operational use.
- No learned ranking model, real labels, response predictions, or empirical validation yet.
- Reports require O(draws × alternatives²) work for rank and pairwise diagnostics; intended for small candidate sets.
- Planned: interactive visualization, correlated uncertainty, public datasets, comparison against established libraries, and a real sponsorship prioritization experiment.

## Development and provenance

The initial implementation, tests, experiment and documentation were generated with AI assistance. Local tests and the synthetic experiment were executed in the development environment. Independent human review and external replication are pending.
