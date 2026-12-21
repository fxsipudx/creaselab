import unittest

import numpy as np

from over_scenarios import (
    History,
    Prefix,
    band_rates,
    compare,
    next_striker,
    outcomes,
    panel,
)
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
    def test_strike_parity_and_unknowns(self):
        for n in (0, 1, 2, 3, 4, 6):
            self.assertEqual(next_striker(delivery("A", n)), "X" if n % 2 else "Y")
        for change in (
            dict(wickets=[{"kind": "run out"}]),
            dict(extras={"byes": 1}),
            dict(overthrows=True),
            dict(runs=dict(total=4, batter=4, non_boundary=True)),
        ):
            self.assertIsNone(next_striker(dict(delivery("A"), **change)))

    def test_strike_only_changes_batter_inputs(self):
        m = game("2018-04-20")
        state = list(panel([("a", m)], History(), audit=True))[-1]
        self.assertEqual([r[-5] for r in state[6]], [0, 1, -1])
        m["innings"][0]["overs"][6]["deliveries"][0].update(batter="Y", non_striker="X")
        changed = list(panel([("a", m)], History(), audit=True))[-1]
        self.assertFalse(changed[8])
        np.testing.assert_array_equal(state[6], changed[6])

    def test_phase_shrinkage_and_no_same_day_baseline(self):
        h = History()
        games = [
            (str(i), game(day))
            for i, day in enumerate(("2017-04-20", "2017-04-20", "2017-04-21"))
        ]
        list(panel(games, h, audit=True))
        stats = h.residuals["bowl", "A"]
        # Two matches with identical frozen priors: three early overs and one middle each.
        np.testing.assert_allclose(stats[:, 0], [36, 12, 0])
        np.testing.assert_allclose(stats[:, 1], [-0.35 * 36, -0.35 * 12, 0])
        np.testing.assert_allclose(band_rates(stats, 2), stats.sum(axis=0)[1:] / 148)
        self.assertLess(band_rates(stats, 0)[0], band_rates(stats, 2)[0])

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
