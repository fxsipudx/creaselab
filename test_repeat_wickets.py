import unittest

import numpy as np

from repeat_wickets import decompose, frequencies
from test_two_over import binary
from two_over_kernel import simulate


class RepeatTests(unittest.TestCase):
    def test_only_timing_differs(self):
        # Same 50% chance of any wicket. Early hits repeat half the time,
        # late hits never do; moving first wickets earlier changes the total.
        def rates(early, late):
            hits = np.array([early, early, late, late])
            return np.r_[0, early, 0, hits, hits * [0.5, 0.5, 0, 0]]

        parts = decompose(np.stack([rates(0.2, 0.05), rates(0.1, 0.15)]))
        self.assertAlmostEqual(parts["first"], 0)
        self.assertAlmostEqual(parts["within"], 0)
        self.assertAlmostEqual(parts["timing_mix"], 0.1)

    def test_absorbed_and_rejected_paths(self):
        trace = np.array(
            [[-1, 0, 0], [0, 1, 1], [7, 0, 2], [3, 1, 2], [5, 2, 3], [2, -1, -1]]
        )
        rates = frequencies(trace)
        np.testing.assert_allclose(rates[:3], [0.2, 0.2, 0.2])
        np.testing.assert_allclose(rates[3:7], [0.2, 0.4, 0.2, 0])

    def test_same_paths_and_local_counter_reset(self):
        args = binary()
        args[2][:, 1] = -np.inf
        args[2][:, 5] = 0
        args[3][:, :, 1] = -np.inf
        args[3][:, :, 5] = 0
        u = np.zeros((4, 27))
        u[0, [6, 15]] = 0.75
        u[1, [15, 20]] = 0.75
        u[2, [1, 2]] = 0.75
        trace = np.empty((4, 3), dtype=np.int64)
        traced = simulate(u, *args, np.zeros((4, 2)), trace)[0]
        np.testing.assert_array_equal(traced[:, 0], simulate(u, *args)[0][:, 3])
        np.testing.assert_array_equal(
            trace, [[5, 1, 2], [6, 0, 2], [0, 2, 2], [-1, 0, 0]]
        )
