import copy
import unittest
from collections import Counter

from depth_features import augment
from depth_ratings import RatingHistory, placebo
from depth_replay import context


def ball(bat, non, bruns, total=None, wide=False, repl=None, out=None):
    d = {
        "batter": bat,
        "non_striker": non,
        "bowler": "F",
        "runs": {"batter": bruns, "total": bruns if total is None else total},
    }
    if wide:
        d["extras"] = {"wides": 1}
        d["runs"].update(batter=0, extras=1, total=1)
    if repl:
        d["replacements"] = {"match": repl}
    if out:
        d["wickets"] = [{"player_out": out}]
    return d


def match(balls):
    return {
        "info": {"registry": {"people": {p: p.lower() for p in "ABCDEF"}}},
        "innings": [{"team": "X", "overs": [{"over": 0, "deliveries": balls}]}],
    }


def make_profiles():
    vals = [
        (0.05, 1, 0.1),
        (0.08, 1.2, 0.2),
        (0.45, 1.4, 0.3),
        (0.25, 1.6, 0.4),
        (0.28, 1.8, 0.5),
        (0.65, 0.8, 0.6),
    ]
    return {k: (r, p, s) for k, (r, p, s) in zip("abcdef", vals)}


class DepthTest(unittest.TestCase):
    def test_context_is_causal_and_tracks_state(self):
        xi = {"X": ["a", "b", "c", "d"]}
        original = copy.deepcopy(xi)
        repl = [{"team": "X", "in": "E", "out": "D"}]
        balls = [
            ball("A", "B", 1),
            ball("B", "A", 0, wide=True),
            ball("B", "A", 1),
            ball("A", "B", 0, repl=repl),
            ball("A", "B", 0, out="A"),
            ball("C", "B", 0),
        ]
        rows = list(context(match(balls), xi))
        same = copy.deepcopy(balls[:3]) + [
            ball("A", "B", 0),
            ball("A", "B", 0, out="A"),
            ball("C", "B", 0),
        ]
        clean = list(context(match(same), xi))
        self.assertEqual(rows[:3], clean[:3])
        for i in range(3, 6):
            self.assertEqual(rows[i][:3] + rows[i][4:], clean[i][:3] + clean[i][4:])
        self.assertEqual(
            (rows[0][3], rows[3][3], rows[4][3], rows[5][3]),
            (("c", "d"), ("c", "e"), ("c", "e"), ("e",)),
        )
        self.assertEqual(
            (rows[0][:3], rows[1][:3], rows[3][:3]),
            (("b", 0, 0), ("a", 1, 1), ("b", 1, 1)),
        )
        self.assertEqual(xi, original)

    def test_future_batting_order_does_not_leak(self):
        xi = {"X": ["a", "b", "c", "d"]}
        prefix = [ball("A", "B", 1), ball("B", "A", 1), ball("A", "B", 0, out="A")]
        first, second = [
            list(context(match(copy.deepcopy(prefix) + [ball(x, "B", 0)]), xi))
            for x in "CD"
        ]
        self.assertEqual(first[:3], second[:3])

    def test_profiles_rejects_same_day(self):
        history = RatingHistory()
        day = "2020-01-01"
        history.update(day, [("a", 1, 1, 10, 25, 1)])
        with self.assertRaises(ValueError):
            history.profiles(day)

    def test_placebo_preserves_roles_and_pace_safety_pairs(self):
        profiles = make_profiles()
        shuffled = placebo(profiles, 42)
        self.assertTrue(all(shuffled[pid][0] == p[0] for pid, p in profiles.items()))
        for stratum in {int(p[0] * 5) for p in profiles.values()}:
            pair = lambda ps: Counter(
                p[1:] for p in ps.values() if int(p[0] * 5) == stratum
            )
            self.assertEqual(pair(profiles), pair(shuffled))

    def test_augment_causality_and_depth_isolation(self):
        profiles = make_profiles()
        shuffled = placebo(profiles, 42)
        base = {"chase_required_runs_per_ball": 1.2}
        row = ("m", 2020, base, "a", 9, 11, 15, 1)
        extra = ("b", 4, 7, ("c", "e"), 0, 50)
        mid, year, features, y, team_runs = augment(row, extra, profiles, shuffled)
        self.assertEqual((mid, year, y, team_runs), ("m", 2020, 1, 50))
        for r, x in [(row[:-1] + (0,), extra), (row, extra[:5] + (99,))]:
            self.assertEqual(features, augment(r, x, profiles, shuffled)[2])
        altered = dict(profiles)
        altered["c"] = (0.45, 2.9, 0.3)
        newer = augment(row, extra, altered, placebo(altered, 42))[2]
        changed = {
            k for k in set(features) | set(newer) if features.get(k) != newer.get(k)
        }
        self.assertTrue(any(k.startswith("D:") for k in changed))
        self.assertTrue(all(k[0] in "DEHJ" for k in changed))


if __name__ == "__main__":
    unittest.main()
