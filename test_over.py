import unittest

import numpy as np

from over_data import History, candidates, charge, examples, stream
from over_study import softmax


def delivery(bowler, runs=1):
    return dict(
        batter="X", non_striker="Y", bowler=bowler, runs=dict(total=runs, batter=runs)
    )


def match(day):
    overs = [dict(deliveries=[delivery(p) for _ in range(6)]) for p in "ABABABA"]
    return dict(
        info=dict(dates=[day], registry=dict(people={p: p for p in "ABCDXY"})),
        innings=[dict(overs=overs)],
    )


class OverTest(unittest.TestCase):
    def test_future_bowler_and_partial_over_only_change_labels(self):
        m = match("2023-01-01")
        old = next(examples("m", m, History()))
        m["innings"][0]["overs"][6]["deliveries"] = [delivery("C", 4), delivery("D", 6)]
        new = next(examples("m", m, History()))
        np.testing.assert_array_equal(old[1], new[1])
        np.testing.assert_array_equal(old[2], new[2])
        self.assertEqual(old[3:], (0, 6.0, 0))
        self.assertEqual(new[3:], (1, 4.0, 0))

    def test_extras_departure_and_split_over(self):
        self.assertEqual(
            candidates({"A": [0, 2, 4, 6], "B": [7], "C": [7]}, {"B", "C"}), [None]
        )
        m = match("2023-01-01")
        ds = m["innings"][0]["overs"][5]["deliveries"]
        ds.insert(
            0, dict(delivery("B", 0), extras={"wides": 2}, runs=dict(total=2, batter=0))
        )
        ds[-1]["wickets"] = [dict(kind="run out", player_out="Y")]
        self.assertEqual(charge(ds[0]), (2, 0))
        self.assertEqual(charge(ds[-1]), (1, 0))
        state = next(examples("m", m, History()))[1]
        np.testing.assert_array_equal(state[8:11], [1, 0, 36])

    def test_no_same_day_history(self):
        games = [
            (str(i), match(day))
            for i, day in enumerate(("2023-01-01", "2023-01-01", "2023-01-02"))
        ]
        a, b, c = list(stream(games))
        np.testing.assert_array_equal(a[3], b[3])
        self.assertGreater(c[3][0, 5], 0)

    def test_probabilities_normalize_per_decision(self):
        p = softmax(np.array([1000.0, -1.0, -1.0, -1000.0]), np.array([0, 1, 3]))
        np.testing.assert_allclose(p, [1, 0.5, 0.5, 1])
