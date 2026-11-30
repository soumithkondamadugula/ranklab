"""Compare released libraries on matched inputs. See validation/README.md."""
import argparse
from importlib.metadata import version
import json
from pathlib import Path
import platform

import numpy as np
from pymcdm.methods import TOPSIS, WSM
from pysensmcda.smaa.simulate import simulate
from skcriteria.agg.simple import wsm
from skcriteria.agg.topsis import topsis

from ranklab import evaluate, sample_scenarios, score

ROOT = Path(__file__).resolve().parents[1]
METHODS = ("weighted_sum", "anchored_topsis")


def identity(column, cost):
    return column


def compare(case):
    values = np.asarray(case["values"])
    weights = np.asarray(case["weights"])
    weights = weights / weights.sum()
    objectives = np.ones(len(weights), dtype=int)
    anchors = np.vstack([values, np.zeros_like(weights), np.ones_like(weights)])
    roots = np.sqrt(weights)
    raw_topsis = topsis(values, objectives, weights)[-1]
    raw_pymcdm = TOPSIS()(values, weights, objectives)
    ranks_lab = {method: score(values, weights, method) for method in METHODS}
    scores = {
        "PyMCDM WSM with identity": WSM(identity)(values, weights, objectives),
        "Scikit-Criteria WSM": wsm(values, weights)[-1],
        "PyMCDM TOPSIS with anchors and sqrt weights": TOPSIS(identity)(anchors, roots / roots.sum(), objectives)[:-2],
        "Scikit-Criteria TOPSIS with anchors and sqrt weights": topsis(anchors, objectives, roots)[-1][:-2],
    }
    for label, expected in zip(scores, ("weighted_sum", "weighted_sum", "anchored_topsis", "anchored_topsis")):
        np.testing.assert_allclose(scores[label], ranks_lab[expected], atol=1e-14, rtol=0)
    xs, ws = sample_scenarios(values, weights, draws=512, seed=217, noise=0.03)
    np.testing.assert_allclose(ws.sum(axis=1), 1, rtol=0, atol=1e-14)

    def anchored(matrix, importance, types):
        expanded = np.vstack([matrix, np.zeros_like(importance), np.ones_like(importance)])
        return topsis(expanded, types, np.sqrt(importance))[-1][:-2]

    comparisons = {}
    for method, scorer in zip(METHODS, (WSM(identity), anchored)):
        preferences = np.asarray([scorer(x, w, objectives) for x, w in zip(xs, ws)])
        assert np.all(np.diff(np.sort(preferences, axis=1), axis=1) > 1e-12), "case contains ties"
        reference = simulate(scorer, values, objectives, weights=ws, matrix_samples=xs,
                             reverse_ranking=True).rank_acceptability()
        lab = evaluate(values, weights, draws=512, seed=217, noise=0.03, method=method)
        observed = np.asarray([row["rank_shares"] for row in lab["alternatives"]])
        np.testing.assert_array_equal(reference, observed)
        comparisons[method] = {"ranklab": observed.tolist(), "PySensMCDA": reference.tolist()}
    return {
        "names": case["names"], "utilities": values.tolist(), "weights": weights.tolist(),
        "ranklab_scores": {name: vector.tolist() for name, vector in ranks_lab.items()},
        "matched_scores": {name: vector.tolist() for name, vector in scores.items()},
        "unmatched_scores": {"PyMCDM default TOPSIS": raw_pymcdm.tolist(),
                             "Scikit-Criteria default TOPSIS": raw_topsis.tolist()},
        "smaa_on_identical_draws": comparisons,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "validation/library-results.json")
    args = parser.parse_args()
    results = {
        "python": platform.python_version(),
        "versions": {name: version(name) for name in (
            "numpy", "scipy", "pandas", "matplotlib", "pymcdm", "scikit-criteria", "pysensmcda"
        )},
        "draws": 512, "seed": 217, "noise": 0.03, "concentration": 30,
        "case": compare(json.loads((ROOT / "examples/sponsors.json").read_text())),
    }
    args.output.write_text(json.dumps(results, indent=2) + "\n")
