"""Reproduce synthetic sensitivity, convergence and model comparisons."""
import argparse
import json
from math import erf, exp, pi, sqrt
from pathlib import Path
import platform

import numpy as np

from ranklab import evaluate, score
from ranklab.core import _scores

HERE = Path(__file__).resolve().parent
METHODS = ("weighted_sum", "anchored_topsis")
UTILITY_MODELS = ("clipped Gaussian", "truncated Gaussian", "mean-preserving beta")


def convergence(config):
    case = config["convergence"]
    values = case["utilities"]
    boundary = values[1][0]
    if (values != [[1, 0], [boundary, boundary]] or not 0.5 < boundary < 1
            or case["weights"] != [0.5, 0.5] or case["concentration"] != 4):
        raise ValueError("closed-form convergence case requires Beta(2, 2) and utilities [[1, 0], [u, u]] with 0.5 < u < 1")
    thresholds = (boundary, boundary**2 / (boundary**2 + (1 - boundary)**2))
    results = {}
    for method, threshold in zip(METHODS, thresholds):
        # With a Beta(2, 2) first weight, P(W < t) = 3t² - 2t³.
        truth = 3 * threshold**2 - 2 * threshold**3
        rows = []
        for n in case["draws"]:
            runs = []
            for seed in case["seeds"]:
                report = evaluate(case["utilities"], case["weights"], method=method, draws=n,
                                  seed=seed, concentration=case["concentration"], noise=0)
                runs.append({
                    "seed": seed,
                    "estimate": report["nominal_winner_mass"],
                    **report["mc_uncertainty"]["nominal_winner_mass"],
                })
            errors = np.asarray([r["estimate"] - truth for r in runs])
            rows.append({
                "draws": n, "runs": runs, "rmse": float(np.sqrt(np.mean(errors**2))),
                "empirical_sd": float(np.std(errors, ddof=1)),
                "mean_reported_se": float(np.mean([r["standard_error"] for r in runs])),
                "covering_intervals": sum(r["lower"] <= truth <= r["upper"] for r in runs),
            })
        results[method] = {"exact_stability": truth, "by_draw_count": rows}
    return results


def sample_utilities(model, means, sigma, draws, rng):
    means = np.asarray(means)
    shape = (draws, *means.shape)
    if model == "clipped Gaussian":
        return np.clip(rng.normal(means, sigma, size=shape), 0, 1)
    if model == "truncated Gaussian":
        # Conditional on staying in [0, 1]. Used here at the configured moderate SD.
        samples = rng.normal(means, sigma, size=shape)
        locations = np.broadcast_to(means, shape)
        reject = (samples < 0) | (samples > 1)
        while reject.any():
            samples[reject] = rng.normal(locations[reject], sigma)
            reject = (samples < 0) | (samples > 1)
        return samples
    if model == "mean-preserving beta":
        # One precision matches the *unbounded* Gaussian SD at mean 0.5.
        # Varying SD and degenerate endpoints follow from preserving the mean.
        precision = 0.25 / sigma**2 - 1
        interior = (means > 0) & (means < 1)
        samples = np.broadcast_to(means, shape).copy()
        samples[:, interior] = rng.beta(precision * means[interior],
                                       precision * (1 - means[interior]),
                                       size=(draws, int(interior.sum())))
        return samples
    raise ValueError(f"unknown utility model {model!r}")


def clipped_mean(mu, sigma):
    a, b = -mu / sigma, (1 - mu) / sigma
    cdf = lambda z: (1 + erf(z / sqrt(2))) / 2
    pdf = lambda z: exp(-z*z/2) / sqrt(2*pi)
    return mu * (cdf(b) - cdf(a)) + sigma * (pdf(a) - pdf(b)) + 1 - cdf(b)


def preference_samples(weights, direction, draws, seed):
    rng = np.random.default_rng(seed)
    variance_trace = direction @ direction
    # Uniform shared factor with Var = 1. Match total weight variance under Dirichlet.
    concentration = (1 - weights @ weights) / variance_trace - 1
    samples = {
        "trace-matched Dirichlet": rng.dirichlet(weights * concentration, size=draws),
        "bounded shared factor": weights + rng.uniform(-sqrt(3), sqrt(3), size=(draws, 1)) * direction,
    }
    return concentration, samples


def stability(values, weights, xs, ws):
    result = {}
    for method in METHODS:
        nominal = score(values, weights, method)
        winners = nominal.max() - nominal <= 1e-12
        scores = _scores(xs, ws[:, None, :], method)
        top = scores.max(axis=1, keepdims=True) - scores <= 1e-12
        shares = top / top.sum(axis=1, keepdims=True)
        observed = shares[:, winners].sum(axis=1)
        result[method] = {
            "nominal_winner_indices": np.flatnonzero(winners).tolist(),
            "winner_stability": float(observed.mean()),
            "winner_stability_se": float(observed.std(ddof=1) / sqrt(len(xs))),
            "top_rank_shares": shares.mean(axis=0).tolist(),
        }
    return result


