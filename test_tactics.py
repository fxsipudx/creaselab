import itertools
import unittest
from unittest.mock import patch

from tactics import advise, rotation
from tactical_choice import forecast
from tactical_rotation import plans
from test_over import match


class Model:
    league = "bbl"
    year = 2026

    @staticmethod
    def predict(state):
        return 0.4 + 0.05 * state["wickets"] - 0.002 * state["score"]


def fixture():
    return dict(
        league="bbl",
        date="2026-12-21",
        score=85,
        wickets=4,
        target=150,
        limit=120,
        completed=10,
        overs=[[p] for p in "ABCDEBCDEA"],
        eligible=list("ABCDE"),
        strike=["A", "B"],
        surge="unused",
        penalty_outside=5,
    )


class TacticalTest(unittest.TestCase):
    def test_both_sides_same_state(self):
        r = advise(fixture(), Model())
        self.assertEqual(r["batting"]["pace_target"], 7)
        self.assertEqual(r["bowling"]["blocked_last"], ["A"])
        self.assertAlmostEqual(r["sensitivity"]["local_runs_per_wicket"], 25)
        self.assertEqual(r["scenarios"]["start_11"]["max_coverage_next"], ["B"])
        self.assertEqual(r["scenarios"]["start_11"]["next_outside_cap"], 2)
        self.assertEqual(r["scenarios"]["start_12"]["next_outside_cap"], 5)
        self.assertEqual(r["next_over_if_no_wickets"][1]["still_needed"], 59)

    def test_unknown_and_illegal(self):
        r = advise(dict(fixture(), surge="unknown"), Model())
        self.assertIsNone(r["scenarios"]["unknown"]["next_outside_cap"])
        self.assertNotIn("early_use_tiebreak", r["scenarios"]["unknown"])
        for change in [
            dict(cannot_bowl=["C"]),
            dict(surge=9),
            dict(limit=114),
            dict(eligible=["A", "B"]),
            dict(score=150),
            dict(wickets=10),
        ]:
            with self.assertRaises(ValueError):
                advise(dict(fixture(), **change), Model())

    def test_tiebreak_is_not_a_unique_recommendation(self):
        r = rotation(dict(S=2, A=2, B=2), {"B"}, {"S"}, 16, {18, 19})
        self.assertEqual(r["max_coverage_next"], ["A", "S"])
        self.assertEqual(r["early_use_tiebreak"], ["S"])

    def test_batting_immediate_surge_blocks_last_bowler(self):
        r = advise(
            dict(
                fixture(),
                strike=["A", "C"],
                eligible=list("ABCDEF"),
                overs=[[p] for p in "ABABCDCED"] + [["A", "C"]],
            ),
            Model(),
        )
        self.assertEqual(r["batting"]["surge"]["starts"], [11])
        self.assertEqual(r["scenarios"]["start_11"]["strike_coverage"], 1)
        self.assertEqual(r["scenarios"]["start_12"]["strike_coverage"], 2)

    def test_no_invented_leverage_after_non_checkpoint(self):
        data = fixture()
        data.update(
            completed=12, overs=data["overs"] + [["B"], ["C"]], score=109, surge=11
        )
        r = advise(data, Model())
        self.assertEqual(r["batting"]["singles_cushion"], 7)
        self.assertIsNone(r["sensitivity"])
        self.assertEqual(r["scenarios"]["announced"]["next_outside_cap"], 5)

    def test_ipl_has_no_surge(self):
        model = Model()
        model.league = "ipl"
        data = dict(fixture(), date="2026-04-18", league="ipl", surge="none")
        r = advise(data, model)
        self.assertNotIn("surge", r["batting"])
        self.assertEqual(r["scenarios"]["regulation"]["next_outside_cap"], 5)
        with self.assertRaises(ValueError):
            advise(dict(data, surge="unused"), model)

    def test_split_over_and_exhausted_quota(self):
        r = plans(dict(A=2, B=3, C=4, D=2), {"A", "B"}, {"A", "B"}, 17, {18, 19})
        self.assertEqual(set(r), {"D"})
        self.assertNotIn("C", r["D"])

    def test_small_rotation_matches_exhaustive_search(self):
        names = "ABCD"
        for quotas in itertools.product(range(3), repeat=4):
            expected = {}

            def value(path):
                return (
                    sum(p in "AB" for p in path[1:3]),
                    sum(4 - i for i, p in enumerate(path) if p in "AB"),
                )

            for path in itertools.product(names, repeat=4):
                if (
                    path[0] == "D"
                    or any(a == b for a, b in zip(path, path[1:]))
                    or any(path.count(p) > n for p, n in zip(names, quotas))
                ):
                    continue
                expected[path[0]] = max(expected.get(path[0], (-1, -1)), value(path))
            result = plans(
                {p: 4 - n for p, n in zip(names, quotas)},
                {"D"},
                set("AB"),
                16,
                {18, 19},
            )
            self.assertEqual({p: value(v) for p, v in result.items()}, expected)

    def test_choice_ignores_same_day_and_future(self):
        prior = match("2025-12-01")
        prefix = [o["deliveries"] for o in prior["innings"][0]["overs"][:6]]

        def predict(matches):
            with patch("tactical_choice.load", return_value=matches):
                return forecast("bbl", "2026-12-20", 36, 0, 150, prefix)

        old = predict([("old", prior)])
        new = predict(
            [
                ("old", prior),
                ("same", match("2026-12-20")),
                ("future", match("2026-12-21")),
            ]
        )
        self.assertEqual(old, new)
        self.assertEqual(set(old["probabilities"]), {"A", "OTHER"})
        self.assertAlmostEqual(sum(old["probabilities"].values()), 1.0)
