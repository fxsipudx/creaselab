import unittest

import numpy as np

from score_curve import remaining, samples, standard
from scoreboard import checkpoints
from scoreboard_v2 import as_state, history, states
from test_resource import ball, match


def fixture(day):
    m = match()
    m["info"].update(dates=[day], outcome={"winner": "X"})
    m["innings"][1]["overs"] = [{"over": 0, "deliveries": [ball() for _ in range(6)]}]
    return m


class CurveTest(unittest.TestCase):
    def test_prefix_and_nominal_target(self):
        m = fixture("2024-04-05")
        before = list(states(m))
        self.assertEqual(
            [s for s in before if s[1] in (0, 36, 60, 90)],
            [as_state(s) for s in checkpoints(m)],
        )
        self.assertEqual(before[-1], (1, 6, 0, 0, 3))
        m["info"]["outcome"].update(method="D/L", winner="Y")
        m["innings"][1]["target"].update(overs=6, runs=2)
        self.assertFalse(standard(m))
        self.assertEqual(before, list(states(m)))
        m["innings"][0]["overs"][7]["deliveries"][0] = ball(6)
        self.assertEqual(before[:36], list(states(m))[:36])

    def test_daily_par_and_annual_training_are_separate(self):
        old = fixture("2023-05-01")
        recent = fixture("2024-05-01")
        recent["innings"][0]["overs"][0]["deliveries"][1] = ball(6)
        recent["innings"][1]["target"]["runs"] = 9
        games = [("a", old), ("b", recent)]
        rows, table, par, end = history(games, "2024-05-01")
        self.assertEqual((par, end), (2, "2023-05-01"))
        newer, new_table, par, end = history(games, "2024-05-02")
        self.assertEqual((par, end), (5, "2024-05-01"))
        self.assertEqual(rows, newer)
        np.testing.assert_array_equal(table, new_table)
        self.assertEqual(len(samples(games, "2024-05-02")[0, 36]), 1)

    def test_chase_stops_at_target_with_overshoot(self):
        pool = {(1, 60): np.array([[80, 3, 80, 82], [80, 3, 80, 75]])}
        result = remaining((1, 60, 80, 3, 100), pool)
        self.assertEqual((result["p05"], result["p95"]), (19, 22))
        self.assertEqual(remaining((0, 60, 80, 10, None), {})["mean"], 0)
