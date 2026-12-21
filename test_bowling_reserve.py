import importlib.util
import unittest

import numpy as np

import cricket

if importlib.util.find_spec("catboost"):
    from bowling_reserve import allocate, snapshots


@unittest.skipUnless(importlib.util.find_spec("catboost"), "optional tree study")
class BowlingReserveTest(unittest.TestCase):
    def test_capacity_is_not_spent_twice(self):
        cap = np.array([0.0, 1.0, 3.0, 4.0])
        weight = np.array([100.0, 50.0, 1.0, 1.0])
        late = allocate(cap, weight, 5)
        np.testing.assert_allclose(late, [0, 1, 2, 2])
        middle = allocate(cap - late, weight, 9)
        np.testing.assert_allclose(late + middle, cap)

    def test_prefix_split_over_and_reset(self):
        day = "2023-04-02"
        people = {p: p for p in "ABC"}
        ratings = cricket.Ratings()
        for j, p in enumerate(people, 1):
            values = ratings.stats(p, 738000)
            values[1, :, 0] = 50
            values[1, :, 1] = j * 10
            ratings.players[p] = (738000, values)
        overs = [
            dict(over=i, deliveries=[dict(bowler=p) for _ in range(6)])
            for i, p in enumerate("ABABABA")
        ]
        overs[0]["deliveries"].insert(0, dict(bowler="C", extras={"wides": 1}))
        overs[5]["deliveries"].insert(0, dict(bowler="B", extras={"noballs": 1}))
        m = dict(
            info=dict(dates=[day], registry=dict(people=people)),
            innings=[dict(overs=overs), dict(overs=overs)],
        )
        before = list(snapshots(m, ratings))
        self.assertEqual([r[0] for r in before], ["break", "first6", "chase6"])
        np.testing.assert_allclose(before[1][1], -before[2][1])
        overs[6]["deliveries"][0]["bowler"] = "C"
        np.testing.assert_array_equal(before[1][1], list(snapshots(m, ratings))[1][1])
        overs[0]["deliveries"].pop(0)
        self.assertFalse(np.allclose(before[1][1], list(snapshots(m, ratings))[1][1]))
