import unittest
import numpy as np
from profiles import Profiles
from delivery_data import dataset

REC = ("a1", "b1", 0, 1, "V", 0, 4)


def match(dates, over=0, total=4):
    ball = {"batter": "A", "bowler": "B", "runs": {"total": total}}
    info = {
        "dates": dates,
        "venue": "V",
        "registry": {"people": {"A": "a1", "B": "b1"}},
    }
    return {
        "info": info,
        "innings": [{"overs": [{"over": over, "deliveries": [ball]}]}],
    }


def matches(total3=4):
    return [
        ("m1", match(["2023-01-01", "2023-01-02"])),
        ("m2", match(["2023-01-02"])),
        ("m3", match(["2023-01-03"], over=16, total=total3)),
    ]


class TestProfiles(unittest.TestCase):
    def test_zero_debut(self):
        v = Profiles().vector("2023-01-01", "zz", 0, 0)
        self.assertEqual(v.shape, (12,))
        self.assertFalse(np.any(v))

    def test_role_separation(self):
        p = Profiles()
        p.update("2023-01-02", [REC])
        v = lambda pid, role: p.vector("2023-01-03", pid, role, 0)
        self.assertTrue(np.any(v("a1", 0)))
        self.assertFalse(np.any(v("a1", 1)))
        self.assertFalse(np.any(v("b1", 0)))
        self.assertTrue(np.any(v("b1", 1)))

    def test_decay(self):
        p = Profiles()
        p.update("2023-01-01", [REC])
        n = lambda d: np.linalg.norm(p.vector(d, "a1", 0, 0))
        self.assertGreater(n("2023-01-02"), n("2023-03-02"))

    def test_nonmutation(self):
        p = Profiles()
        recs = [REC]
        p.update("2023-01-01", recs)
        v0 = p.vector("2023-01-02", "a1", 0, 0).copy()
        p.vector("2023-01-02", "a1", 0, 0)[:] = 0.0
        self.assertTrue(np.array_equal(p.vector("2023-01-02", "a1", 0, 0), v0))
        self.assertEqual(recs, [REC])

    def test_stale_day_raises(self):
        p = Profiles()
        p.update("2023-01-02", [REC])
        with self.assertRaises(ValueError):
            p.vector("2023-01-02", "a1", 0, 0)


class TestDataset(unittest.TestCase):
    def test_unseen_same_day_overnight(self):
        rows = list(dataset(matches()))
        self.assertEqual([r["id"] for r in rows], ["m1", "m2", "m3"])
        self.assertEqual([r["unseen"] for r in rows], [True, True, False])
        self.assertEqual(
            [r["date"] for r in rows], ["2023-01-01", "2023-01-02", "2023-01-03"]
        )
        self.assertEqual(rows[2]["through"], "2023-01-02")
        self.assertTrue(
            all(r["batvec"].shape == r["bowlvec"].shape == (12,) for r in rows)
        )

    def test_outcome_does_not_change_features(self):
        a, b = list(dataset(matches(4)))[2], list(dataset(matches(6)))[2]
        self.assertNotEqual(a["y"], b["y"])
        for k in ("batvec", "bowlvec", "style", "pair", "context", "unseen"):
            self.assertEqual(repr(a[k]), repr(b[k]), k)


if __name__ == "__main__":
    unittest.main()
