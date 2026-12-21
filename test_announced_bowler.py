import unittest
from itertools import permutations
from types import SimpleNamespace

import numpy as np

from announced_bowler import distribution_scores, features, panel, shuffled_loss
from over_scenarios import History, Prefix
from test_deployment import innings


class AnnouncedTests(unittest.TestCase):
    def test_role_only_never_reads_bowling_outcomes(self):
        h = History()
        h.env = (160, 0, 0)
        s = Prefix(None)
        s.n, s.pair = 15, ["X", "Y"]
        for p, runs in (("A", -10), ("B", 10)):
            h.residuals["bowl", p][2] = [80, runs, 2]
        a, b = [features(h, s, p, 4, 2) for p in ("A", "B")]
        for x, y in zip(a[:3], b[:3], strict=True):
            np.testing.assert_array_equal(x, y)
        self.assertNotEqual(a[3][0], b[3][0])
        self.assertNotEqual(a[4][0], b[4][0])

    def test_prefix_only_and_split_terminal_handling(self):
        a, b = innings("A"), innings("A")
        b["innings"][0]["overs"][6]["deliveries"][1].update(
            bowler="G", runs=dict(total=6, batter=6)
        )
        rows, _ = panel([("m", a)])
        other, report = panel([("m", b)])
        self.assertEqual(report["audit"]["split"], 1)
        self.assertEqual(report["audit"]["partial"], 1)
        self.assertEqual(rows[-1].runs, 1)
        self.assertTrue(rows[-1].wicket)
        self.assertNotEqual(rows[0].runs, other[0].runs)
        for x, y in zip(rows[0].blocks, other[0].blocks, strict=True):
            np.testing.assert_array_equal(x, y)

    def test_gapped_support_and_unseen_total(self):
        support = np.array([0, 10, 16])
        p = np.array([0.5, 0.3, 0.2])
        for y in (4, 18):
            crps, ten, fifteen = distribution_scores(p[None], support, np.array([y]))[0]
            expected = (
                p @ abs(support - y) - 0.5 * p @ abs(support[:, None] - support) @ p
            )
            self.assertAlmostEqual(crps, expected)
            self.assertAlmostEqual(ten, (0.5 - (y >= 10)) ** 2)
            self.assertAlmostEqual(fifteen, (0.2 - (y >= 15)) ** 2)

    def test_exact_shuffle_preserves_phase_and_match(self):
        rows = [
            SimpleNamespace(mid=m, completed=n)
            for m, n in [("a", 6), ("a", 8), ("a", 10), ("a", 15), ("b", 7)]
        ]
        x = np.arange(5)
        d = np.array([-2.0, 3.0, 4.0, 20.0, 15.0])
        y = np.arange(5) + 3
        errors = shuffled_loss(rows, x, d, y)
        brute = [((x[:3] + v).clip(0) - y[:3]) ** 2 for v in permutations(d[:3])]
        np.testing.assert_allclose(errors[:3], np.mean(brute, axis=0))
        np.testing.assert_allclose(errors[3:], (x[3:] + d[3:] - y[3:]) ** 2)
