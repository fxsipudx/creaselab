import unittest

import numpy as np

from over_scenarios import History, Prefix, compare, outcomes, panel
from test_over import delivery, match


def game(day):
    m = match(day)
    m["info"].update(
        overs=20, balls_per_over=6, outcome={}, event={"name": "Indian Premier League"}
    )
    for n, o in enumerate(m["innings"][0]["overs"]):
        o["over"] = n
    m["innings"].append(dict(target=dict(overs=20, runs=43), overs=[]))
    return m


class ScenarioTests(unittest.TestCase):
    def test_no_future_balls_in_design(self):
        m = game("2018-04-20")
        rows = [("a", game("2018-04-20")), ("b", m)]
        a, b = list(panel(rows, History()))
        np.testing.assert_array_equal(a[3], b[3])
        m["innings"][0]["overs"][-1]["deliveries"] = [delivery("A", 4)]
        changed = list(panel(rows, History()))[-1]
        np.testing.assert_array_equal(b[3], changed[3])
        self.assertNotEqual(b[4][1], changed[4][1])
        self.assertEqual(changed[4][2], [0, False])

    def test_dismissal_and_extras(self):
        wide = dict(delivery("A", 0), runs=dict(total=1, batter=0), extras={"wides": 1})
        runout = dict(delivery("A", 2), wickets=[dict(kind="run out", player_out="Y")])
        self.assertEqual(
            outcomes(["X", "Y"], [wide, runout]), [[3, True], [2, False], [0, True]]
        )

    def test_pool_and_abstention(self):
        prefix = [[delivery(p) for _ in range(6)] for p in "ABCDEF"]
        request = dict(
            league="ipl",
            date="2018-04-20",
            target=160,
            limit=120,
            adjusted=False,
            prefix=prefix,
            eligible=list("ABCDEF"),
            surge="none",
            penalty_outside=5,
        )
        r = compare(request, [("same", game("2018-04-20"))])
        self.assertEqual(set(r["scenarios"]), set("ABCDE"))
        self.assertIsNone(r["scenarios"]["A"]["estimates"])
        self.assertEqual(r["scenarios"]["A"]["support"]["bowler"], 0)
        with self.assertRaises(ValueError):
            compare(dict(request, cannot_bowl=["A"]), [])
        prefix[-1][-1]["wickets"] = [dict(kind="bowled", player_out="X")]
        self.assertIn("abstain", compare(request, []))

    def test_pair_symmetry(self):
        state = Prefix(None)
        for p in "ABCDEF":
            state.observe([delivery(p) for _ in range(6)])
        h = History()
        h.update(game("2017-04-20"))
        x = state.design(h, "A")
        state.pair.reverse()
        y = state.design(h, "A")
        np.testing.assert_allclose(x, [y[0], y[2], y[1]])
