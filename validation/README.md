# RankLab validation

These experiments use synthetic utility matrices and specified uncertainty models. They test implementation agreement, simulation error, and sensitivity to assumptions. Empirical performance on actual decisions still needs evaluation.

## Independent references

PyMCDM 1.4.0 and Scikit-Criteria 0.9 matched both RankLab score vectors on the four sponsorship alternatives to within `1e-14`. PySensMCDA 2.0.0 returned exactly the same rank-frequency matrices for both methods on 512 identical untied draws. [Executed comparisons and versions](library-results.json)

| Comparison | Matching conditions | Limit of the comparison |
|---|---|---|
| Weighted Sum | All criteria are benefits and utilities share fixed scales. Supply unit-sum weights. Disable column normalization in PyMCDM WSM and pass the utility matrix directly to Scikit-Criteria. | PyMCDM’s default sum normalization changes the units and relative importance before scoring. |
| Anchored TOPSIS | Append all-zero and all-one rows to fix the nadir and ideal, bypass column normalization, and scale each coordinate by `sqrt(w)`. For PyMCDM, normalize those square roots by their sum, which cancels in the distance ratio. Compare scores for the original rows only. | Conventional TOPSIS uses extrema from the current alternatives, commonly after normalization. Multiplying coordinates by `w` applies `w²` inside squared Euclidean distance. Both unmodified reference calls preferred the education company in this case. Anchored TOPSIS preferred the local technology firm. |
| PySensMCDA rank acceptability | Supply the exact same sampled matrices and weights and independently score the scenarios using PyMCDM or Scikit-Criteria. Explicitly check that no score gaps are within RankLab’s tie tolerance. | The reference gives ties the best occupied rank, while RankLab splits mass across occupied ranks. The default reference draws and PySensMCDA’s range-based ranking stability coefficient measure different quantities. |

The hand-calculated test case uses `A = (1, 0)`, `B = (0.69, 0.69)`, and weights `(0.7, 0.3)`. Weighted Sum gives 0.70 and 0.69. Anchored TOPSIS gives `sqrt(7)/(sqrt(7)+sqrt(3))` and 0.69, reversing the order. The tests cover monotonicity, weight rescaling, criterion reordering, zero-weight criteria, duplicate alternatives, exact and near ties, extreme uncertainty, and seeded reproducibility.

Reference documentation

