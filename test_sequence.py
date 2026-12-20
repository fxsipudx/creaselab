import unittest
from sequence_data import events
from sequence_features import features

L = {"length": "FULL", "line": "LEG", "variation": "stock"}


def ball(total=0, wide=False):
    d = {"batter": "A", "bowler": "B", "runs": {"total": total}}
    if wide:
        d["extras"] = {"wides": 1}
    return d


def game(first):
    overs = [{"over": 0, "deliveries": first}, {"over": 1, "deliveries": [ball()]}]
    m = {
        "info": {"dates": ["2021-04-01"], "registry": {"people": {"A": "a", "B": "b"}}},
        "innings": [
            {"team": "X", "overs": overs},
            {"team": "Y", "overs": [{"over": 0, "deliveries": [ball()]}]},
        ],
    }
    return [("m", m)]


def labels(first="FULL", wide=False):
    d = {
        ("m", 1, 1, 1): {**L, "length": first},
        ("m", 1, 2, 1): dict(L),
        ("m", 2, 1, 1): dict(L),
    }
    if wide:
        d[("m", 1, 1, 3)] = dict(L)
    return d


def part(f, p):
    if hasattr(f, "items"):
        return {k: v for k, v in f.items() if k.startswith(p)}
    return sorted(x for x in f if x.startswith(p))


class SequenceTest(unittest.TestCase):
    def vectors(self, ms, ll):
        return [features(e) for e in events(ms, ll)]

    def test_first_ball_does_not_leak_into_own_features(self):
        bf = self.vectors(game([ball()]), labels())
        for mm, ll in ((game([ball()]), labels("SHORT")), (game([ball(4)]), labels())):
            got = self.vectors(mm, ll)
            self.assertEqual(bf[0], got[0])
            self.assertNotEqual(bf[1], got[1])

    def test_wide_ordinal_missing_label_and_token_order(self):
        ev = list(events(game([ball(), ball(1, True), ball(2)]), labels(wide=True)))
        self.assertEqual(ev[0]["ordinal"], 1)
        self.assertIn(3, [x["ordinal"] for x in ev])
        third = next(x for x in ev if x["ordinal"] == 3)
        h = third["history"]
        self.assertEqual(len(h), 2)
        self.assertEqual(h[0], ("FULL", "LEG", "stock", "dot", "b"))
        self.assertEqual(h[1][3], "illegal")
        self.assertEqual(third["targets"], L)
        self.assertEqual(h[1][0], "?")
        self.assertEqual(h[1][4], "b")

    def test_previous_over_and_new_innings_reset(self):
        ll = labels()
        ll[("m", 1, 1, 2)] = dict(L)
        ev = list(events(game([ball(), ball(1)]), ll))
        self.assertIsInstance(ev[2]["previous"], tuple)
        self.assertEqual(
            ev[2]["previous"],
            (
                ("FULL", "LEG", "stock", "dot", "b"),
                ("FULL", "LEG", "stock", "rotate", "b"),
            ),
        )
        self.assertFalse(ev[3]["history"])
        self.assertFalse(ev[3]["previous"])

    def test_history_order(self):
        ev = dict(list(events(game([ball()]), labels()))[1])
        h = (
            ("FULL", "LEG", "stock", 0, "b"),
            ("FULL", "LEG", "stock", 1, "b"),
            ("FULL", "LEG", "stock", 2, "b"),
        )
        f = features({**ev, "history": h})
        g = features({**ev, "history": h[::-1]})
        self.assertTrue(part(f, "U:") and part(f, "C:"))
        self.assertEqual(part(f, "U:"), part(g, "U:"))
        self.assertNotEqual(part(f, "C:"), part(g, "C:"))


if __name__ == "__main__":
    unittest.main()
