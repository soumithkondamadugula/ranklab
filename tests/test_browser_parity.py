"""Check the JavaScript demo against RankLab's Python reference."""
import json
import shutil
import subprocess
from pathlib import Path

import numpy as np
import pytest
from ranklab import evaluate, sample_scenarios
from ranklab.core import _rank_mass, _scores

ROOT = Path(__file__).resolve().parents[1]
CASE = json.loads((ROOT / "examples/sponsors.json").read_text())
EXPERIMENTS = json.loads((ROOT / "examples/experiment_results.json").read_text())
METHODS = ("weighted_sum", "anchored_topsis")
pytestmark = pytest.mark.skipif(shutil.which("node") is None, reason="Node.js is needed for browser parity")


def browser(config, mode="reports", scenarios=None):
    result = subprocess.run(
        ["node", str(ROOT / "tests/browser/reference.mjs")],
        input=json.dumps({"mode": mode, "config": config, "scenarios": scenarios}),
        capture_output=True, text=True, timeout=15,
    )
    assert result.returncode == 0, result.stderr
    return json.loads(result.stdout)


def config(values, weights, *, noise=0.05, concentration=30, draws=1000):
    return dict(values=values, weights=weights,
                names=[str(i) for i in range(len(values))],
                draws=draws, concentration=concentration, noise=noise, seed=42)


@pytest.mark.parametrize("case", [
    config(CASE["values"], CASE["weights"]),
    config([[0, 1], [1, 0], [.5, .5]], [1, 0], noise=0),
    config([[.5], [.5 + 0.7e-12], [.5 + 1.4e-12]], [1], noise=0),
    config([[0, .2, 1], [1, .8, 0], [.5, .5, .5]], [2, 1, 0], noise=[.12, .02, 0]),
    config([[.5], [.5], [.5]], [1], noise=0),
    config([[.3]], [1], draws=1, noise=0),
])
def test_same_python_draws_produce_same_reports(case):
    xs, ws = sample_scenarios(
        case["values"], case["weights"],
        **{key: case[key] for key in ("draws", "concentration", "noise", "seed")},
    )
    scenarios = [[x.tolist(), w.tolist()] for x, w in zip(xs, ws)]
    for method, actual in zip(METHODS, browser(case, scenarios=scenarios)):
        expected = evaluate(**case, method=method)
        assert actual["nominal_winners"] == expected["nominal_winners"]
        for metric in ("rank_shares", "pairwise_win_share", "nominal_winner_mass"):
            for key in ("standard_error", "lower", "upper"):
                observed = actual["mc_uncertainty"][metric][key]
                reference = expected["mc_uncertainty"][metric][key]
                if key == "standard_error" and case["draws"] == 1:
                    assert observed == reference
                else:
                    np.testing.assert_allclose(observed, reference, rtol=0, atol=1e-12)
        for field in ("nominal_winner_mass", "pairwise_win_share"):
            np.testing.assert_allclose(actual[field], expected[field], atol=1e-12, rtol=0)
        for observed, reference in zip(actual["alternatives"], expected["alternatives"]):
            assert observed["name"] == reference["name"]
            for key in set(reference) - {"name"}:
                np.testing.assert_allclose(observed[key], reference[key], atol=1e-12, rtol=0)


def test_browser_draws_match_python_statistics_on_identical_inputs():
    case = config(CASE["values"], CASE["weights"], concentration=5, noise=0.12)
    samples = browser(case, mode="samples")
    xs, ws = (np.asarray(component) for component in zip(*samples))
    for method, report in zip(METHODS, browser(case)):
        scores = _scores(xs, ws[:, None, :], method)
        ranks = np.mean([_rank_mass(row) for row in scores], axis=0)
        differences = scores[:, :, None] - scores[:, None, :]
        pairs = np.mean((differences > 1e-12) + 0.5 * (abs(differences) <= 1e-12), axis=0)
        np.testing.assert_allclose([row["rank_shares"] for row in report["alternatives"]], ranks, atol=1e-12, rtol=0)
        np.testing.assert_allclose(report["pairwise_win_share"], pairs, atol=1e-12, rtol=0)
    assert browser(case) == browser(case)
    assert browser(dict(case, seed=43)) != browser(case)


