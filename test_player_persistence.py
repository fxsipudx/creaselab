import unittest
from collections import Counter
from unittest.mock import patch

import numpy as np

from player_persistence import collect, gap_year, pairs, peers, season


class PersistenceTest(unittest.TestCase):
    def test_season_labels_and_missing_year(self):
        info = dict(dates=["2021-02-01"], season="2020/21")
        self.assertEqual(season("bbl", info), 2020)
        self.assertEqual(season("psl", info), 2021)
        self.assertEqual(pairs({("p", 2020): 1, ("p", 2022): 2}, 1), [])

    def test_gap_requires_complete_match_inside_window(self):
        gaps = {2024: ("2023-05-29", "2024-03-22")}
        self.assertEqual(gap_year(["2023-05-30", "2024-03-21"], gaps), 2024)
        self.assertIsNone(gap_year(["2023-05-29"], gaps))
        self.assertIsNone(gap_year(["2024-03-21", "2024-03-22"], gaps))

    def test_excludes_every_cell_of_focal_player(self):
        result = peers(
            ["A", "A", "A", "B"],
            ["p", "q", "p", "q"],
            np.array([[1, 3], [0, 2], [3, 4], [2, 2]]),
        )
        np.testing.assert_array_equal(result, [[0, 2], [4, 7], [0, 2], [0, 0]])

    def test_denominators_and_credit(self):
        def ball(n, **kwargs):
            return dict(batter="A", bowler="B", runs=dict(total=n, batter=n), **kwargs)

        deliveries = [
            ball(4, extras={"noballs": 1}),
            ball(4),
            ball(0, wickets=[dict(player_out="A", kind="run out")]),
            ball(0, wickets=[dict(player_out="A", kind="caught")]),
            ball(1),
            ball(4),
        ]
        deliveries[-1]["runs"]["non_boundary"] = True
        m = dict(
            info=dict(dates=["2024-04-01"], registry=dict(people={"A": "a", "B": "b"})),
            innings=[dict(overs=[dict(over=16, deliveries=deliveries)])],
        )
        with patch("player_persistence.matches", return_value=[("id", m)]):
            cells, _ = collect("ipl", {}, Counter(), set())
        self.assertEqual(list(cells["bowl"].values()), [[6, 5, 1, 1, 1, 2, 1, 0, 5]])
