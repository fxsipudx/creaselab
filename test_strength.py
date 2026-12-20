import math
import unittest
from strength import Strength
from strength_study import replay

SIGMA, DAY = 0.24, "2023-01-01"


def model(reset=0.5):
    return Strength(half_life=365.0, sigma=SIGMA, reset=reset)


def match(mid, dates):
    info = {"dates": dates, "teams": ["A", "B"], "outcome": {"winner": "A"}}
    return mid, {"info": info}


def text(day):
    return day.isoformat() if hasattr(day, "isoformat") else str(day)


def prob_a(row):
    return row["probs"]["dynamic"]


class StrengthTests(unittest.TestCase):
    def test_neutral_exact_update_uncertainty_reversal_and_rejection(self):
        s = model()
        mean0, var0 = s.prior(DAY, "A")
        self.assertAlmostEqual(mean0, 0.0)
        self.assertAlmostEqual(var0, SIGMA**2)
        self.assertAlmostEqual(s.predict(DAY, "A", "B"), 0.5)
        s.update(DAY, "A", "B")
        mean, var = s.prior(DAY, "A")
        expected = SIGMA**2 * math.sqrt(2 / math.pi) / math.sqrt(1 + 2 * SIGMA**2)
        self.assertAlmostEqual(mean, expected)
        self.assertLess(var, var0)
        fwd = s.predict("2023-01-02", "A", "B")
        rev = s.predict("2023-01-02", "B", "A")
        self.assertGreater(fwd, 0.5)
        self.assertLess(rev, 0.5)
        for day in (DAY, "2022-12-31"):
            with self.assertRaises((ValueError, AssertionError)):
                s.predict(day, "A", "B")

    def test_decay_and_reset(self):
        s = model()
        s.update(DAY, "A", "B")
        early = s.prior("2023-01-02", "A")[0]
        late = s.prior("2023-12-31", "A")[0]
        self.assertLess(abs(late), abs(early))
        reset, full = model(0.5), model(1.0)
        for m in (reset, full):
            m.update("2024-12-31", "A", "B")
        full_mean = full.prior("2025-01-01", "A")[0]
        self.assertAlmostEqual(reset.prior("2025-01-01", "A")[0] / full_mean, 0.5)


class ReplayTests(unittest.TestCase):
    def test_overlapping_matches(self):
        rows = replay(
            [
                match(1, ["2023-01-01", "2023-01-02"]),
                match(2, ["2023-01-02"]),
                match(3, ["2023-01-03"]),
            ]
        )
        self.assertEqual(len(rows), 3)
        for row in rows:
            self.assertLess(text(row["through"]), text(row["date"]))
        probs = [prob_a(row) for row in rows]
        self.assertAlmostEqual(probs[0], 0.5)
        self.assertAlmostEqual(probs[1], 0.5)
        self.assertGreater(probs[2], 0.5)
