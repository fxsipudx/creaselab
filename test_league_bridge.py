import unittest

import numpy as np

from league_bridge import Entry, bridge, clustered, cohort, design
from test_deployment import innings


class BridgeTests(unittest.TestCase):
    def test_cap_and_short_careers(self):
        games = []
        for day in ("2017-04-01", "2017-04-08", "2017-04-15", "2018-04-01"):
            m = innings("A")
            m["info"]["dates"] = [day]
            games.append((day, m))
        early = cohort(games[:3])
        full = cohort(games)
        self.assertEqual(full["A"].attempts, 60)
        self.assertEqual(full["G"].attempts, 3)
        self.assertEqual(early, full)
        # A's second spell in match three (over seven) reaches attempt 60.
        for o in games[2][1]["innings"][0]["overs"][7:]:
            for b in o["deliveries"]:
                b["runs"] = dict(total=6, batter=6)
        self.assertEqual(cohort(games)["A"], early["A"])

    def test_no_current_year_labels_and_unseen_league_fallback(self):
        entries = [
            Entry(f"{y}-01-01", 20, v)
            for y, v in [(2015, 2), (2016, -5), (2018, 6), (2018, -1), (2019, 0)]
        ]
        stats = np.zeros((5, 4, 3, 3))
        stats[:2, 0, 0] = [[100, 4, 2], [100, -10, 0]]
        stats[2:, 1, 2] = [50, 5, 1]
        a, annual = bridge(entries, stats)
        entries[2].residual = 500
        b, _ = bridge(entries, stats)
        np.testing.assert_array_equal(a[:4], b[:4])
        self.assertNotEqual(a[4, 2], b[4, 2])
        np.testing.assert_array_equal(a[0], 0.0)
        self.assertEqual(annual[2018]["train"], 2)
        self.assertEqual(len(set(annual[2018]["slopes"][1:])), 1)
        self.assertNotEqual(*annual[2018]["slopes"][:2])

    def test_experience_excludes_performance_and_rate_scales_add(self):
        stats = np.zeros((2, 4, 3, 3))
        stats[:, 0, 0] = [60, -3, 1]
        stats[:, 1, 1] = [40, 7, 2]
        stats[1, 0, 0, 1] = 3
        x, p, h = design(stats)
        np.testing.assert_array_equal(x[0], x[1])
        np.testing.assert_allclose(p[:, -1], [0.2, 0.5])
        np.testing.assert_allclose(p[:, -1], 2 * h[:, -4:].sum(axis=1))
        stats[:, :, :, 2] = 1000
        np.testing.assert_array_equal(design(stats)[2], h)

    def test_player_cluster_spans_years(self):
        a = np.array([4.0, 1.0])
        b = np.array([1.0, 4.0])
        rows = [
            (2024, "m", "A", a),
            (2025, "n", "A", a),
            (2025, "n", "B", b),
            (2026, "o", "A", b),
        ]
        result = clustered(rows, True)
        self.assertEqual(result["units"], 2)
        self.assertEqual(result["without2026"], [0.0])
        np.testing.assert_allclose(result["change"], [1.0])
