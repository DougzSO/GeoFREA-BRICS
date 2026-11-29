import numpy as np
import pytest

from gfb.suitability.core import sample_pairwise_weights


def test_sampler_returns_seed_reproducible_weights_for_consistent_matrix():
    matrix = np.array([[1.0, 2.0, 6.0], [0.5, 1.0, 3.0], [1.0 / 6.0, 1.0 / 3.0, 1.0]])
    a, sa = sample_pairwise_weights(np.random.default_rng(11), matrix, matrix, 5)
    b, sb = sample_pairwise_weights(np.random.default_rng(11), matrix, matrix, 5)
    np.testing.assert_allclose(a, b)
    assert sa == sb == {"proposed": 5, "accepted": 5}
    assert a.shape == (5, 3)


def test_sampler_stops_after_proposal_limit_when_ranges_are_inconsistent():
    matrix = np.array([[1.0, 9.0, 1.0], [1.0 / 9.0, 1.0, 9.0], [1.0, 1.0 / 9.0, 1.0]])
    with pytest.raises(RuntimeError, match="accepted 0/1 matrices after 3 proposals"):
        sample_pairwise_weights(np.random.default_rng(2), matrix, matrix, 1, cr_limit=0.01, max_proposals=3)


@pytest.mark.parametrize("p10,p90", [
    (np.ones((2, 2)), np.ones((2, 2))),
    (np.ones((3, 3)), np.ones((4, 4))),
    (np.array([[1.0, 0.0, 1.0], [1.0, 1.0, 1.0], [1.0, 1.0, 1.0]]), np.ones((3, 3))),
])
def test_sampler_rejects_invalid_pairwise_ranges(p10, p90):
    with pytest.raises(ValueError):
        sample_pairwise_weights(np.random.default_rng(1), p10, p90, 1)


def test_sampler_rejects_invalid_batch_or_proposal_count():
    matrix = np.ones((3, 3))
    with pytest.raises(ValueError, match="n_accept"):
        sample_pairwise_weights(np.random.default_rng(1), matrix, matrix, 0)
    with pytest.raises(ValueError, match="max_proposals"):
        sample_pairwise_weights(np.random.default_rng(1), matrix, matrix, 2, max_proposals=1)
