"""Generate identical tied and untied inputs for the browser reference test."""
import json
import sys
from unittest.mock import patch

from ranklab import evaluate, sample_scenarios


def main():
    case = json.load(sys.stdin)
    values, weights, names = (case[key] for key in ("values", "weights", "names"))
    settings = dict(draws=4, seed=42, concentration=30, noise=0.05)
    utilities, preferences = sample_scenarios(values, weights, **settings)
    utilities[0] = 0.5
    with patch("ranklab.core._sample_utilities", return_value=utilities):
        reports = [
            evaluate(values, weights, names=names, method=method, **settings)
            for method in ("weighted_sum", "anchored_topsis")
        ]
    scenarios = [[matrix.tolist(), weights.tolist()] for matrix, weights in zip(utilities, preferences)]
    print(json.dumps(dict(scenarios=scenarios, reports=reports), allow_nan=False))


if __name__ == "__main__":
    main()