- [PyMCDM methods and normalization hooks](https://pymcdm.readthedocs.io/en/master/pymcdm.methods.html)
- [Scikit-Criteria Weighted Sum](https://scikit-criteria.quatrope.org/en/latest/api/agg/simple.html) and [TOPSIS](https://scikit-criteria.quatrope.org/en/latest/api/agg/topsis.html)
- [PySensMCDA simulation and rank-acceptability tie convention](https://pysensmcda.readthedocs.io/en/latest/pysensmcda.smaa.html)

## Monte Carlo error

Each draw contributes a value in [0, 1] to each reported share. A three-way rank tie contributes 1/3 to each occupied position. A pairwise tie contributes 1/2. For the nominal winner set, RankLab sums the first-rank contributions of its members **within each draw** so their covariance is included. For each metric with at least two draws, the estimated SE is the sample standard deviation of the per-draw contributions divided by `sqrt(draws)`. With one draw the SE is unavailable.

The pointwise 95% interval intersects `[mean − r, mean + r]` with `[0, 1]`, where `r = sqrt(log(40)/(2 × draws))`. This is a conservative two-sided Hoeffding bound for independent bounded draws. It applies to fractional outcomes and remains nonzero in width when the observed SE is zero. Coverage is per reported entry and does not apply simultaneously to the full matrix. These intervals quantify uncertainty from finite simulation effort under a chosen model. They provide no estimate of uncertainty in real-world outcomes or model selection. [Hoeffding reference](https://www.stat.cmu.edu/~jiashun/Teaching/F08STAT756/Lectures/Note4.pdf)

![Log-log convergence for both methods, showing empirical RMSE and estimated SE across draw counts](figures/monte-carlo-convergence.svg)

The closed-form case has alternatives `(1, 0)` and `(0.6, 0.6)`, fixed utilities, nominal weights `(0.5, 0.5)`, and concentration 4. The first weight has a Beta(2, 2) distribution. The second alternative wins whenever that weight lies below 0.6 for Weighted Sum and below `0.6²/(0.6²+0.4²)` for Anchored TOPSIS. The CDF `3t² − 2t³` gives exact stability of **64.80%** and **77.42%**. From 128 to 32,768 draws, across 12 seeds per size, RMSE fell from **3.46 to 0.23 pp** and **3.62 to 0.20 pp**, respectively. All 120 conservative intervals covered the true value. This is a small set of checks on one analytic fixture. It does not show tight 95% calibration across problems.

## Sensitivity and uncertainty models

The sensitivity grid holds utility values fixed when varying preference concentration, and holds weights fixed when varying measurement noise. Each configuration uses 20,000 draws. Selected winner-set shares at concentration 30 and measurement SD 0.05 follow. Each cell lists Weighted Sum and Anchored TOPSIS, respectively.

| Synthetic case | Preference only | Measurement only |
|---|---:|---:|
| Four sponsorship alternatives | 71.48% / 64.93% | 62.06% / 61.52% |
| Near ties | 100.00% / 50.87% | 55.58% / 27.73% |
| Dominant alternative | 100.00% / 100.00% | 100.00% / 100.00% |
| Sponsorship with equal weights | 44.32% / 88.48% | 56.66% / 86.33% |
| Sponsorship with capacity-focused weights | 74.05% / 56.83% | 79.13% / 56.15% |
| Sponsorship expanded to eight alternatives | 57.19% / 96.36% | 46.64% / 66.00% |
| Sponsorship expanded to 16 alternatives | 79.33% / 92.45% | 52.63% / 56.76% |

In the near-tie fixture, two alternatives share the Weighted Sum baseline lead. A 100% set share can therefore conceal substantial uncertainty about which member leads. Adding alternatives can change the nominal winner, so shares across different pool sizes need not move monotonically. Rankings are also sensitive to the geometry of the utility matrix. Neither method ranked as uniformly more stable.

![Measured endpoint bias by distribution and sponsorship winner stability with preferences held fixed](figures/bounded-uncertainty.svg)

For `Y = clip(u + σZ, 0, 1)` with standard normal `Z`, let `a = −u/σ`, `b = (1−u)/σ`. The exact mean is `u[Φ(b)−Φ(a)] + σ[φ(a)−φ(b)] + 1−Φ(b)`. At nominal utility zero and SD 0.12, this gives a mean of **0.04787**. Across 100,000 draws, the observed mean was **0.04761**, with **50.09%** exactly zero. At nominal 0.05, observed mean bias was **+0.02671** utility units. Bias reverses sign at the upper boundary.

- **Truncated Gaussian** conditions the same proposal on staying inside [0, 1]. It avoids boundary atoms but rejects the out-of-range half of proposals at an endpoint, producing a larger observed inward shift of **+0.09547** at zero.
- **Mean-preserving beta** uses shapes `uκ` and `(1−u)κ` for interior means. Precision `κ = 0.25/σ²−1` matches SD at the midpoint only. Variance shrinks near the boundaries. Preserving an exact bounded mean at 0 or 1 requires a point mass there. The three utility models moved sponsorship Weighted Sum winner stability from **33.51% to 47.12%** under fixed weights. Their variances and support differ, so this spread cannot be attributed to bias alone.
- **Correlated preferences** use a bounded shared factor `w + dZ` with `Z` uniform on `[−√3, √3]` and zero-sum loading `d = (0.08, 0.04, −0.12)`. This preserves the nominal mean and stays on the simplex for this case. A Dirichlet comparison matches its total weight variance through concentration `(1−sum(w²))/sum(d²)−1`. The first two weights have empirical correlation **+1.00** under the one-factor model and **−0.58** under Dirichlet. Winner stability moved from **70.42% to 74.09%** for Weighted Sum and **62.69% to 56.53%** for Anchored TOPSIS. Matching total variance leaves variance allocation and covariance different. The shared-factor model is deliberately rank-one, which makes it inappropriate for independent movement along several preference directions.

Alternative utility and preference samplers are research fixtures. The production models still need calibration data. A multi-factor simplex model or logistic-normal distribution can express richer covariance, but the latter needs a mean-calibration step because normalizing exponentiated log weights shifts the mean. An elicitation protocol would need to establish whether exact endpoint utilities are certainties, how utility variance changes across the scale, and which criteria may move together.

## Performance

![Median runtime and peak resident memory across synthetic workloads on logarithmic scales](figures/performance.svg)

Linux x86-64, AMD EPYC 9V74, Python 3.12.14, NumPy 2.3.5, and one OpenBLAS thread. Each value is the median of three fresh Python processes. Time measures the Anchored TOPSIS call, including simulation and report assembly. Peak MiB is Linux process high-water RSS, including the interpreter. All modes use the same generated utilities, weight vector, concentration 30, noise 0.05, and seed 217. Each replay had the same winner share. Timings depend on the host and workload.

| Alternatives × criteria | Draws | Baseline seconds / MiB | Batched, same report | Batched, with intervals |
|---|---:|---:|---:|---:|
| 8 × 4 | 2,000 | 0.088 / 26.2 | 0.041 / 26.2 | 0.048 / 26.2 |
| 8 × 4 | 20,000 | 0.830 / 40.6 | 0.323 / 37.8 | 0.405 / 37.8 |
| 8 × 24 | 20,000 | 1.174 / 119.9 | 0.592 / 41.6 | 0.657 / 41.6 |
| 24 × 24 | 20,000 | 2.868 / 295.6 | 1.146 / 41.3 | 1.283 / 41.3 |
| 48 × 24 | 20,000 | 5.469 / 559.3 | 2.000 / 41.2 | 2.163 / 41.4 |
| 96 × 4 | 2,000 | 0.866 / 42.4 | 0.133 / 36.9 | 0.185 / 37.0 |

The audit baseline’s 48-alternative profile spent 0.422 of 0.525 seconds in rank allocation, including 48,000 calls to `np.ix_` over 1,000 draws. An untied ranking now fills all rank positions in one indexed assignment. The fallback preserves the original grouped tie semantics. The profiler command uses the same harness and adds instrumentation overhead.

Python `evaluate` scores utilities in blocks sized for a 4 MiB utility buffer, or one full matrix if larger. It retains all sampled weights because the established NumPy stream generates every weight before the utilities. Peak working space therefore includes O(draws × criteria), the block and scoring temporaries, and dense O(alternatives²) diagnostics. The public `sample_scenarios` function still returns complete arrays. Batch-size regression tests verify rank, tie, pairwise and winner diagnostics across different batch boundaries. Mean sampled scores can differ at the last few floating-point bits because the reduction groups change.

Pairwise comparisons use O(draws × alternatives²) work. In the isolated dense update for 1,500 draws, doubling alternatives from 192 to 384 increased median runtime from **0.189 to 0.793 seconds**. Dense output alone is quadratic in the number of alternatives, and the interval mode also tracks second moments. Streaming lowers utility memory but does not change those requirements. This benchmark primarily exercises continuous untied scores. Tie-heavy workloads can benefit less from the untied fast path.

## Reproduction

Use Python 3.12 and NumPy 2.3.5 to reproduce the recorded data and timing environment. Node 22 enables browser parity in the tests. Optional plotting was run with Matplotlib 3.10.8.

```bash
python -m pip install -e '.[dev]' numpy==2.3.5
python -m pytest -q
python examples/run_experiment.py
python validation/experiments.py
python -m pip install matplotlib==3.10.8
python validation/plot_results.py
```

Library comparisons use a separate optional environment. The validator prints expected dominance warnings for deliberately appended TOPSIS anchor rows.

```bash
python -m venv /tmp/ranklab-references
/tmp/ranklab-references/bin/pip install -e . numpy==2.3.5 scipy==1.17.1 pandas==2.3.3 matplotlib==3.8.4 pymcdm==1.4.0 scikit-criteria==0.9 pysensmcda==2.0.0
/tmp/ranklab-references/bin/python validation/compare_libraries.py
```

Reproduce the three benchmark modes against the tested revisions. Run them sequentially to limit contention.

```bash
git worktree add --detach ../ranklab-baseline 6b59797
git worktree add --detach ../ranklab-batched 49f1b54
git worktree add --detach ../ranklab-intervals 94897b0
python validation/benchmark.py --checkout ../ranklab-baseline --output validation/benchmark-before.json
python validation/benchmark.py --checkout ../ranklab-batched --output validation/benchmark-after.json
python validation/benchmark.py --checkout ../ranklab-intervals --uncertainty --output validation/benchmark-with-intervals.json
python validation/benchmark.py --checkout ../ranklab-intervals --pairwise-only --output validation/benchmark-pairwise.json
PYTHONPATH=../ranklab-baseline/src OPENBLAS_NUM_THREADS=1 python -m cProfile -o /tmp/ranklab-before.prof validation/benchmark.py --one 48 24 1000
```

The experiment configuration, per-seed estimates, model sensitivity records, runtime repetitions, and figure source are included here. The simulation code, experimental protocols, tests, and figures were developed with AI assistance. Results come from executed code and synthetic inputs. Independent human review remains pending.
