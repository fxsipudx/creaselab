import unittest
from copy import deepcopy

import numpy as np

from cricket import Ratings, fixture, load, replay


class CutoffTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.games = load("ipl_json.zip")

    def test_no_future_updates(self):
        games = self.games[:12]
        _, before = replay(games)
        changed = deepcopy(games)
        match = changed[-1][1]
        match["innings"][0]["overs"][0]["deliveries"][0]["runs"]["total"] = 100
        match["info"]["outcome"] = {"winner": before[-1]["teams"][before[-1]["y"]]}
        _, after = replay(changed)
        self.assertNotEqual(before[-1]["y"], after[-1]["y"])
        for x, y in zip(before, after):
            self.assertLess(x["through"], x["date"])
            for mode in ["pre", "post"]:
                np.testing.assert_equal(x[mode], y[mode])

    def test_super_over_substitution(self):
        match = dict(self.games)["1473469"]
        f = fixture(match)
        self.assertEqual(len(f["xi"]["Rajasthan Royals"]), 11)
        self.assertNotIn(match["info"]["registry"]["people"]["SB Dubey"],
                         f["xi"]["Rajasthan Royals"])

    def test_pre_toss_and_order(self):
        state, _ = replay(self.games[:10])
        f = fixture(self.games[14][1])
        pre = state.features(f, False)
        post = state.features(f, True)
        f["teams"].reverse()
        np.testing.assert_allclose(state.features(f, True), -post)
        f["teams"].reverse()
        for key in ("xi", "toss", "decision"):
            del f[key]
        np.testing.assert_equal(state.features(f, False), pre)

    def test_reject_future(self):
        state = Ratings()
        state.through = "2024-05-01"
        with self.assertRaises(ValueError):
            state.features({"date": "2024-05-01"}, False)
