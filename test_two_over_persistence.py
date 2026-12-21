import unittest

import numpy as np

from test_two_over import binary
from two_over_kernel import simulate, tilt
from two_over_persistence import environments


class PersistenceTests(unittest.TestCase):
    def test_free_hit_mass_and_equal_sign_average(self):
        allowed = np.array([1.0, 1, 1, 1, 1, 0.03, 0.98])
        weights = np.ones(7) / allowed.sum()
        branches = []
        for sign in (-1.0, 1.0):
            law = weights.copy()
            tilt(law, allowed, sign)
            self.assertAlmostEqual(law @ allowed, 1)
            self.assertTrue((law >= 0).all())
            branches.append(law)
        np.testing.assert_allclose(np.mean(branches, axis=0), weights)

    def test_dot_six_variance(self):
        args = binary()
        args[2][:, 1] = -np.inf
        args[2][:, 4] = 0
        args[3][:, :, 1] = -np.inf
        args[3][:, :, 4] = 0
        n = 131072
        u = np.random.default_rng(42).random((n, 27))
        hist = simulate(u, *args, environments(42, n, 0.6))[0]
        pmf = hist.sum(axis=(0, 3)) / n
        runs = np.arange(pmf.shape[1])
        np.testing.assert_allclose(pmf @ runs, 36, rtol=0, atol=0.17)
        # Twelve variances of 9, plus 60 same-over ordered covariance
        # terms of .9**2 and 72 cross-over terms of .9**2 times rho.
        np.testing.assert_allclose(
            pmf @ (runs - 36) ** 2, [156.6, 185.76, 214.92], rtol=0, atol=3.0
        )

    def test_zero_strength_is_original_connected_arm(self):
        args = binary()
        u = np.random.default_rng(3).random((256, 27))
        original = simulate(u, *args)[0][:, 3]
        trials = simulate(u, *args, environments(3, len(u), 0.0))[0]
        for i in range(3):
            np.testing.assert_array_equal(original, trials[:, i])
