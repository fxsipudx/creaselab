import unittest
from copy import deepcopy
import numpy as np
from cricket import load, fixture
from resource_replay import replay
from resource_value import Resource, transitions, prices, added


def table():
    b, w = np.indices((121, 11))
    return b * np.maximum(10 - w, 0) / 100.0


def ball(runs=0, wide=0, noball=0, kind=None):
    x = wide + noball
    d = {
        "batsman": "A",
        "non_striker": "B",
        "bowler": "C",
        "runs": {"batsman": runs - x, "extras": x, "total": runs},
    }
    if x:
        d["extras"] = {k: v for k, v in [("wides", wide), ("noballs", noball)] if v}
    if kind:
        d["wickets"] = [{"player_out": "A", "kind": kind, "fielders": []}]
    return d


def match():
    overs = []
    for n in range(20):
        ds = [ball() for _ in range(6)]
        if n == 0:
            ds.insert(0, ball(1, wide=1))
        if n == 1:
            ds.insert(2, ball(1, noball=1))
        if n == 2:
            ds[0] = ball(kind="retired hurt")
        if n == 3:
            ds[0] = ball(kind="run out")
        overs.append({"over": n, "deliveries": ds})
    return {
        "info": {"outcome": {}, "overs": 20, "match_type": "T20"},
        "innings": [
            {"team": "X", "overs": overs},
            {"team": "Y", "overs": [], "target": {"overs": 20, "runs": 3}},
        ],
    }


class ResourceTest(unittest.TestCase):
    def test_shrinkage150_monotonic_and_bounds(self):
        rows = [(1, 9, 0, 0, 1), (1, 9, 1, 0, 0), (1, 9, 0, 1, 0)]
        r = Resource()
        r.update(rows)
        v = r.table()
        self.assertIsInstance(v, np.ndarray)
        self.assertEqual(v.shape, (121, 11))
        self.assertAlmostEqual(v[1, 9], 0.5, delta=1e-8)
        self.assertTrue(np.allclose(v[0], 0) and np.allclose(v[:, 10], 0))
        self.assertTrue(np.all(np.diff(v, axis=0) >= -1e-9))
        self.assertTrue(np.all(np.diff(v, axis=1) <= 1e-9))

    def test_prices(self):
        v = table()
        rows = [(40, 2, 1, 0, 0), (7, 8, 0, 0, 0), (1, 5, 1, 1, 0)]
        np.testing.assert_allclose(prices(rows, v), [0.39, 0.07, 0], atol=1e-12)

    def test_added_telescopes_with_illegal_ball(self):
        v = table()
        rows = [(3, 0, 1, 0, 0), (2, 0, 0, 0, 1), (2, 0, 1, 1, 0), (1, 1, 1, 0, 2)]
        got = added(rows, v)
        np.testing.assert_allclose(got, [-0.1, 1, -0.11, 1.91], atol=1e-12)
        self.assertAlmostEqual(float(np.sum(got)), 3 - v[3, 0], delta=1e-12)


class TransitionsTest(unittest.TestCase):
    def test_valid_cricsheet_rows(self):
        rows = transitions(match())
        self.assertEqual(len(rows), 122)
        self.assertEqual(sum(r[2] for r in rows), 120)
        self.assertEqual(rows[0], (120, 0, 0, 0, 1))
        self.assertEqual(rows[1], (120, 0, 1, 0, 0))
        self.assertIn((112, 0, 0, 0, 1), rows)
        self.assertIn((108, 0, 1, 0, 0), rows)
        self.assertIn((102, 0, 1, 1, 0), rows)
        self.assertIn((101, 1, 1, 0, 0), rows)
        self.assertEqual(rows[-1], (1, 1, 1, 0, 0))

    def test_rejects_incomplete_matches(self):
        short = deepcopy(match())
        short["info"]["overs"] = short["innings"][1]["target"]["overs"] = 19
        short["innings"][0]["overs"].pop()
        dls = deepcopy(match())
        dls["info"]["outcome"] = {"method": "D/L"}
        early = deepcopy(match())
        del early["innings"][0]["overs"][-1]["deliveries"][-1]
        for bad in (short, dls, early):
            self.assertFalse(transitions(bad))


class ReplayTest(unittest.TestCase):
    def test_season_freeze_and_forecast_replay(self):
        ms = load("ipl_json.zip")
        ys = [int(m["info"]["dates"][0][:4]) for _, m in ms]
        p = ms[: ys.index(2011) + 1]
        target = fixture(p[-1][1])
        rows, _, audits = replay(p)
        _, query, _ = replay(p, target=target)
        np.testing.assert_array_equal(rows[-1]["dynamic"], query["dynamic"])
        self.assertLess(audits[2010]["through"], "2010")
        self.assertLess(audits[2011]["through"], "2011")
        self.assertFalse(np.array_equal(query["fixed"], query["dynamic"]))


if __name__ == "__main__":
    unittest.main()
