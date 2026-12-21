import unittest
from types import SimpleNamespace

import numpy as np

from captain_context import bootstrap, panel, triggers
from test_over import delivery, match


class CaptainContextTest(unittest.TestCase):
    def setUp(self):
        self.meta = SimpleNamespace(
            hands={"X": "right", "Y": "left"}, styles={"A": "left arm orthodox"}
        )

    def row(self, m, prior="2017-01-01"):
        games = [("old", match(prior)), ("now", m)]
        for _, game in games:
            game["info"]["teams"] = ["Home", "Away"]
        return list(panel(games, self.meta))[-1]

    def test_no_next_bowler_or_new_batter_leak(self):
        m = match("2018-01-01")
        overs = m["innings"][0]["overs"]
        overs[5]["deliveries"][-1]["wickets"] = [dict(kind="run out", player_out="Y")]
        row = self.row(m)
        self.assertGreater(row[4][0, 17], 0)
        self.assertEqual(row[4][0, -1], 1)
        np.testing.assert_array_equal(row[4][-1, 17:], np.zeros(8))
        overs[6]["deliveries"] = [dict(delivery("C"), batter="D")]
        changed = self.row(m)
        self.assertNotEqual(row[5], changed[5])
        np.testing.assert_array_equal(row[4], changed[4])
        same = self.row(m, "2018-01-01")
        np.testing.assert_array_equal(same[4][:, 17:24], np.zeros((2, 7)))

    def test_new_batter_already_faced(self):
        m = match("2018-01-01")
        # Both survivors have faced a ball, unlike the all-X synthetic prefix.
        m["innings"][0]["overs"][0]["deliveries"][0].update(batter="Y", non_striker="X")
        balls = m["innings"][0]["overs"][5]["deliveries"]
        balls[2]["wickets"] = [dict(kind="bowled", player_out="X")]
        for ball in balls[3:]:
            ball["batter"] = "D"
        x = self.row(m)[4]
        self.assertEqual(x[0, 17], 0)
        self.assertGreater(x[0, 18], 0)

    def test_triggers_and_strata(self):
        self.assertEqual(triggers(12, 1, False), "both")
        self.assertEqual(triggers(6, 0, True), "both")
        self.assertEqual(triggers(7, 0, False), "neither")
        keys = [("ipl", 2018, 1), ("ipl", 2018, 2), ("bbl", 2018, 1), ("ipl", 2019, 1)]
        w = bootstrap(keys)
        self.assertTrue(np.all(w[:, :2].sum(axis=1) == 2))
        self.assertTrue(np.all(w[:, 2:] == 1))
