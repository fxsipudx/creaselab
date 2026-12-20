import copy, math, unittest

from innings_model import predict
from innings_data import replay
from cricket import load, fixture

X = [i / 17.0 for i in range(17)]


def close(a, b):
    if isinstance(a, dict):
        return a.keys() == b.keys() and all(close(a[k], b[k]) for k in a)
    if isinstance(a, (list, tuple)):
        return len(a) == len(b) and all(close(x, y) for x, y in zip(a, b))
    numeric = isinstance(a, (int, float)) and not isinstance(a, bool)
    return math.isclose(a, b, rel_tol=1e-9, abs_tol=1e-9) if numeric else a == b


def base(day, teams):
    return {
        "date": day,
        "first": "A",
        "teams": list(teams),
        "x": X[:],
        "par": 165,
        "eligible": True,
    }


def train_rows():
    rows = []
    for i in range(200):
        s = 125 + i % 80
        z = ((37 * i) % 101) / 100
        r = base("2020-04-01", ["A", "B"])
        r.update(score=s, w1=s % 11, w2=(s + 3 * i) % 11, y=int(z < (s - 120) / 90))
        rows.append(r)
    return rows


class PredictTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.train = train_rows()
        cls.test = [base("2021-04-01", ["A", "B"]), base("2021-04-01", ["B", "A"])]
        cls.pred = predict(copy.deepcopy(cls.train), copy.deepcopy(cls.test))

    def test_schema_distributions(self):
        need = {
            "normal",
            "quantile",
            "sd",
            "q10grid",
            "chase_curve",
            "w1_probs",
            "w2_probs",
        }
        self.assertEqual(len(self.pred), 2)
        for p in self.pred:
            self.assertLessEqual(need, p.keys())
            self.assertGreater(p["sd"], 0)
            self.assertTrue(all(0 < p[k] < 1 for k in ("normal", "quantile")))
            q = p["q10grid"]
            self.assertEqual(len(q), 10)
            self.assertTrue(
                q[0] < q[-1]
                and all(math.isfinite(v) for v in q)
                and all(a <= b for a, b in zip(q, q[1:]))
            )
            vals = [
                v for _, v in sorted((float(k), v) for k, v in p["chase_curve"].items())
            ]
            self.assertGreater(len(vals), 1)
            self.assertTrue(all(0 <= v <= 1 for v in vals))
            self.assertTrue(all(a > b for a, b in zip(vals, vals[1:])))
            for k in ("w1_probs", "w2_probs"):
                self.assertEqual(len(p[k]), 11)
                self.assertTrue(all(0 <= v <= 1 for v in p[k]))
                self.assertAlmostEqual(sum(p[k]), 1.0, places=8)

    def test_team_list_symmetry(self):
        for k in ("normal", "quantile"):
            self.assertAlmostEqual(self.pred[0][k], 1 - self.pred[1][k], places=7)
        for k in ("sd", "q10grid", "chase_curve", "w1_probs", "w2_probs"):
            self.assertTrue(close(self.pred[0][k], self.pred[1][k]))

    def test_test_row_outcome_and_score_are_ignored(self):
        dirty = copy.deepcopy(self.test)
        dirty[0].update(score=204, w1=0, w2=10, y=0)
        dirty[1].update(score=125, w1=10, w2=0, y=1)
        self.assertTrue(close(self.pred, predict(copy.deepcopy(self.train), dirty)))


class ReplayTest(unittest.TestCase):
    def test_causal_same_day_replay_and_fixture_target(self):
        matches = load("ipl_json.zip")[:15]
        rows, no_target = replay(matches, target=None)
        self.assertEqual(len(rows), 15)
        self.assertIsNone(no_target)
        same_day = next(
            (i for i in range(1, 15) if rows[i]["date"] == rows[i - 1]["date"]), None
        )
        self.assertIsNotNone(same_day)
        prefix, _ = replay(matches[: same_day + 1], target=None)
        self.assertTrue(close(prefix, rows[: same_day + 1]))
        target = fixture(matches[-1][1])
        prior, target_row = replay(matches, target=copy.deepcopy(target))
        self.assertTrue(close(prior, rows[:-1]))
        self.assertTrue(all(r["date"] < target_row["date"] for r in prior))
        self.assertTrue(all(r["through"] < r["date"] for r in prior))
        self.assertEqual(rows[-1]["x"], target_row["x"])
        for key in ("first", "teams", "date"):
            self.assertEqual(target_row[key], rows[-1][key])
        for k in ("score", "w1", "w2", "y"):
            self.assertNotIn(k, target_row)


if __name__ == "__main__":
    unittest.main()
