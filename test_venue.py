import unittest
from datetime import date, timedelta
import numpy as np
from venue import Venue, canonical

HOT, COLD = "Hot Park", "Cold Park"

def mk(day, venue, runs, dates=None):
    if not isinstance(day, str): day = day.isoformat()
    over = {"over": 0, "deliveries": [{"runs": {"total": r}} for r in runs]}
    return {"info": {"dates": dates or [day], "venue": venue}, "innings": [{"overs": [over]}]}

class TestVenue(unittest.TestCase):
    def base(self): return np.full((2, 3, 9), 1 / 9., dtype=float)

    def trained(self, start, hot=HOT, cold=COLD, n=40):
        v = Venue()
        for i in range(n):
            d = start + timedelta(days=2 * i)
            v.update(mk(d, hot, [4] + [0] * 5))
            v.update(mk(d + timedelta(days=1), cold, [0] * 6))
        return v

    def effect(self, v, venue, when="2025-01-01"):
        return v.adjust({"date": when, "venue": venue}, self.base())

    def test_canonical_aliases_and_mumbai_names(self):
        self.assertEqual(canonical("Feroz Shah Kotla, Delhi"), "Arun Jaitley Stadium")
        self.assertEqual(canonical("Arun Jaitley Stadium"), "Arun Jaitley Stadium")
        self.assertNotEqual(canonical("Wankhede Stadium, Mumbai"), canonical("Brabourne Stadium, Mumbai"))

    def test_alias_history_is_used(self):
        v = self.trained(date(2024, 1, 1), hot="Feroz Shah Kotla, Delhi")
        out = self.effect(v, "Arun Jaitley Stadium", "2024-04-01")
        self.assertGreater(out[0, 0, 4], 1 / 9.)

    def test_mumbai_grounds_are_not_conflated(self):
        v = self.trained(date(2024, 1, 1), hot="Wankhede Stadium, Mumbai")
        out = self.effect(v, "Brabourne Stadium, Mumbai", "2024-04-01")
        np.testing.assert_array_equal(out, self.base())

    def test_boundary_effect_is_first_innings_over_zero_only(self):
        b = self.base(); out = self.effect(self.trained(date(2024, 1, 1)), HOT, "2024-04-01")
        self.assertEqual(out.shape, (2, 3, 9)); self.assertTrue(np.allclose(out.sum(axis=2), 1.0))
        self.assertGreater(out[0, 0, 4], b[0, 0, 4])
        np.testing.assert_allclose(out[0, 1:], b[0, 1:], atol=1e-15, rtol=0)
        np.testing.assert_allclose(out[1], b[1], atol=1e-15, rtol=0)

    def test_unseen_venue_is_exactly_unchanged(self):
        b = self.base(); out = self.effect(self.trained(date(2024, 1, 1)), "Never Seen", "2024-04-01")
        np.testing.assert_array_equal(out, b)

    def test_same_day_overnight_and_future_history_raise(self):
        v = Venue(); v.update(mk("2024-04-01", HOT, [4] + [0] * 5))
        v.update(mk("2024-04-30", HOT, [0] * 6, dates=["2024-04-30", "2024-05-01"]))
        with self.assertRaises(ValueError): v.adjust({"date": "2024-05-01", "venue": HOT}, self.base())
        with self.assertRaises(ValueError): v.adjust({"date": "2024-04-29", "venue": HOT}, self.base())

    def test_more_evidence_overcomes_prior(self):
        small = self.effect(self.trained(date(2024, 10, 1), n=1), HOT, "2024-10-10")[0, 0, 4]
        large = self.effect(self.trained(date(2024, 7, 15), n=40), HOT, "2024-10-10")[0, 0, 4]
        self.assertGreater(large, small)

    def test_decay_and_no_mutation_after_distant_lookup(self):
        f = {"date": "2025-01-01", "venue": HOT}
        vo = self.trained(date(2015, 1, 1)); vr = self.trained(date(2024, 10, 1))
        old = vo.adjust(f, self.base()); recent = vr.adjust(f, self.base())
        self.assertGreater(recent[0, 0, 4], old[0, 0, 4])
        b = self.base(); original = b.copy(); first = vo.adjust(f, b).copy(); second = vo.adjust(f, b)
        np.testing.assert_array_equal(b, original); np.testing.assert_array_equal(first, second)

if __name__ == "__main__": unittest.main()
