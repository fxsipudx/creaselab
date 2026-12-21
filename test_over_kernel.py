import unittest
from collections import Counter
from math import comb

import numpy as np

from distribution_study import DistributionHistory
from over_kernel import event, kernel, propagate
from over_scenarios import panel
from test_over import delivery
from test_over_scenarios import game


def run_law(rows, opening=0, need=0, left=10, illegal=None, wicket=None):
    examples = [delivery("P", n) for n in (0, 1, 2, 4, 6)]
    examples.extend(
        [
            wicket
            or dict(delivery("P", 0), wickets=[dict(kind="caught", player_out="X")]),
            illegal
            or dict(
                delivery("P", 0), extras={"wides": 1}, runs=dict(total=1, batter=0)
            ),
        ]
    )
    events, weights = kernel(Counter(map(event, examples)))
    return propagate(
        np.asarray(rows, dtype=float), events, weights, opening, need, left
    )


DOT, ONE, TWO, FOUR, SIX, OUT, EXTRA = np.eye(7)


class OverKernelTest(unittest.TestCase):
    def test_future_and_same_day_labels_not_in_over_forecast(self):
        games = [(str(i), game("2018-04-10")) for i in range(2)]
        for _, m in games:
            m["info"]["venue"] = "Test"
        h = DistributionHistory()
        before = list(panel(games, h, extension=h))
        for _, m in games:
            m["innings"][0]["overs"][6]["deliveries"][0].update(
                batter="Y", non_striker="X", runs=dict(batter=6, total=6)
            )
        h = DistributionHistory()
        after = list(panel(games, h, extension=h))
        for a, b in zip(before, after, strict=True):
            np.testing.assert_array_equal(a[6], b[6])
            self.assertEqual(a[7:11], b[7:11])
            self.assertNotEqual(a[11], b[11])

    def test_binomial_and_chase(self):
        rows = [0.75 * DOT + 0.25 * SIX] * 3
        joint, rewards, overflow = run_law(rows)
        for k in range(7):
            self.assertAlmostEqual(
                joint[k * 6, 0], comb(6, k) * 0.25**k * 0.75 ** (6 - k)
            )
        self.assertEqual(overflow, 0)
        self.assertAlmostEqual(rewards[0, 0], 9)
        joint, _, _ = run_law(rows, need=1)
        self.assertAlmostEqual(joint[6, 0], 1 - 0.75**6)

    def test_partner_and_unknown_strike(self):
        joint, rewards, _ = run_law([ONE, FOUR, DOT])
        self.assertEqual(joint[21, 0], 1)
        np.testing.assert_equal(rewards[:, 0], [1, 20])
        mixed, _, _ = run_law([ONE, FOUR, DOT], opening=-1)
        self.assertEqual(mixed[21, 0], mixed[24, 0])
        self.assertEqual(mixed[24, 0], 0.5)

    def test_illegal_wicket_and_all_out(self):
        wide = dict(
            delivery("P", 0),
            extras={"wides": 2},
            runs=dict(total=2, batter=0),
            wickets=[dict(kind="run out", player_out="Y")],
        )
        joint, rewards, _ = run_law([EXTRA, FOUR, SIX], illegal=wide)
        self.assertEqual(joint[38, 1], 1)
        self.assertEqual(rewards[1, 1], 1)
        joint, _, _ = run_law([OUT] * 3, left=2)
        self.assertEqual(joint[0, 2], 1)

    def test_free_hit_and_cap(self):
        # No-ball plus a single gives B a free hit. A catch cannot end it.
        nb = dict(delivery("P"), extras={"noballs": 1}, runs=dict(total=2, batter=1))
        joint, rewards, _ = run_law([EXTRA, 0.5 * OUT + 0.5 * FOUR, DOT], illegal=nb)
        self.assertAlmostEqual(joint[6, 1], 0.5)
        self.assertAlmostEqual(joint[2, 1], 0)
        self.assertAlmostEqual(rewards[0, 0], 1)
        joint, _, overflow = run_law([EXTRA] * 3)
        self.assertEqual(overflow, 1)
        self.assertEqual(joint.sum(), 0)

    def test_leg_bye_and_odd_running(self):
        bye = dict(
            delivery("P", 0), runs=dict(total=1, batter=0), extras={"legbyes": 1}
        )
        self.assertEqual(event(bye)[:5], (1, 1, 0, 0, 1))
        self.assertEqual(event(delivery("P", 3))[:5], (2, 3, 3, 0, 1))
