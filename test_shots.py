import unittest
from datetime import date, timedelta
import numpy as np
from shot_features import History
from shot_replay import historical

D0, D1 = "2020-01-01", "2020-01-02"


def lab(control="1"):
    return {
        "line": "ON_THE_STUMPS",
        "length": "FULL",
        "shot": "ON_DRIVE",
        "control": control,
        "ctrl": "1",
        "foot": "front foot",
        "variation": "stock",
    }


def records(control="1"):
    return [("bat", "bowl", 1, lab(control))]


def match(mid, dates):
    ball = {"batter": "A", "bowler": "B", "runs": {"batter": 1, "total": 1}}
    info = {"dates": dates, "registry": {"people": {"A": "a", "B": "b"}}}
    return mid, {
        "info": info,
        "innings": [{"overs": [{"over": 0, "deliveries": [ball]}]}],
    }


class TestHistory(unittest.TestCase):
    def test_zero_control_counts(self):
        h = History()
        h.update(D0, records("0"))
        vec, n = h.vector(D1, "bat", "bowl")
        self.assertEqual(vec.shape, (48,))
        self.assertGreater(n, 0)
        self.assertTrue(np.any(vec[29:35] < 0))

    def test_half_life_and_no_same_day(self):
        h = History()
        h.update(D0, records())
        with self.assertRaises(ValueError):
            h.vector(D0, "bat", "bowl")
        first = date(2020, 1, 2)
        later = first + timedelta(days=540)
        _, n1 = h.vector(first.isoformat(), "bat", "bowl")
        _, n2 = h.vector(later.isoformat(), "bat", "bowl")
        self.assertGreater(n1, 0)
        self.assertAlmostEqual(n2 / n1, 0.5, places=7)

    def test_control_flip_changes_only_control_slice(self):
        vectors = []
        for control in "01":
            h = History()
            h.update(D0, records(control))
            vectors.append(h.vector(D1, "bat", "bowl")[0])
        np.testing.assert_allclose(vectors[0][:29], vectors[1][:29])
        np.testing.assert_allclose(vectors[0][35:], vectors[1][35:])
        self.assertFalse(np.allclose(vectors[0][29:35], vectors[1][29:35]))

    def test_missing_ctrl_contributes_zero_n(self):
        label = lab()
        del label["ctrl"]
        h = History()
        h.update(D0, [("bat", "bowl", 1, label)])
        self.assertEqual(h.vector(D1, "bat", "bowl")[1], 0)


class TestHistorical(unittest.TestCase):
    def test_yields_expected_fields_per_ball(self):
        m = match("m", ["2020-01-01"])
        rows = list(historical([m], {("m", 1, 1, 1): lab()}))
        self.assertEqual(len(rows), 1)
        mid, day, bat, bowl, through, vec, n = rows[0]
        self.assertEqual((mid, str(day), bat, bowl), ("m", "2020-01-01", "a", "b"))
        self.assertEqual(vec.shape, (48,))
        self.assertEqual(n, 0)

    def overnight_rows(self, third_control="1"):
        matches = [
            match("m1", ["2020-01-01", "2020-01-02"]),
            match("m2", ["2020-01-02"]),
            match("m3", ["2020-01-03"]),
        ]
        labels = {(m, 1, 1, 1): lab() for m, _ in matches}
        labels[("m3", 1, 1, 1)] = lab(third_control)
        return list(historical(matches, labels))

    def test_overnight_completion_and_own_labels_do_not_leak(self):
        rows = self.overnight_rows()
        self.assertEqual(len(rows), 3)
        self.assertEqual([row[6] for row in rows[:2]], [0, 0])
        self.assertGreater(rows[2][6], 0)
        changed = self.overnight_rows("0")[2]
        np.testing.assert_allclose(rows[2][5], changed[5])
        self.assertAlmostEqual(rows[2][6], changed[6])


if __name__ == "__main__":
    unittest.main()
