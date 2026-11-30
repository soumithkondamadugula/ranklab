"""Rank normalized criterion utilities; all utilities are higher-is-better.

No candidate-relative normalization: anchors must be supplied externally by
users, so adding an alternative cannot change existing alternatives' scores.
"""
import numpy as np


def _inputs(values, weights):
    x = np.asarray(values, dtype=float)
    w = np.asarray(weights, dtype=float)
    if x.ndim != 2 or min(x.shape) < 1:
        raise ValueError("values must be a nonempty alternatives-by-criteria matrix")
    if not np.isfinite(x).all() or np.any((x < 0) | (x > 1)):
        raise ValueError("utilities must be finite and in [0, 1]")
    if w.shape != (x.shape[1],) or not np.isfinite(w).all() or np.any(w < 0) or not np.any(w > 0):
        raise ValueError("weights must be finite, nonnegative, and have positive sum")
    w = w / w.max()
    return x, w / w.sum()


def _scores(x, w, method):
    if method == "weighted_sum":
        return np.sum(x * w, axis=-1)
    if method == "anchored_topsis":
        # Fixed ideal and nadir in normalized utility space; sqrt weights
        # make squared distances linear in criterion importance.
        d_good = np.sqrt(np.sum(w * (1 - x) ** 2, axis=-1))
        d_bad = np.sqrt(np.sum(w * x ** 2, axis=-1))
        return d_bad / (d_good + d_bad)
    raise ValueError("method must be weighted_sum or anchored_topsis")


def score(values, weights, method="weighted_sum"):
    """Return one score per alternative; no implicit tie-breaking."""
    return _scores(*_inputs(values, weights), method)


def sample_scenarios(values, weights, *, draws=5000, concentration=30.0,
                     noise=0.05, seed=0):
    """Draw Dirichlet weights and clipped Gaussian utility perturbations.

    Higher concentration means less weight uncertainty; zero-weight criteria
    remain excluded. Independent noise is a modeling assumption, not a fit.
    """
    x, w = _inputs(values, weights)
    if isinstance(draws, bool) or not isinstance(draws, (int, np.integer)) or draws < 1:
        raise ValueError("draws must be a positive integer")
    if not np.isfinite(concentration) or concentration <= 0:
        raise ValueError("concentration must be finite and positive")
    sigma = np.asarray(noise, dtype=float)
    if sigma.ndim > 1 or (sigma.ndim == 1 and sigma.shape != w.shape) or not np.isfinite(sigma).all() or np.any(sigma < 0):
        raise ValueError("noise must be a nonnegative scalar or per-criterion vector")
    rng = np.random.default_rng(seed)
    ws = np.zeros((draws, len(w)))
    active = w > 0
    if active.sum() == 1:
        ws[:, active] = 1.0
    else:
        alpha = concentration * w[active]
        if not np.isfinite(alpha).all() or np.any(alpha <= 0):
            raise ValueError("Dirichlet parameters must be finite and positive")
        ws[:, active] = rng.dirichlet(alpha, size=draws)
    xs = np.clip(x + rng.normal(size=(draws, *x.shape)) * sigma, 0, 1)
    return xs, ws


def _rank_mass(scores, atol=1e-12):
    """Fractional allocation across tied positions; each row/column sums to 1."""
    n = len(scores)
    mass = np.zeros((n, n))
    order = np.argsort(-scores, kind="stable")
    i = 0
    while i < n:
        j = i + 1
        while j < n and abs(scores[order[j]] - scores[order[i]]) <= atol:
            j += 1
        mass[np.ix_(order[i:j], np.arange(i, j))] = 1.0 / (j - i)
        i = j
    return mass


def evaluate(values, weights, *, names=None, method="weighted_sum", draws=5000,
             concentration=30.0, noise=0.05, seed=0):
    """Return nominal and sampled rank diagnostics (JSON-serializable)."""
    x, w = _inputs(values, weights)
    if names is None:
        names = [f"alternative_{i + 1}" for i in range(len(x))]
    names = list(names)
    if len(names) != len(x) or any(not isinstance(n, str) or not n for n in names) or len(set(names)) != len(names):
        raise ValueError("names must be unique, nonempty strings, one per alternative")
    nominal = _scores(x, w, method)
    xs, ws = sample_scenarios(x, w, draws=draws, concentration=concentration, noise=noise, seed=seed)
    sampled = _scores(xs, ws[:, None, :], method)
    mass = np.zeros((len(x), len(x)))
    pairwise = np.zeros((len(x), len(x)))
    for s in sampled:
        mass += _rank_mass(s)
        diff = s[:, None] - s[None, :]
        pairwise += (diff > 1e-12) + 0.5 * (np.abs(diff) <= 1e-12)
    mass /= draws
    pairwise /= draws
    nominal_winners = np.flatnonzero(np.abs(nominal - nominal.max()) <= 1e-12)
    top = mass[:, 0]
    nominal_mass = float(top[nominal_winners].sum())
    # Conservative ambiguity signal: no stable unique winner if nominal tie.
    return {
        "method": method, "draws": int(draws), "seed": int(seed),
        "concentration": float(concentration), "noise": np.asarray(noise).tolist(),
        "names": names, "normalized_weights": w.tolist(),
        "nominal_winners": [names[i] for i in nominal_winners],
        "nominal_winner_mass": nominal_mass,
        "alternatives": [
            {"name": name, "nominal_score": float(nominal[i]),
             "top_rank_share": float(top[i]),
             "expected_rank": float(mass[i] @ np.arange(1, len(x) + 1)),
             "rank_shares": mass[i].tolist(),
             "mean_sampled_score": float(sampled[:, i].mean())}
            for i, name in enumerate(names)
        ],
        "pairwise_win_share": pairwise.tolist(),
        "interpretation": "Shares are conditional on simulated assumptions, not real-world correctness probabilities. Ties split rank and pairwise mass.",
    }
