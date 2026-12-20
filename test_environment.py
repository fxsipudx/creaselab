import unittest
import numpy as np

from environment_state import forecast, snapshot, snapshots
from environment_fit import evaluate


def game(i, year=2023):
    date = f"{year}-01-{i+1:02}"
    return dict(
        id=str(i),
        date=date,
        end=date,
        year=year,
        base={"venue": 1},
        x=[{"over": j // 6} for j in range(40)],
        y=np.ones((40, 3)) * i,
        legal=np.ones(40, dtype=int),
        pred=np.zeros((40, 3)),
        chase=np.arange(3),
    )


class EnvironmentTest(unittest.TestCase):
    def test_no_future_or_next_wide(self):
        g = game(1)
        g["legal"][[0, 19]] = 0
        before = snapshot(g, 3)
        self.assertEqual(before["n"], 19)
        g["y"][19:] += 10
        g["pred"][19:] += 3
        after = snapshot(g, 3)
        for k in ("delta", "early", "score", "wickets"):
            np.testing.assert_array_equal(before[k], after[k])
        self.assertNotEqual(before["target"][0], after["target"][0])
        np.testing.assert_array_equal(snapshot(g, 20)["target"], g["chase"])

    def test_prior_dates_only(self):
        gs = [game(i, 2022) for i in range(20)] + [game(21), game(22)]
        gs[-2]["end"] = gs[-1]["date"]
        rows = snapshots(gs, 20)
        dates = {g["id"]: g["end"] for g in gs}
        for r in rows:
            self.assertLess(dates[r["donor_id"]], r["date"])
        forecasts = evaluate(rows)
        self.assertEqual(len(forecasts), 2)
        gs[-1]["chase"] += 100
        self.assertEqual(evaluate(snapshots(gs, 20))[-1]["pred"], forecasts[-1]["pred"])

    def test_delivery_fit_year_cutoff(self):
        gs = [game(1, 2018), game(2, 2019), game(3, 2019)]
        forecast(gs)
        prior = gs[-1]["pred"].copy()
        gs[1]["y"] += 100
        forecast(gs)
        np.testing.assert_allclose(gs[-1]["pred"], prior)
