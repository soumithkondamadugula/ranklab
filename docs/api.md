# Python API and CLI

Import these functions from `ranklab`. The distribution name used by pip is `ranklab-decision`.

## Input conventions

| Input | Contract |
|---|---|
| `values` | Nonempty array-like matrix of shape `(alternatives, criteria)` containing finite utilities in [0, 1]. Higher is better. |
| `weights` | One finite, nonnegative value per criterion. At least one must be positive. RankLab normalizes the weights. Positive weights must remain representable after normalization. |
| `method` | `"weighted_sum"` or `"anchored_topsis"`. |
| `draws` | Positive integer. |
| `concentration` | Finite positive scalar. Larger values make sampled weights less dispersed. When several criteria are active, each Dirichlet shape must be at least `1e-300`. |
| `noise` | Finite nonnegative standard deviation. Pass a scalar or a vector with one entry per criterion. |
| `seed` | Nonnegative integer. Browser seeds are unsigned 32-bit integers. |
| `names` | Optional sequence of unique, nonblank strings, one per alternative. Defaults to `alternative_1`, `alternative_2`, and so on. |

## Functions

```python
score(values, weights, method="weighted_sum")

sample_scenarios(values, weights, *, draws=5000, concentration=30.0,
                 noise=0.05, seed=0)

evaluate(values, weights, *, names=None, method="weighted_sum", draws=5000,
         concentration=30.0, noise=0.05, seed=0, uncertainty=True)
```

- `score` returns a NumPy array of nominal scores in input order. The array retains equal scores.
- `sample_scenarios` returns `(utilities, weights)` as NumPy arrays of shapes `(draws, alternatives, criteria)` and `(draws, criteria)`. It materializes both arrays, which is useful for passing the same draws to another implementation.
- `evaluate` returns a JSON-serializable report. It batches utility scoring and includes Monte Carlo uncertainty by default. Set `uncertainty=False` to omit `mc_uncertainty`.

```python
from ranklab import evaluate

report = evaluate(
    [[0.95, 0.40, 0.80], [0.76, 0.82, 0.65]],
    [0.50, 0.25, 0.25],
    names=["A", "B"],
    draws=10000,
    seed=42,
)
print(report["nominal_winners"], report["nominal_winner_mass"])
```

## Reading a report

| Field | Meaning |
|---|---|
| `method`, `draws`, `seed`, `concentration`, `noise`, `names`, `normalized_weights` | Scoring and simulation settings. |
| `nominal_winners`, `nominal_winner_mass` | Best-scoring alternatives on the original inputs and their combined simulated first-rank share. |
| `alternatives` | One record per input alternative with `name`, `nominal_score`, `top_rank_share`, `expected_rank`, `rank_shares`, and `mean_sampled_score`. Position 0 of `rank_shares` represents first place. |
| `pairwise_win_share` | Entry `[i][j]` is the share for alternative `i` over `j`, with half credit for ties. The diagonal is 0.5. |
| `mc_uncertainty` | Optional `rank_shares`, `nominal_winner_mass`, and `pairwise_win_share` entries with `standard_error`, `lower`, and `upper`. Rank matrices use input alternatives as rows and ascending rank positions as columns. Pairwise matrices use input order on both axes. Winner mass is scalar. The level is 0.95, the method is `hoeffding`, and one-draw standard errors are `None` in Python or `null` in JSON. |
| `interpretation` | Reminder that shares are conditional on the specified simulation model. |

See the [methodology guide](methodology.md) for formulas, tie handling, and scope of interpretation.

## Command line

The CLI takes a JSON object with `values`, `weights`, and optional `names`. The `criteria` key is optional metadata that the CLI copies into the output. See the [sponsorship dataset](../examples/sponsors.json).

```sh
ranklab examples/sponsors.json --method anchored_topsis --draws 10000 --seed 42
ranklab examples/sponsors.json --no-uncertainty --out report.json
ranklab --help
```

Use `--concentration` and `--noise` to change the sampling settings. The CLI takes one scalar noise value. Use the Python API to provide per-criterion noise. Without `--out`, the CLI prints the report to standard output.
