import itertools
import json
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

from tactics import advise, leverage, rotation
from tactical_choice import forecast
from tactical_rotation import plans
from tactical_rules import profile
from tactical_stats import evidence, example, summarize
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
    def test_chase_evidence_cutoff_and_surge(self):
        data = dict(fixture(), score=60, wickets=0, target=120)
        game = match("2026-12-20")
        game["info"].update(
            event=dict(name="Big Bash League"), overs=20, balls_per_over=6, outcome={}
        )
        chase = game["innings"][0]
        chase["overs"] = (chase["overs"] * 2)[:11]
        chase["overs"] = [dict(o, over=i) for i, o in enumerate(chase["overs"])]
        chase.update(team="Heat", target=dict(overs=20, runs=120))
        game["innings"] = [{}, chase]
        self.assertEqual(example(data, game), ("unknown", (6, False, True, None)))
        chase["powerplays"] = [{"type": "batting", "from": 10.1}]
        self.assertEqual(example(data, game)[0], "start_now")
        game["info"]["outcome"] = dict(result="tie", eliminator="Heat")
        self.assertEqual(example(data, game)[1], (6, False, True, True))
        game["info"]["outcome"] = dict(winner="Stars")
        self.assertEqual(example(data, game)[1], (6, False, True, False))
        for change in [
            dict(date="2026-12-20"),
            dict(league="ipl", date="2026-04-18"),
            dict(wickets=2),
            dict(target=131),
        ]:
            self.assertIsNone(example(dict(data, **change), game))
        chase["overs"][-1]["deliveries"] = chase["overs"][-1]["deliveries"][:1]
        self.assertIsNone(example(data, game))
        chase["target"]["runs"] = 61
        game["info"]["outcome"] = dict(winner="Heat")
        self.assertEqual(
            example(dict(data, target=61), game)[1], (1, False, True, True)
        )

    def test_joint_outcomes_and_empty_sample(self):
        self.assertIsNone(summarize([])["any_dismissal"]["fraction"])
        result = summarize(
            [(7, True, True, None), (8, False, True, False), (3, True, False, True)]
        )
        self.assertEqual(result["eventual_chase_won"]["matches"], 2)
        self.assertEqual(result["eventual_chase_won"]["fraction"], 0.5)
        self.assertEqual(result["unresolved"], 1)
        self.assertEqual(result["batting_met_pace_no_loss"]["count"], 1)
        self.assertEqual(result["bowling_held_below_pace"]["count"], 1)
        self.assertEqual(result["any_dismissal"]["count"], 2)
        low, high = result["any_dismissal"]["wilson95"]
        self.assertLess(low, 2 / 3)
        self.assertGreater(high, 2 / 3)

    def test_regulation_profiles_and_season_limits(self):
        for league, day, version in (
            ("psl", "2026-04-10", "PSL11"),
            ("cpl", "2026-08-07", "CPL2026"),
            ("sma", "2026-12-06", "SMAT2026/27"),
        ):
            with self.subTest(league=league):
                data = dict(
                    fixture(), league=league, date=day, surge="none", penalty_outside=4
                )
                model = Model()
                model.league = league
                report = advise(data, model)
                self.assertEqual(report["rules_version"], version)
                self.assertEqual(
                    report["scenarios"]["regulation"]["next_outside_cap"], 4
                )
                self.assertNotIn("surge", report["batting"])
                for change in (
                    dict(surge="unused"),
                    dict(date="2026-01-01"),
                    dict(penalty_outside=2),
                ):
                    with self.assertRaises(ValueError):
                        advise(dict(data, **change), model)
        self.assertEqual(profile("bbl", "2027-01-26").version, "BBL16")
        for league, day in (
            ("bbl", "2027-01-27"),
            ("ipl", "2027-04-18"),
            ("other", "2026-04-18"),
        ):
            with self.assertRaises(ValueError):
                profile(league, day)

    def test_smat_archive_gap_and_cutoff(self):
        data = dict(
            fixture(),
            league="sma",
            date="2026-11-18",
            score=60,
            target=120,
            wickets=0,
            surge="none",
        )
        with tempfile.TemporaryDirectory() as tmp:
            archive = Path(tmp) / "sma.zip"
            with zipfile.ZipFile(archive, "w") as z:
                for day in ("2023-11-04", "2024-12-10", "2026-11-18", "2026-11-19"):
                    game = match(day)
                    game["info"].update(
                        event=dict(name="Syed Mushtaq Ali Trophy"),
                        season=day[:4],
                        overs=20,
                        balls_per_over=6,
                        outcome=dict(winner="A"),
                    )
                    chase = game["innings"][0]
                    chase.update(
                        team="A",
                        target=dict(overs=20, runs=120),
                        overs=[
                            dict(o, over=i) for i, o in enumerate(chase["overs"] * 2)
                        ],
                    )
                    game["innings"] = [{}, chase]
                    z.writestr(day + ".json", json.dumps(game))
            r = evidence(data, archive)
            self.assertEqual(r["missing_calendar_years"], [2025])
            self.assertEqual(r["matched_by_season"], {"2024": 1})
            self.assertEqual(r["overall"]["eventual_chase_won"]["fraction"], 1)
            with self.assertRaisesRegex(ValueError, "archive"):
                evidence(fixture(), archive)

    def test_both_sides_same_state(self):
        r = advise(fixture(), Model())
        self.assertEqual(r["batting"]["pace_target"], 7)
        self.assertEqual(r["bowling"]["blocked_last"], ["A"])
        self.assertAlmostEqual(r["sensitivity"]["local_runs_per_wicket"], 25)
        self.assertEqual(r["scenarios"]["start_11"]["max_coverage_next"], ["B"])
        self.assertEqual(r["scenarios"]["start_11"]["next_outside_cap"], 2)
        self.assertEqual(r["scenarios"]["start_12"]["next_outside_cap"], 5)
        self.assertEqual(r["next_over_if_no_wickets"][1]["still_needed"], 59)

    def test_leverage_terminal_boundaries(self):
        eight_one = leverage(Model(), 10, 99, 8, 100)
        self.assertAlmostEqual(eight_one["extra_wicket_defender_pp"], 5)
        self.assertAlmostEqual(eight_one["extra_run_chaser_pp"], 60.2)
        self.assertAlmostEqual(eight_one["local_runs_per_wicket"], 25)
        self.assertNotIn("extra_wicket_result", eight_one)

        eight_two = leverage(Model(), 10, 98, 8, 100)
        self.assertAlmostEqual(eight_two["extra_wicket_defender_pp"], 5)
        self.assertAlmostEqual(eight_two["extra_run_chaser_pp"], 0.2)
        self.assertNotIn("extra_wicket_result", eight_two)

        nine_two = leverage(Model(), 10, 98, 9, 100)
        self.assertAlmostEqual(nine_two["defending"], 0.654)
        self.assertAlmostEqual(nine_two["chasing"], 0.346)
        self.assertAlmostEqual(nine_two["extra_wicket_defender_pp"], 34.6)
        self.assertAlmostEqual(nine_two["extra_run_chaser_pp"], 0.2)
        self.assertAlmostEqual(nine_two["local_runs_per_wicket"], 173)
        self.assertNotIn("extra_wicket_result", nine_two)

        nine_one = leverage(Model(), 10, 99, 9, 100)
        self.assertAlmostEqual(nine_one["defending"], 0.652)
        self.assertAlmostEqual(nine_one["chasing"], 0.348)
        self.assertIsNone(nine_one["extra_wicket_defender_pp"])
        self.assertIsNone(nine_one["local_runs_per_wicket"])
        self.assertEqual(nine_one["extra_wicket_result"], "regulation_tie")
        self.assertAlmostEqual(nine_one["extra_run_chaser_pp"], 65.2)
        self.assertAlmostEqual(nine_one["saved_run_defender_pp"], 0.2)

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