def sensitivity(config, sponsors, weights):
    opts = config["sensitivity"]
    seed, draws = config["seed"], config["model_draws"]
    rng = np.random.default_rng(seed)
    extras = rng.uniform(0.35, 0.9, size=(max(opts["number_of_alternatives"]) - len(sponsors), sponsors.shape[1]))
    nested = np.vstack((sponsors, extras))
    cases = [("sponsors", sponsors, weights),
             ("near ties", np.asarray(opts["near_tied_utilities"]), weights),
             ("dominant alternative", np.asarray(opts["dominant_utilities"]), weights),
             ("equal weights", sponsors, np.asarray(opts["balanced_weights"])),
             ("capacity focused", sponsors, np.asarray(opts["capacity_focused_weights"]))]
    cases += [(f"{n} alternatives", nested[:n], weights) for n in opts["number_of_alternatives"] if n != len(sponsors)]
    rows = []
    for label, values, importance in cases:
        for concentration in opts["preference_concentrations"]:
            ws = np.random.default_rng(seed).dirichlet(importance * concentration, size=draws)
            xs = np.broadcast_to(values, (draws, *values.shape))
            rows.append({
                "case": label, "channel": "preference", "concentration": concentration, "noise": 0,
                "utilities": values.tolist(), "weights": importance.tolist(),
                "methods": stability(values, importance, xs, ws),
            })
        for noise in opts["noise_scales"]:
            xs = sample_utilities("clipped Gaussian", values, noise, draws, np.random.default_rng(seed))
            ws = np.broadcast_to(importance, (draws, len(importance)))
            rows.append({
                "case": label, "channel": "measurement", "concentration": None, "noise": noise,
                "utilities": values.tolist(), "weights": importance.tolist(),
                "methods": stability(values, importance, xs, ws),
            })
    return rows


def uncertainty_models(config, sponsors, weights):
    opts = config["models"]
    seed, draws, sigma = config["seed"], config["model_draws"], opts["gaussian_noise"]
    grid = np.asarray(opts["endpoint_grid"])
    endpoint_rows, ranking_rows = [], []
    gaussian_mean = np.asarray([clipped_mean(value, sigma) for value in grid])
    for model in UTILITY_MODELS:
        samples = sample_utilities(model, grid, sigma, config["endpoint_draws"], np.random.default_rng(seed))
        endpoint_rows.append({
            "model": model, "bias": (samples.mean(axis=0) - grid).tolist(),
            "theoretical_bias": ((gaussian_mean - grid).tolist() if model == "clipped Gaussian"
                                 else [0.0] * len(grid) if model == "mean-preserving beta" else None),
            "sd": samples.std(axis=0, ddof=1).tolist(),
            "endpoint_mass": ((samples == 0) | (samples == 1)).mean(axis=0).tolist(),
        })
        for label, values in (("sponsors", sponsors),
                              ("endpoint-heavy matrix", np.asarray(opts["endpoint_heavy_utilities"]))):
            xs = sample_utilities(model, values, sigma, draws, np.random.default_rng(seed))
            ws = np.broadcast_to(weights, (draws, len(weights)))
            ranking_rows.append({"model": model, "case": label,
                                 "methods": stability(values, weights, xs, ws)})
    concentration, samples = preference_samples(weights, np.asarray(opts["preference_loading"]), draws, seed)
    prefer_rows = []
    for label, ws in samples.items():
        xs = np.broadcast_to(sponsors, (draws, *sponsors.shape))
        prefer_rows.append({
            "model": label, "weight_means": ws.mean(axis=0).tolist(),
            "covariance": np.cov(ws, rowvar=False).tolist(),
            "correlation": np.corrcoef(ws, rowvar=False).tolist(),
            "methods": stability(sponsors, weights, xs, ws),
        })
    return {"nominal_utilities": grid.tolist(), "endpoint": endpoint_rows,
            "measurement_rankings": ranking_rows, "matched_dirichlet_concentration": float(concentration),
            "preference_rankings": prefer_rows}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=HERE / "config.json")
    parser.add_argument("--output", type=Path, default=HERE / "experiment-results.json")
    args = parser.parse_args()
    config = json.loads(args.config.read_text())
    sponsors = json.loads((HERE.parent / "examples" / "sponsors.json").read_text())
    values, weights = np.asarray(sponsors["values"]), np.asarray(sponsors["weights"])
    results = {
        "python": platform.python_version(), "numpy": np.__version__,
        "platform": platform.platform(),
        "config": config, "sponsors": sponsors,
        "convergence": convergence(config),
        "sensitivity": sensitivity(config, values, weights),
        "uncertainty_models": uncertainty_models(config, values, weights),
    }
    args.output.write_text(json.dumps(results, indent=2) + "\n")


if __name__ == "__main__":
    main()
