import unittest
from collections import Counter

import numpy as np

from first_par import ParHistory
from over_scenarios import Prefix
from remaining_depth import batting, bowling, checkpoints, predict
from test_first_par import fixture
from test_over import delivery


def sample(total, future):
    m = fixture("2018-04-20")
    m["innings"][0]["overs"][6]["deliveries"] = [delivery(future, 6) for _ in range(6)]
    h = ParHistory([("m", m)])
    h.prepare(m)
    return next(checkpoints("m", m, h, total, Counter()))[0]


class RemainingTests(unittest.TestCase):
    def test_future_spell_and_score_do_not_change_features(self):
        a, b = sample(175, "A"), sample(220, "D")
        self.assertNotEqual(a.outcome, b.outcome)
        for x, y in zip(a.blocks, b.blocks, strict=True):
            np.testing.assert_array_equal(x, y)
        forecasts = predict([a, b], [a, b])
        np.testing.assert_allclose(forecasts[0], forecasts[1])

    def test_replacement_integrates_without_double_counting(self):
        h = ParHistory([])
        h.entries["a", 4] = 2
        h.bat["a"][:] = [100, 200, 0]
        h.total[:] = [200, 200, 0]
        s = Prefix(None)
        s.pair = ["X"]
        s.faced["X"] = 15
        progression, pair, waiting = batting(h, s, {"a", "b"}, 4)
        self.assertEqual(progression[0], 0)
        self.assertAlmostEqual(pair[0], 0.75 * 0.5)
        self.assertEqual(waiting[0], 1)
        self.assertAlmostEqual(waiting[2], 0.25 * 0.5)

    def test_exhaustion_and_last_over_block(self):
        s = Prefix(None)
        s.n = 15
        s.last = {"B"}
        s.used.update({"A": 4, "B": 1, "C": 1})
        h = ParHistory([])
        x = bowling(h, s, ["A", "B", "C"])
        self.assertEqual(x[0], 5)
        h.bowl["A"][:] = [100, 999, 5]
        np.testing.assert_equal(x, bowling(h, s, ["C", "B", "A"]))

    def test_final_ball_dismissal_does_not_read_replacement(self):
        m = fixture("2018-04-20")
        overs = m["innings"][0]["overs"]
        overs[5]["deliveries"][-1]["wickets"] = [dict(player_out="X", kind="bowled")]
        h = ParHistory([("m", m)])
        h.prepare(m)
        a = next(checkpoints("m", m, h, 180, Counter()))[0]
        overs[6]["deliveries"][0]["batter"] = "Z"
        b = next(checkpoints("m", m, h, 180, Counter()))[0]
        self.assertEqual(a.pair, ("Y",))
        self.assertEqual(a.blocks[3][0], 8)
        for x, y in zip(a.blocks, b.blocks, strict=True):
            np.testing.assert_array_equal(x, y)
