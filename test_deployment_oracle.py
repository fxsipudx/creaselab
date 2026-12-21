import unittest

import numpy as np

from deployment import panel
from deployment_oracle import assignments, build, complete, next_only
from test_deployment import innings


class OracleTests(unittest.TestCase):
    def test_only_revealed_assignments_change_features(self):
        def replay(first="A", later="B", runs=1):
            prior = innings("A")
            prior["info"]["dates"] = ["2010-05-27"]
            current = innings(first)
            current["info"]["dates"] = ["2011-05-27"]
            for b in current["innings"][0]["overs"][7]["deliveries"]:
                b["bowler"] = later
                b["runs"] = dict(total=runs, batter=runs)
            matches = [("a", prior), ("b", current)]
            records, _ = assignments(matches, {})
            panels = build(matches, records)
            return panels["full"][2011][0], panels["next"][2011][0]

        base, short = replay()
        changed, _ = replay(runs=4)
        self.assertNotEqual(base.outcome, changed.outcome)
        np.testing.assert_array_equal(base.blocks[-1][0], changed.blocks[-1][0])
        later, later_short = replay(later="H")
        np.testing.assert_array_equal(short.blocks[-1][0], later_short.blocks[-1][0])
        self.assertFalse(np.array_equal(base.blocks[-1][0][3], later.blocks[-1][0][3]))
        _, first = replay(first="G")
        np.testing.assert_array_equal(short.blocks[-1][0][:2], first.blocks[-1][0][:2])
        self.assertFalse(np.array_equal(short.blocks[-1][0][2], first.blocks[-1][0][2]))

    def test_no_padding_and_extra_player(self):
        row, labels = panel([("m", innings("A"))])[1][2018][0]
        self.assertIsNone(complete(row, labels[:-1]))
        names, counts = complete(row, ("sub", *labels[1:]))
        np.testing.assert_array_equal(counts[names.index("sub")], [1, 0])
        quota = row.quota.copy()
        names, counts = next_only(row, np.zeros((16, 2)), "sub")
        np.testing.assert_array_equal(counts[names.index("sub")], [1, 0])
        np.testing.assert_array_equal(counts.sum(axis=0), [9, 5])
        np.testing.assert_array_equal(row.quota, quota)
        with self.assertRaises(ValueError):
            next_only(row, np.zeros((16, 2)), "F")
