import importlib.util
import unittest

import numpy as np

if importlib.util.find_spec("catboost"):
    from architecture_remaining import examples
    from architecture_study import design, report


@unittest.skipUnless(importlib.util.find_spec("catboost"), "optional CatBoost study")
class ArchitectureTest(unittest.TestCase):
    def test_future_categories_and_outcomes_do_not_change_design(self):
        rows = [
            (str(i), year, {"batter_A": 1}, "A", 1, 0, 0, 0)
            for i, year in enumerate((2020, 2021, 2023))
        ]
        train, val, tr, va = design(rows, 2021, 2023)
        rows[1] = ("1", 2021, {"batter_A": 1, "venue_new": 1}, "A", 1, 0, 0, 4)
        other, changed, _, _ = design(rows, 2021, 2023)
        np.testing.assert_array_equal(tr, [0])
        np.testing.assert_array_equal(va, [1])
        np.testing.assert_array_equal(train.toarray(), other.toarray())
        np.testing.assert_array_equal(val.toarray(), changed.toarray())

    def test_remaining_excludes_next_delivery(self):
        g = dict(year=2024, base={}, legal=np.ones(20), y=np.ones((20, 3)))
        g["legal"][0] = 0
        _, x, y = next(examples([g], 3))
        g["y"][-1] = [6, 1, 0]
        _, new, target = next(examples([g], 3))
        self.assertEqual(x, new)
        self.assertEqual((y, target), (1, 6))

    def test_report_uses_attempt_weights(self):
        rows = [("z", 2023), ("a", 2024), ("z", 2023)]
        p = np.array(
            [[0.8, 0.05, 0.05, 0.05, 0.05], [0.2] * 5, [0.4, 0.1, 0.2, 0.2, 0.1]]
        )
        _, m = report(
            rows, np.arange(3), {"trees": p, "logit": p}, np.zeros(3, dtype=int)
        )
        self.assertAlmostEqual(
            m["scores"]["loss"]["means"]["trees"], -np.log(0.8 * 0.2 * 0.4) / 3
        )
