"""Rank normalized criterion utilities; all utilities are higher-is-better.

No candidate-relative normalization: anchors must be supplied externally by
users, so adding an alternative cannot change existing alternatives' scores.
"""
import numpy as np


_UTILITY_BATCH_BYTES = 4 * 1024 * 1024


def _real_array(value):
    array = np.asarray(value)
    if np.iscomplexobj(array):
        raise ValueError("numeric inputs must be real")
    return np.asarray(array, dtype=float)


def _inputs(values, weights):
    x = _real_array(values)
    w = _real_array(weights)
    if x.ndim != 2 or min(x.shape) < 1:
        raise ValueError("values must be a nonempty alternatives-by-criteria matrix")
    if not np.isfinite(x).all() or np.any((x < 0) | (x > 1)):
        raise ValueError("utilities must be finite and in [0, 1]")
    if w.shape != (x.shape[1],) or not np.isfinite(w).all() or np.any(w < 0) or not np.any(w > 0):
        raise ValueError("weights must be finite, nonnegative, and have positive sum")
    active = w > 0
    w = w / w.max()
    w /= w.sum()
    if np.any(active & (w == 0)):
        raise ValueError("positive weights must remain representable after normalization")
    return x, w


def _scores(x, w, method):
    if method == "weighted_sum":
        return np.sum(x * w, axis=-1)
    if method == "anchored_topsis":
        # Fixed ideal and nadir in normalized utility space; sqrt weights
        # make squared distances linear in criterion importance.
        root = np.sqrt(w)
        d_good = np.hypot.reduce(root * (1 - x), axis=-1)
        d_bad = np.hypot.reduce(root * x, axis=-1)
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
    The seed must be a nonnegative integer.
    """
    x, w = _inputs(values, weights)
    rng, ws, sigma = _sample_weights(w, draws, concentration, noise, seed)
    return _sample_utilities(x, sigma, rng, draws), ws


def _sample_weights(w, draws, concentration, noise, seed):
    if isinstance(draws, bool) or not isinstance(draws, (int, np.integer)) or draws < 1:
        raise ValueError("draws must be a positive integer")
    concentration = _real_array(concentration)
    if concentration.ndim != 0 or not np.isfinite(concentration) or concentration <= 0:
        raise ValueError("concentration must be a finite positive scalar")
    if isinstance(seed, bool) or not isinstance(seed, (int, np.integer)) or seed < 0:
        raise ValueError("seed must be a nonnegative integer")
    sigma = _real_array(noise)
    if sigma.ndim > 1 or (sigma.ndim == 1 and sigma.shape != w.shape) or not np.isfinite(sigma).all() or np.any(sigma < 0):
        raise ValueError("noise must be a nonnegative scalar or per-criterion vector")
    rng = np.random.default_rng(seed)
    ws = np.zeros((draws, len(w)))
    active = w > 0
    if active.sum() == 1:
        ws[:, active] = 1.0
    else:
        alpha = concentration * w[active]
        if np.any(alpha < 1e-300):
            raise ValueError("Dirichlet parameters must be at least 1e-300")
        if alpha.max() < 1 or concentration > 1e300:
            # Derive Gamma(a) from Gamma(a + 1) * U**(1/a) for a < 1.
            # Normalize in log space so at least one relative draw equals one.
            small = alpha < 1
            logs = np.log(rng.standard_gamma(alpha + small, size=(draws, alpha.size)))
            logs[:, small] -= rng.standard_exponential((draws, small.sum())) / alpha[small]
            logs -= logs.max(axis=1, keepdims=True)
            with np.errstate(under="ignore"):
                np.exp(logs, out=logs)
            ws[:, active] = logs / logs.sum(axis=1, keepdims=True)
        else:
            ws[:, active] = rng.dirichlet(alpha, size=draws)
    return rng, ws, sigma


def _sample_utilities(x, sigma, rng, draws):
    xs = rng.normal(size=(draws, *x.shape))
    # Finite but very large SD can overflow before clipping to the utility bounds.
    with np.errstate(over="ignore"):
        xs *= sigma
        xs += x
    np.clip(xs, 0, 1, out=xs)
    return xs


def _rank_mass(scores, atol=1e-12):
    """Fractional allocation across tied positions; each row/column sums to 1."""
    n = len(scores)
    mass = np.zeros((n, n))
    order = np.argsort(-scores, kind="stable")
    if np.all(-np.diff(scores[order]) > atol):
        mass[order, np.arange(n)] = 1
        return mass
    i = 0
    while i < n:
        j = i + 1
        while j < n and abs(scores[order[j]] - scores[order[i]]) <= atol:
            j += 1
        mass[np.ix_(order[i:j], np.arange(i, j))] = 1.0 / (j - i)
        i = j
    return mass


def _mc_summary(mean, centered_squares, center, draws):
    mean = np.asarray(mean)
    if draws == 1:
        standard_error = np.full(mean.shape, None, dtype=object).tolist()
    else:
        # Shift by the first observation so constant fractional mass has zero variance.
        variance_of_mean = (centered_squares / draws - (mean - center) ** 2) / (draws - 1)
        standard_error = np.sqrt(np.maximum(0, variance_of_mean)).tolist()
    radius = np.sqrt(np.log(40) / (2 * draws))
    return {
        "standard_error": standard_error,
        "lower": np.clip(mean - radius, 0, 1).tolist(),
        "upper": np.clip(mean + radius, 0, 1).tolist(),
    }


def evaluate(values, weights, *, names=None, method="weighted_sum", draws=5000,
             concentration=30.0, noise=0.05, seed=0, uncertainty=True):
    """Return nominal and sampled rank diagnostics (JSON-serializable).

    Include Monte Carlo standard errors and pointwise 95% Hoeffding intervals
    by default. Set uncertainty=False for the original report schema.
    """
    x, w = _inputs(values, weights)
    if names is None:
        names = [f"alternative_{i + 1}" for i in range(len(x))]
    name_error = "names must be unique, nonempty strings, one per alternative"
    if isinstance(names, (str, bytes)):
        raise ValueError(name_error)
    try:
        names = list(names)
    except TypeError as exc:
        raise ValueError(name_error) from exc
    if len(names) != len(x) or any(not isinstance(n, str) or not n.strip() for n in names) or len(set(names)) != len(names):
        raise ValueError(name_error)
    nominal = _scores(x, w, method)
    rng, ws, sigma = _sample_weights(w, draws, concentration, noise, seed)
    mass = np.zeros((len(x), len(x)))
    pairwise = np.zeros((len(x), len(x)))
    score_sums = np.zeros(len(x))
    nominal_winners = np.flatnonzero(np.abs(nominal - nominal.max()) <= 1e-12)
    centers = None
    if uncertainty:
        rank_squares = np.zeros_like(mass)
        pair_squares = np.zeros_like(pairwise)
        winner_squares = 0.0
    # Draw all weights first to preserve the established seeded NumPy stream.
    batch = max(1, _UTILITY_BATCH_BYTES // x.nbytes)
    for start in range(0, draws, batch):
        stop = min(start + batch, draws)
        xs = _sample_utilities(x, sigma, rng, stop - start)
        scores = _scores(xs, ws[start:stop, None, :], method)
        score_sums += scores.sum(axis=0)
        for s in scores:
            ranks = _rank_mass(s)
            diff = s[:, None] - s[None, :]
            pairs = (diff > 1e-12) + 0.5 * (np.abs(diff) <= 1e-12)
            mass += ranks
            pairwise += pairs
            if uncertainty:
                winner_mass = ranks[nominal_winners, 0].sum()
                if centers is None:
                    centers = ranks, pairs, winner_mass
                rank_squares += (ranks - centers[0]) ** 2
                pair_squares += (pairs - centers[1]) ** 2
                winner_squares += (winner_mass - centers[2]) ** 2
    mass /= draws
    pairwise /= draws
    top = mass[:, 0]
    positions = np.arange(1, len(x) + 1)
    nominal_mass = float(top[nominal_winners].sum())
    report = {
        "method": method, "draws": int(draws), "seed": int(seed),
        "concentration": float(concentration), "noise": np.asarray(noise).tolist(),
        "names": names, "normalized_weights": w.tolist(),
        "nominal_winners": [names[i] for i in nominal_winners],
        "nominal_winner_mass": nominal_mass,
        "alternatives": [
            {"name": name, "nominal_score": float(nominal[i]),
             "top_rank_share": float(top[i]),
             "expected_rank": float(mass[i] @ positions),
             "rank_shares": mass[i].tolist(),
             "mean_sampled_score": float(score_sums[i] / draws)}
            for i, name in enumerate(names)
        ],
        "pairwise_win_share": pairwise.tolist(),
        "interpretation": "Shares are conditional on simulated assumptions, not real-world correctness probabilities. Ties split rank and pairwise mass.",
    }
    if uncertainty:
        report["mc_uncertainty"] = {
            "confidence_level": 0.95,
            "interval_method": "hoeffding",
            "rank_shares": _mc_summary(mass, rank_squares, centers[0], draws),
            "nominal_winner_mass": _mc_summary(nominal_mass, winner_squares, centers[2], draws),
            "pairwise_win_share": _mc_summary(pairwise, pair_squares, centers[1], draws),
        }
    return report
