import unittest
from collections import Counter

import numpy as np

from strike_hazard import MERGED, catch_table, crossing, ipl_rule
from test_dynamic_over import examples
from test_over import delivery
from two_over_kernel import event_table, hazard_event, play


class StrikeHazardTests(unittest.TestCase):
    def test_reverse_rotation_and_missing_labels(self):
        ball = delivery("A", 0)
        next_ball = dict(batter="Y", non_striker="Z")
        self.assertTrue(crossing(ball, next_ball, False))
        self.assertFalse(crossing(ball, next_ball, True))
        self.assertTrue(crossing(ball, dict(batter="Z", non_striker="Y"), True))
        self.assertIsNone(crossing(ball, None, True))
        self.assertIsNone(crossing(ball, dict(batter="Z", non_striker="Q"), False))

    def test_prior_seasons_and_modern_identity(self):
        data = {
            2017: Counter(merged=10, caught=6, known=4, crossed=2),
            2018: Counter(merged=100, caught=100, known=100, crossed=100),
        }
        self.assertAlmostEqual(ipl_rule(2018, data)["fraction"], 0.3)
        table = event_table(*examples())
        self.assertIs(catch_table(table, ipl_rule(2022, data)["fraction"]), table)
        changed = catch_table(table, 0.3)
        np.testing.assert_allclose(changed[2], table[2])
        np.testing.assert_allclose(changed[1][changed[0][:, 0] == 5], [0.7, 0.3])

    def test_final_catch_rotates_after_crossing(self):
        base = np.full((3, 7), -np.inf)
        base[:, [0, 5]] = 0
        table = event_table(*examples())
        u = np.zeros(12)
        u[5] = 0.9

        def next_striker(t):
            return play(u, base, np.zeros((7, 6)), t, 12, 0, 0, 10, 0, 1, 0, 0)[2]

        self.assertEqual(next_striker(table), 1)
        self.assertEqual(next_striker(catch_table(table, 0.5)), 2)

    def test_hazard_keeps_illegal_runouts_and_free_hits(self):
        events = np.array(
            [
                (0, 0, 0, 0, 0, 0, 1),
                MERGED,
                (6, 1, 0, 1, 0, 2, 1),
                (6, 1, 0, 2, 0, 0, 1),
            ]
        )
        table = event_table(events, np.array([1.0, 1.0, 0.5, 0.5]))
        law = np.array([0.4, 0, 0, 0, 0, 0.4, 0.2])
        # Target .25 instead of .5, preserving conditional 4:1 event odds.
        draws = [
            hazard_event((i + 0.5) / 100, law, table, np.log(1 / 3)) for i in range(100)
        ]
        np.testing.assert_array_equal(np.bincount(draws), [60, 20, 5, 15])
        base = np.full((3, 8), -np.inf)
        base[:, [0, 5, 6, 7]] = [0, 0, 0, 20]
        u = np.zeros(12)
        u[0] = 0.99999999999
        u[1:3] = 0.1
        # A no-ball then legal dot consumes the free hit before dismissal.
        trace = np.full(3, -1)
        play(u, base, np.zeros((8, 6)), table, 12, 0, 0, 10, 0, 1, 0, 0, trace=trace)
        self.assertEqual(trace[0], 1)
