import unittest
from copy import deepcopy

import numpy as np

from challenger import additions, progression
from test_resource import ball, match


def game(day):
    m = match()
    players = {"X": list("ABDEFGHIJKL"), "Y": list("CMNOPQRSTUV")}
    m["info"].update(
        dates=[day],
        teams=["X", "Y"],
        venue="Ground",
        toss={"winner": "X", "decision": "bat"},
        players=players,
        registry={"people": {p: p for names in players.values() for p in names}},
    )
    for over in m["innings"][0]["overs"]:
        over["deliveries"] = [delivery(1) for _ in range(6)]
    return m


def delivery(runs, **kwargs):
    d = ball(runs, **kwargs)
    d["batter"] = d.pop("batsman")
    d["runs"]["batter"] = d["runs"].pop("batsman")
    return d


class ChallengerTest(unittest.TestCase):
    def test_pair_at_cutoff_not_next_ball(self):
        m = game("2024-01-01")
        overs = m["innings"][0]["overs"]
        overs[0]["deliveries"][:0] = [delivery(1, wide=1), delivery(3, noball=1)]
        overs[1]["deliveries"][0].update(batter="B", non_striker="A")
        overs[5]["deliveries"][-1]["wickets"] = [dict(kind="run out", player_out="B")]
        expected = [36, 37, 0, 0]
        np.testing.assert_array_equal(progression(m)["first6"], expected)
        overs[6]["deliveries"][0] = delivery(6)
        overs[6]["deliveries"][0]["batter"] = "D"
        np.testing.assert_array_equal(progression(m)["first6"], expected)
        np.testing.assert_array_equal(progression(m)["break"], np.zeros(4))

    def test_completed_before_match_day_only(self):
        earlier = game("2024-01-01")
        earlier["innings"][0]["overs"][0]["deliveries"][0] = delivery(6)
        earlier["info"]["dates"].append("2024-01-02")
        same_day = game("2024-01-02")
        later = game("2024-01-03")
        games = [("a", earlier), ("b", same_day), ("c", later)]
        actual = dict(additions(games))
        np.testing.assert_array_equal(actual["b", "break"], np.zeros(10))
        self.assertTrue(np.any(actual["c", "break"][:6]))
        changed = deepcopy(games)
        changed[-1][1]["info"]["players"]["X"] = []
        np.testing.assert_array_equal(
            dict(additions(changed))["c", "break"], actual["c", "break"]
        )
