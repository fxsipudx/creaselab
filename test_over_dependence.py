import unittest
from collections import Counter

import numpy as np

from over_dependence import environments, fit_strength, forecast, prefixes, scores
from over_kernel import event, kernel
from test_over import delivery


class DependenceTests(unittest.TestCase):
    def test_over_environment_not_redrawn_each_ball(self):
        examples = [delivery("P", n) for n in (0, 1, 2, 4, 6)]
        examples.extend(
            [
                dict(delivery("P", 0), wickets=[dict(kind="caught", player_out="X")]),
                dict(
                    delivery("P", 0), extras={"wides": 1}, runs=dict(total=1, batter=0)
                ),
            ]
        )
        events, weights = kernel(Counter(map(event, examples)))
        p = np.tile([0.5, 0.0, 0.0, 0.0, 0.5, 0.0, 0.0], (3, 1))
        np.testing.assert_allclose(np.mean(environments(p, 1), axis=0), p)
        joint, dropped = forecast(p, 1.0, events, weights, 0, 0, 10)
        pmf = joint.sum(axis=2)
        runs = np.arange(pmf.shape[1])
        np.testing.assert_allclose(dropped, 0)
        np.testing.assert_allclose(pmf @ runs, [18, 18])
        np.testing.assert_allclose(pmf @ (runs - 18) ** 2, [54, 121.5])
        _, _, tails = scores(joint, 18, False)
        np.testing.assert_allclose(tails[0], [42 / 64, 4636 / 8192, 1])

    def test_fitting_resets_environment_per_over(self):
        p = np.tile([0.5, 0.0, 0.0, 0.0, 0.5, 0.0, 0.0], (12, 1))
        starts = np.array([0, 6])
        self.assertEqual(fit_strength(p, np.repeat([0, 4], 6), starts), 1)
        self.assertAlmostEqual(fit_strength(p, np.tile([0, 4], 6), starts), 0)

    def test_no_future_labels_and_free_hit(self):
        nb = dict(delivery("P", 1), extras={"noballs": 1}, runs=dict(total=2, batter=1))
        wide = dict(delivery("P", 0), extras={"wides": 1}, runs=dict(total=1, batter=0))
        seq = [(0, event(b)) for b in (nb, wide, delivery("P", 6), delivery("P", 0))]
        before = list(prefixes(seq, 30, 15))
        self.assertEqual(before[0], [0, 0, 0, 30, 6, 0] + [0] * 7)
        self.assertEqual(before[2][:6], [0, 3, 0, 27, 5.4, 1])
        self.assertEqual(before[3][:6], [1, 9, 0, 21, 126 / 29, 0])
        seq[2] = (0, event(delivery("P", 2)))
        after = list(prefixes(seq, 30, 15))
        self.assertEqual(before[:3], after[:3])
        self.assertNotEqual(before[3], after[3])
