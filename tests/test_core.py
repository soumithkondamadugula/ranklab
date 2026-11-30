import json
from pathlib import Path

import numpy as np
import pytest
from ranklab import evaluate, score, sample_scenarios


@pytest.mark.parametrize("method", ["weighted_sum", "anchored_topsis"])
def test_ideal_nadir(method):
    assert np.allclose(score([[0, 0], [1, 1]], [2, 1], method), [0, 1])


def test_weighted_sum():
    assert np.allclose(score([[0.8, 0.2], [0.4, 0.6]], [3, 1]), [0.65, 0.45])


@pytest.mark.parametrize("method", ["weighted_sum", "anchored_topsis"])
def test_anchors_prevent_candidate_score_changes(method):
    x = [[0.9, 0.3], [0.5, 0.8]]
    assert np.allclose(score(x, [1, 1], method), score(x + [[1, 0]], [1, 1], method)[:2])


def test_deterministic_and_zero_weight():
    x = [[0.9, 0], [0.3, 1]]
    a = evaluate(x, [1, 0], noise=0, draws=100, seed=3)
    assert a == evaluate(x, [1, 0], noise=0, draws=100, seed=3)
    assert a["alternatives"][0]["top_rank_share"] == 1


def test_ties_split_rank_mass():
    r = evaluate([[0.5], [0.5], [0.5]], [1], draws=10, noise=0)
    assert np.allclose([a["rank_shares"] for a in r["alternatives"]], np.full((3, 3), 1 / 3))
    assert np.allclose(r["pairwise_win_share"], 0.5)
    assert len(r["nominal_winners"]) == 3


def test_rank_mass_conservation():
    r = evaluate([[0.8, 0.2], [0.4, 0.6], [0.5, 0.5]], [1, 1], draws=100)
    p = np.array([a["rank_shares"] for a in r["alternatives"]])
    assert np.allclose(p.sum(axis=0), 1)
    assert np.allclose(p.sum(axis=1), 1)
    pair = np.array(r["pairwise_win_share"])
    assert np.allclose(pair + pair.T, 1)


def test_samples_valid():
    xs, ws = sample_scenarios([[0, 1, 0.5]], [1, 0, 3], draws=100)
    assert np.all((xs >= 0) & (xs <= 1))
    assert np.allclose(ws.sum(axis=1), 1)
    assert np.all(ws[:, 1] == 0)


@pytest.mark.parametrize("x,w", [([], [1]), ([[1.1]], [1]), ([[float('nan')]], [1]), ([[0.3]], [0]), ([[0.3]], [-1]), ([[0.3]], [1, 2])])
def test_bad_input(x, w):
    with pytest.raises(ValueError):
        score(x, w)


@pytest.mark.parametrize("kwargs", [{"draws": 0}, {"noise": -0.1}, {"concentration": 0}, {"names": ["same", "same"]}, {"method": "bad"}])
def test_bad_options(kwargs):
    with pytest.raises(ValueError):
        evaluate([[0.3], [0.5]], [1], **kwargs)


def test_anchored_topsis_weighted_distance():
    # With weights 3:1, the distances for [1, 0] have ratio sqrt(3):1.
    expected = np.sqrt(3) / (1 + np.sqrt(3))
    assert score([[1, 0]], [3, 1], "anchored_topsis")[0] == pytest.approx(expected)


def test_topsis_preserves_tiny_positive_utility():
    assert score([[1e-200]], [1], "anchored_topsis")[0] == pytest.approx(1e-200, abs=0)


@pytest.mark.parametrize("kwargs,match", [
    ({"draws": True}, "draws"),
    ({"concentration": [30]}, "scalar"),
    ({"seed": None}, "seed"),
    ({"seed": [1]}, "seed"),
    ({"seed": -1}, "seed"),
    ({"noise": [0.1, 0.2]}, "noise"),
    ({"noise": np.array(0.1j)}, "real"),
])
def test_simulation_rejects_invalid_parameters(kwargs, match):
    with pytest.raises(ValueError, match=match):
        sample_scenarios([[0.5]], [1], **kwargs)


@pytest.mark.parametrize("names", ["AB", [" ", "B"], 5])
def test_evaluate_rejects_malformed_names(names):
    with pytest.raises(ValueError, match="names"):
        evaluate([[0.3], [0.5]], [1], names=names)


def test_complex_values_and_unrepresentable_weights_are_rejected():
    with pytest.raises(ValueError, match="real"):
        score(np.array([[0.5 + 1j]]), [1])
    with pytest.raises(ValueError, match="representable"):
        score([[0.5, 0.5]], [1e308, 1e-308])
    with pytest.raises(ValueError, match="Dirichlet parameters"):
        sample_scenarios([[0.5, 0.5]], [1, 1], concentration=1e-310)


