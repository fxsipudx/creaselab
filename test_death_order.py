import unittest
from dataclasses import replace

import numpy as np

from death_order import ORDERS, Start, capture, design, simulate
from deployment import panel
from league_prior import histories
from test_deployment import innings
from test_dynamic_over import examples
from two_over_kernel import event_table


class OrderTests(unittest.TestCase):
    def test_external_end_date_and_registry_identity(self):
        m = innings("A")
        m["info"]["dates"] = ["2018-01-01", "2018-01-03"]
        m["info"]["registry"]["people"]["A"] = "registry-ID"
        days = ["2018-01-02", "2018-01-03", "2018-01-04"]
        result = histories([("m", m)], {d: ["A", "registry-ID"] for d in days})
        for day in days:
            self.assertFalse(result[day, "A"].any())
        for day in days[:2]:
            self.assertFalse(result[day, "registry-ID"].any())
        self.assertEqual(result[days[-1], "registry-ID"][:, 0].sum(), 24)

    def test_future_assignments_and_scoring_do_not_reach_entry(self):
        def build(change):
            prior = innings("A")
            prior["info"]["dates"] = ["2010-05-27"]
            m = innings("A")
            if change:
                for b in m["innings"][0]["overs"][15]["deliveries"]:
                    b.update(bowler="H", runs=dict(total=4, batter=4))
            games = [("a", prior), ("b", m)]
            choices = {
                r.mid: (r, labels) for r, labels in panel(games)[1][2018] if r.n == 15
            }
            return capture(games, choices)[0]["b"]

        x, y = build(False), build(True)
        self.assertNotEqual(x[2], y[2])
        self.assertFalse(np.array_equal(x[4], y[4]))
        for i in (0, 1, 3):
            np.testing.assert_array_equal(x[i], y[i])
        for a, b in zip(x[5], y[5], strict=True):
            np.testing.assert_array_equal(a, b)

    def test_order_preserves_aggregate(self):
        x = np.arange(20.0).reshape(5, 4)
        r = Start([100], 0, 0, x, None, ())
        self.assertEqual(len(set(map(tuple, ORDERS))), 120)
        for order in ORDERS:
            s = replace(r, ordered=x[order])
            np.testing.assert_array_equal(design(s, "B"), design(r, "B"))
            np.testing.assert_array_equal(
                design(s, "C")[5:].reshape(5, 4) + x.mean(0), x[order]
            )

    def test_ordered_wicket_stops_scoring_and_pair_turns_over(self):
        coef = np.zeros((7, 17))
        bias = np.full(7, -np.inf)
        skill = np.zeros((2, 4))
        bat = np.zeros((3, 2))

        def run():
            return simulate(
                event_table(*examples()),
                coef,
                bias,
                100,
                9,
                bat,
                np.zeros(3, dtype=int),
                0,
                np.array([[0, 1, 0, 1, 0], [1, 0, 1, 0, 1]]),
                skill,
                np.full((2, 61), 0.5),
            )

        bias[[0, 3]] = 0
        bat[:2, 0] = [1, -1]
        coef[3, 5] = 50
        # Batter zero hits only fours in overs 16/18/20; no strike swap on runs.
        np.testing.assert_array_equal(run(), np.full((2, 2), 72))
        bias[0] = -np.inf
        bias[5] = 0
        coef[3, 5] = 0
        skill[:, 0] = [1, -1]
        coef[3, 7] = 100
        np.testing.assert_array_equal(run(), [[120, 24], [0, 0]])