@pytest.mark.parametrize("concentration,noise", [(300, .01), (30, .05), (5, .12)])
def test_independent_random_streams_agree_with_published_experiments(concentration, noise):
    case = config(CASE["values"], CASE["weights"], concentration=concentration, noise=noise, draws=10000)
    for method, actual in zip(METHODS, browser(case)):
        expected = next(record for record in EXPERIMENTS
                        if record["concentration"] == concentration and record["method"] == method)
        assert actual["nominal_winner_mass"] == pytest.approx(expected["nominal_winner_mass"], abs=.04)
        np.testing.assert_allclose(
            [row["rank_shares"] for row in actual["alternatives"]],
            [row["rank_shares"] for row in expected["alternatives"]], atol=.04, rtol=0,
        )
        np.testing.assert_allclose(actual["pairwise_win_share"], expected["pairwise_win_share"], atol=.04, rtol=0)


def test_browser_sampler_matches_dirichlet_and_noise_moments():
    case = config([[.5, .5, .5]], [2, 0, 1], draws=16000, noise=[.05, .07, 0])
    xs, ws = (np.asarray(component) for component in zip(*browser(case, mode="samples")))
    np.testing.assert_allclose(ws.sum(axis=1), 1, atol=1e-12, rtol=0)
    assert np.all(ws[:, 1] == 0)
    assert np.all((xs >= 0) & (xs <= 1))
    np.testing.assert_allclose(ws.mean(axis=0), [2 / 3, 0, 1 / 3], atol=.005, rtol=0)
    np.testing.assert_allclose(ws.var(axis=0), [2 / 9 / 31, 0, 2 / 9 / 31], atol=.0004, rtol=0)
    np.testing.assert_allclose(xs.std(axis=0)[0], [.05, .07, 0], atol=.002, rtol=0)


def test_browser_topsis_preserves_tiny_positive_utility():
    case = config([[1e-200]], [1], draws=1, noise=0)
    actual = browser(case)[1]["alternatives"][0]["nominal_score"]
    assert actual == pytest.approx(1e-200, abs=0)


@pytest.mark.parametrize("overrides,match", [
    ({"values": [[0.4, 0.2]]}, "nonempty matrix"),
    ({"values": [[1.1]]}, "between 0 and 1"),
    ({"draws": 0}, "positive integer"),
    ({"concentration": [30]}, "positive scalar"),
    ({"seed": 4294967296}, "Seed must"),
    ({"noise": [0, 0]}, "per-criterion vector"),
    ({"names": []}, "Names must be unique"),
    ({"weights": [1e308, 1e-308]}, "representable"),
])
def test_browser_rejects_invalid_config(overrides, match):
    case = config([[0.4]], [1], draws=1)
    with pytest.raises(AssertionError, match=match):
        browser(dict(case, **overrides))


@pytest.mark.parametrize("scenarios", [[], [[[[0.4]], [1]], [[[0.4]], [1]]]])
def test_browser_rejects_incorrect_external_draw_count(scenarios):
    case = config([[0.4]], [1], draws=1)
    with pytest.raises(AssertionError, match="Scenario count"):
        browser(case, scenarios=scenarios)



def test_browser_fractional_uncertainty_and_tied_winner_set(monkeypatch):
    from ranklab import core

    xs = [
        [[0.8], [0.8], [0.3]], [[0.9], [0.5], [0.8]],
        [[0.5], [0.7], [0.9]], [[0.3], [0.7], [0.7]],
    ]
    case = config([[0.8], [0.8], [0.5]], [1], draws=4)
    monkeypatch.setattr(core, "_sample_utilities", lambda *_: np.asarray(xs))
    for method, actual in zip(METHODS, browser(case, scenarios=[[x, [1]] for x in xs])):
        expected = evaluate(**case, method=method)["mc_uncertainty"]
        for metric in ("rank_shares", "pairwise_win_share", "nominal_winner_mass"):
            for key in ("standard_error", "lower", "upper"):
                np.testing.assert_allclose(actual["mc_uncertainty"][metric][key],
                                           expected[metric][key], rtol=0, atol=1e-15)