@pytest.mark.parametrize("concentration", [1e-250, 1e308])
def test_extreme_dirichlet_samples_are_finite_and_centered(concentration):
    options = dict(draws=4000, concentration=concentration, seed=42)
    values, weights = sample_scenarios([[0.2, 0.8, 0.5]], [1, 3, 0], **options)
    assert np.isfinite(weights).all()
    assert (weights >= 0).all()
    np.testing.assert_allclose(weights.sum(axis=1), 1, atol=1e-15, rtol=0)
    np.testing.assert_allclose(weights.mean(axis=0), [0.25, 0.75, 0], atol=0.025, rtol=0)
    assert np.all(weights[:, 2] == 0)
    next_values, next_weights = sample_scenarios([[0.2, 0.8, 0.5]], [1, 3, 0], **options)
    np.testing.assert_array_equal(values, next_values)
    np.testing.assert_array_equal(weights, next_weights)


def test_extreme_finite_noise_clips_without_overflow_warning():
    with np.errstate(over="raise"):
        values, _ = sample_scenarios([[0.5]], [1], draws=100, noise=1.7e308)
    assert np.isfinite(values).all()
    assert set(values.ravel()) == {0, 1}


def test_rank_group_anchor_and_pairwise_tolerance():
    report = evaluate([[0.5 + 1.4e-12], [0.5 + 0.7e-12], [0.5]], [1], draws=1, noise=0)
    assert [row["rank_shares"] for row in report["alternatives"]] == [
        [0.5, 0.5, 0], [0.5, 0.5, 0], [0, 0, 1],
    ]
    assert report["pairwise_win_share"] == [[0.5, 0.5, 1], [0.5, 0.5, 0.5], [0, 0.5, 0.5]]


def test_cli_rejects_non_object_json(tmp_path, monkeypatch, capsys):
    from ranklab.cli import main

    path = tmp_path / "input.json"
    path.write_text("[1, 2]")
    monkeypatch.setattr("sys.argv", ["ranklab", str(path)])
    with pytest.raises(SystemExit) as error:
        main()
    assert error.value.code == 2
    assert "input JSON must be an object" in capsys.readouterr().err


EXAMPLES = Path(__file__).resolve().parents[1] / "examples"
EXPERIMENTS = json.loads((EXAMPLES / "experiment_results.json").read_text())


@pytest.mark.parametrize("expected", EXPERIMENTS, ids=lambda r: f'{r["method"]}-{r["concentration"]}')
def test_python_reproduces_published_experiment(expected):
    settings = {key: expected[key] for key in ("method", "draws", "seed", "concentration", "noise")}
    case = json.loads((EXAMPLES / "sponsors.json").read_text())
    actual = evaluate(case["values"], case["weights"], names=case["names"], **settings)
    assert actual["nominal_winners"] == expected["nominal_winners"]
    for field in ("nominal_winner_mass", "pairwise_win_share", "normalized_weights"):
        np.testing.assert_allclose(actual[field], expected[field], atol=1e-12, rtol=0)
    for observed, reference in zip(actual["alternatives"], expected["alternatives"]):
        assert observed["name"] == reference["name"]
        for key in set(reference) - {"name"}:
            np.testing.assert_allclose(observed[key], reference[key], atol=1e-12, rtol=0)


@pytest.mark.parametrize("method", ["weighted_sum", "anchored_topsis"])
@pytest.mark.parametrize("concentration", [30, 1e-10])
def test_batch_boundaries_preserve_seeded_results(monkeypatch, method, concentration):
    from ranklab import core

    values = [[0.4, 0.8, 0], [0.5, 0.6, 1], [0.4, 0.8, 0]]
    settings = dict(method=method, draws=401, seed=217, concentration=concentration,
                    noise=[0.02, 0.04, 0])
    weights = [0.6, 0.4, 0]
    reference = evaluate(values, weights, **settings)
    seen = []
    utilities = core._sample_utilities

    def record_batch(x, sigma, rng, draws):
        seen.append(draws)
        return utilities(x, sigma, rng, draws)

    monkeypatch.setattr(core, "_UTILITY_BATCH_BYTES", 17 * np.asarray(values).nbytes)
    monkeypatch.setattr(core, "_sample_utilities", record_batch)
    actual = evaluate(values, weights, **settings)
    assert sum(seen) == settings["draws"] and max(seen) == 17 and seen[-1] == 10
    for left, right in zip(reference["alternatives"], actual["alternatives"]):
        np.testing.assert_allclose(left.pop("mean_sampled_score"),
                                   right.pop("mean_sampled_score"), rtol=0, atol=1e-14)
    assert actual == reference
