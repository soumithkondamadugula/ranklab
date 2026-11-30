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
