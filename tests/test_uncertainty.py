import math

import numpy as np
import pytest
from ranklab import core, evaluate, score


@pytest.mark.parametrize("method,expected", [
    ("weighted_sum", [0.7, 0.69]),
    ("anchored_topsis", [math.sqrt(7) / (math.sqrt(7) + math.sqrt(3)), 0.69]),
])
def test_hand_calculated_reversal_and_score_invariants(method, expected):
    values = [[1, 0], [0.69, 0.69]]
    weights = [7, 3]
    np.testing.assert_allclose(score(values, weights, method), expected, rtol=0, atol=1e-15)
    np.testing.assert_allclose(score(np.asarray(values)[:, ::-1], [30, 70], method),
                               expected, rtol=0, atol=1e-15)
    augmented = [[1, 0, 0.8], [0.69, 0.69, 0.4], [0.69, 0.69, 0.91], [1, 0.1, 0]]
    scores = score(augmented, [7, 3, 0], method)
    np.testing.assert_allclose(scores[:3], [*expected, expected[1]], rtol=0, atol=1e-15)
    assert scores[3] > scores[0]


@pytest.mark.parametrize("method", ["weighted_sum", "anchored_topsis"])
def test_fractional_observations_and_tied_winner_set(monkeypatch, method):
    draws = np.asarray([
        [[0.8], [0.8], [0.3]], [[0.9], [0.5], [0.8]],
        [[0.5], [0.7], [0.9]], [[0.3], [0.7], [0.7]],
    ])
    monkeypatch.setattr(core, "_sample_utilities", lambda *_: draws)
    report = evaluate([[0.8], [0.8], [0.5]], [1], draws=4, method=method)
    stats = report["mc_uncertainty"]
    assert report["nominal_winner_mass"] == 0.625
    assert report["alternatives"][0]["top_rank_share"] == 0.375
    assert report["pairwise_win_share"][0][1] == 0.375
    rank_se = np.std([0.5, 1, 0, 0], ddof=1) / 2
    assert stats["rank_shares"]["standard_error"][0][0] == pytest.approx(rank_se)
    assert stats["pairwise_win_share"]["standard_error"][0][1] == pytest.approx(rank_se)
    assert stats["nominal_winner_mass"]["standard_error"] == pytest.approx(
        np.std([1, 1, 0, 0.5], ddof=1) / 2
    )
    assert stats["confidence_level"] == 0.95
    assert stats["interval_method"] == "hoeffding"


def test_boundary_and_single_draw_intervals():
    inputs = ([[0.5], [0.5], [0.5]], [1])
    single = evaluate(*inputs, noise=0, draws=1)["mc_uncertainty"]
    assert single["nominal_winner_mass"] == {"standard_error": None, "lower": 0, "upper": 1}
    report = evaluate(*inputs, noise=0, draws=1000)
    stats = report["mc_uncertainty"]
    assert stats["rank_shares"]["standard_error"] == [[0] * 3] * 3
    assert stats["nominal_winner_mass"]["standard_error"] == 0
    radius = math.sqrt(math.log(40) / 2000)
    assert stats["nominal_winner_mass"]["lower"] == pytest.approx(1 - radius)
    assert stats["nominal_winner_mass"]["upper"] == 1
    report.pop("mc_uncertainty")
    assert report == evaluate(*inputs, noise=0, draws=1000, uncertainty=False)
