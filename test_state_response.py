import unittest

import numpy as np

from over_scenarios import Prefix, panel
from state_response import ResponseHistory, cell, designs
from test_over import delivery
from test_over_scenarios import game


class ResponseTest(unittest.TestCase):
    def test_pressure_boundaries(self):
        s = Prefix(160)
        s.score = 120
        s.n = 15
        self.assertEqual(cell(s), (10, 8))
        s.score = 100
        self.assertEqual(cell(s), (11, 12))
        s.w = 4
        self.assertEqual(cell(s), (15, 12))
        s.target = None
        self.assertEqual(cell(s), (12, 0))

    def test_late_release_and_label_isolation(self):
        games = [
            (str(i), game(day))
            for i, day in enumerate(("2017-01-01", "2017-01-02", "2017-01-03"))
        ]
        games[0][1]["info"]["dates"].append("2017-01-02")
        h = ResponseHistory()
        rows = list(panel(games, h, strike=True, extension=h))
        self.assertEqual(h.cells[:, 0].sum(), 12)
        np.testing.assert_array_equal(rows[1][8], np.zeros((3, 6)))
        self.assertTrue(np.any(rows[2][8]))
        games[-1][1]["innings"][0]["overs"][6]["deliveries"] = [delivery("A", 6)]
        other = ResponseHistory()
        changed = list(panel(games, other, strike=True, extension=other))
        self.assertNotEqual(rows[-1][12], changed[-1][12])
        for before, after in zip(designs(rows), designs(changed), strict=True):
            np.testing.assert_array_equal(before, after)

    def test_peers_exclude_self_and_respect_phase(self):
        h = ResponseHistory()
        s = Prefix(None)
        for p in "ABCDEF":
            s.observe([delivery(p) for _ in range(6)])
        for i in range(4):
            h.update(game(f"2017-01-0{i+1}"))
        # Both players are early specialists; only A ever bowls in the middle.
        np.testing.assert_allclose(h.features(s, "A")[3], 0, atol=1e-12)
        self.assertNotEqual(h.features(s, "B")[3][0], 0)
        s.n = 15
        np.testing.assert_allclose(h.features(s, "B")[3], 0, atol=1e-12)
