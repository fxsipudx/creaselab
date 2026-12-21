import unittest
from dataclasses import replace
from datetime import date, timedelta

import numpy as np

from bowling_repeatability import Attempt, careers, contrast, fold, landmark, summarize
from test_deployment import innings


DAY = date(2019, 1, 1)


def spell(mid, offset, count, runs):
    day = DAY + timedelta(days=offset)
    return [Attempt(day, day, mid, 7, 0, (runs, 0))] * count


class RepeatabilityTests(unittest.TestCase):
    def test_distinct_blocks_and_followup_boundary(self):
        events = (
            spell("a", 0, 30, 1)
            + spell("a", 0, 6, 2)
            + spell("b", 365, 60, 3)
            + spell("c", 366, 6, 9)
        )
        b = landmark("ipl", "x", events, 30, DAY + timedelta(days=365))
        self.assertFalse(b.censored)
        self.assertEqual(b.settled, DAY + timedelta(days=365))
        np.testing.assert_array_equal(b.past, [1, 0])
        np.testing.assert_allclose(b.target, [2.9, 0])
        np.testing.assert_array_equal(b.later, [3, 0])
        self.assertTrue(landmark("ipl", "x", events[:36], 30, DAY).censored)

    def test_incomplete_followup_never_becomes_zero_performance(self):
        blocks = [
            landmark(
                "ipl",
                str(k),
                spell("a", 0, 60, 1) + spell("b", 1, k, 4) + spell("c", 366, 60, 2),
                60,
                DAY + timedelta(days=400),
            )
            for k in (0, 59, 60)
        ]
        self.assertIsNone(blocks[0].target)
        self.assertIsNone(blocks[1].settled)
        report = summarize(fold(blocks, 2019), 0)
        self.assertEqual(report["eligible"], 3)
        self.assertEqual(report["selection"]["no_later_match"]["count"], 1)
        self.assertEqual(report["selection"]["later_match"]["count"], 2)
        self.assertEqual(report["full"]["blocks"], 1)
        self.assertEqual(report["any"]["blocks"], 2)
        self.assertEqual(report["any"]["rmse"][0][0], 4.0)

    def test_late_settlement_and_target_changes_do_not_alter_predictions(self):
        end = DAY + timedelta(days=400)
        test = landmark(
            "ipl", "test", spell("a", 0, 60, 1) + spell("b", 1, 60, 2), 60, end
        )
        train = [
            replace(
                test,
                player=str(i),
                day=date(2018, 1, 1),
                settled=date(2018, 12, 31),
                past=np.array([i, 0]),
                target=np.array([i / 2, 0]),
            )
            for i in range(12)
        ]
        late = replace(train[0], player="late", settled=DAY, target=np.array([200, 0]))
        _, p, s, n = fold(train + [test], 2019)[0]
        _, q, t, m = fold(
            train + [late, replace(test, target=np.array([500, 0]))], 2019
        )[0]
        self.assertEqual(n, m)
        self.assertEqual(n, 12)
        np.testing.assert_allclose(s, [0.5, 0])
        np.testing.assert_array_equal(s, t)
        np.testing.assert_array_equal(p, q)

    def test_shared_player_draw_preserves_league_weights(self):
        errors = np.zeros((3, 5, 2))
        errors[:, 4, 0] = [1, 2, 6]
        result = contrast(errors, ["a", "a", "b"])
        self.assertEqual(result["change"][0][0], 3.0)
        self.assertEqual(result["low"][0][0], 1.5)
        self.assertEqual(result["high"][0][0], 6.0)

    def test_super_overs_excluded_and_same_day_norms_frozen(self):
        a, b = innings("A"), innings("A")
        b["info"]["registry"]["people"] = {
            p: p + "2" for p in b["info"]["registry"]["people"]
        }
        a["innings"].append(dict(a["innings"][0], super_over=True))
        history, _ = careers([("a", a), ("b", b)])
        self.assertEqual(len(history["A"]), 24)
        self.assertEqual(history["A"][0].residual, history["A2"][0].residual)
