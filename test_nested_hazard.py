import unittest

import numpy as np
from scipy.special import expit, logit

from strike_hazard import nested_fit
from test_two_over import binary
from two_over_kernel import simulate


class NestedHazardTests(unittest.TestCase):
    def test_cutoff_and_penalized_intercepts(self):
        rows = np.array(
            [
                [logit(0.05), flag, i < positives]
                for flag, positives in enumerate((8, 2))
                for i in range(100)
            ]
        )
        history = {2014: rows, 2015: rows.copy()}
        offsets = nested_fit(history, 2015)
        history[2015][:, 2] = 1
        self.assertEqual(offsets, nested_fit(history, 2015))
        self.assertGreater(offsets[0], 0)
        self.assertLess(offsets[1], 0)
        for a, count in zip(offsets, (8, 2)):
            self.assertAlmostEqual(100 * expit(logit(0.05) + a) + a, count)

    def test_expiry_and_wicket_reset_across_overs(self):
        args = binary()
        args[1] = np.zeros((8, 6))
        for k in (2, 3, 4, 5, 6):
            args[k] = np.pad(args[k], [(0, 0)] * (args[k].ndim - 1) + [(0, 1)])
        for k in (2, 3):
            args[k][..., 1] = -np.inf
            args[k][..., 5] = 0
        u = np.zeros((4, 27))
        u[:, 15] = 0.6
        u[1, 6] = 0.9
        u[2, 1] = 0.9
        u[3, 15:17] = 0.6
        trace = np.empty((4, 3), dtype=np.int64)
        env = np.zeros((4, 2))
        raw = simulate(u, *args, env, trace, since=6)[0]
        np.testing.assert_array_equal(
            raw, simulate(u, *args, env, trace, since=6, hazard_offsets=(0.0, 0.0))[0]
        )
        # Risk falls from .5 to .25 only while recent. A first-ball wicket
        # in over two also switches off the second .6 draw there.
        simulate(u, *args, env, trace, since=6, hazard_offsets=(0.0, -np.log(3)))
        np.testing.assert_array_equal(
            trace, [[6, 0, 1], [5, 1, 1], [0, 1, 1], [6, 0, 1]]
        )
