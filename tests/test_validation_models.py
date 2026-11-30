from math import sqrt

import numpy as np
import pytest

from validation.experiments import UTILITY_MODELS, clipped_mean, preference_samples, sample_utilities


@pytest.mark.parametrize("model", UTILITY_MODELS)
@pytest.mark.parametrize("matrix", [False, True])
def test_experimental_utility_models_are_bounded_and_reproducible(model, matrix):
    means = np.array([0, 0.05, 0.5, 0.95, 1])
    if matrix:
        means = means[None, :]
    samples = sample_utilities(model, means, 0.12, 8000, np.random.default_rng(217))
    np.testing.assert_array_equal(
        samples, sample_utilities(model, means, 0.12, 8000, np.random.default_rng(217)),
    )
    assert samples.shape == (8000, *means.shape)
    assert np.all((samples >= 0) & (samples <= 1))
    samples = samples.reshape(8000, -1)
    if model == "clipped Gaussian":
        assert 0.45 < (samples[:, 0] == 0).mean() < 0.55
        assert samples[:, 0].mean() == pytest.approx(clipped_mean(0, 0.12), abs=0.003)
    elif model == "truncated Gaussian":
        assert np.all((samples > 0) & (samples < 1))
        assert samples[:, 0].mean() > 0.08
    else:
        np.testing.assert_allclose(samples.mean(axis=0), means.ravel(), rtol=0, atol=0.005)
        assert np.all(samples[:, 0] == 0)
        assert np.all(samples[:, -1] == 1)


def test_analytic_clipped_bias_is_symmetric():
    for u in [0, 0.05, 0.4, 0.5]:
        assert clipped_mean(u, 0.12) == pytest.approx(1 - clipped_mean(1 - u, 0.12))
    assert clipped_mean(0, 0.12) == pytest.approx(0.12 / sqrt(2 * np.pi), abs=1e-12)


def test_correlated_preference_matches_trace_but_changes_covariance():
    weights = np.asarray([0.5, 0.25, 0.25])
    direction = np.asarray([0.08, 0.04, -0.12])
    concentration, samples = preference_samples(weights, direction, 20000, 217)
    for label, observations in samples.items():
        np.testing.assert_allclose(observations.sum(axis=1), 1, rtol=0, atol=1e-14)
        np.testing.assert_allclose(observations.mean(axis=0), weights, rtol=0, atol=0.004)
        assert np.all(observations >= 0)
        covariance = np.cov(observations, rowvar=False)
        assert np.trace(covariance) == pytest.approx(direction @ direction, rel=0.04)
        if label == "bounded shared factor":
            assert covariance[0, 1] > 0
        else:
            assert covariance[0, 1] < 0
    assert (1 - weights @ weights) / (concentration + 1) == pytest.approx(direction @ direction)
