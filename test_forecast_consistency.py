import unittest
from dataclasses import replace

import numpy as np

from forecast_consistency import (
    Transition,
    apply_year,
    build_transitions,
    fit_year,
    feature_snapshot,
    match_means,
    mutate_delivery,
    mutate_future,
    paired_contrasts,
    prefix_audit,
    revision_values,
    scan_match,
    truncate_match,
    validate_overs,
)


def ball(
    runs=0,
    batter="S",
    non_striker="N",
    bowler="C",
    wide=False,
    noball=False,
    wicket=None,
    out=None,
):
    extra = int(wide) + int(noball)
    result = {
        "batter": batter,
        "non_striker": non_striker,
        "bowler": bowler,
        "runs": {"batter": runs - extra, "extras": extra, "total": runs},
    }
    extras = {}
    if wide:
        extras["wides"] = 1
    if noball:
        extras["noballs"] = 1
    if extras:
        result["extras"] = extras
    if wicket:
        result["wickets"] = [
            {"player_out": out or batter, "kind": wicket, "fielders": []}
        ]
    return result


def overs(count, maker=ball):
    return [
        {"over": n, "deliveries": [maker() for _ in range(6)]}
        for n in range(count)
    ]


def full_match(winner="X", method=None):
    outcome = {} if winner is None else {"winner": winner}
    if method:
        outcome["method"] = method
    return {
        "info": {"dates": ["2020-05-01"], "outcome": outcome},
        "innings": [
            {"team": "X", "overs": overs(20)},
            {"team": "Y", "overs": overs(20)},
        ],
    }


def miscounted_match(over_number=11, legal=7, declared=7, innings_index=0):
    innings_overs = [overs(20), overs(20)]
    deliveries = innings_overs[innings_index][over_number]["deliveries"]
    if legal < 6:
        deliveries[:] = deliveries[:legal]
    else:
        deliveries.extend(ball() for _ in range(legal - 6))
    innings = [
        {"team": "X", "overs": innings_overs[0]},
        {"team": "Y", "overs": innings_overs[1]},
    ]
    if declared is not None:
        innings[innings_index]["miscounted_overs"] = {
            str(over_number): {"balls": declared, "umpire": "NJ Llong"}
        }
    return {
        "info": {"dates": ["2020-05-05"], "outcome": {"winner": "X"}},
        "innings": innings,
    }


def adjusted_incomplete_match():
    first_overs = overs(20)
    chase_overs = overs(5)
    chase_overs[-1]["deliveries"] = chase_overs[-1]["deliveries"][:3]
    chase_overs[0]["deliveries"][0] = ball(1, batter="YS", non_striker="YN")
    return {
        "info": {
            "dates": ["2020-05-06"],
            "outcome": {"winner": "X", "method": "D/L"},
        },
        "innings": [
            {"team": "X", "overs": first_overs},
            {
                "team": "Y",
                "target": {"overs": 20, "runs": 5},
                "overs": chase_overs,
            },
        ],
    }


def row(mid, point, target, y=1, p=0.5, adjusted=False, year=2020):
    first = point.startswith("first")
    return dict(
        id=mid,
        year=year,
        first="X",
        state=dict(
            point=point,
            score=0,
            wickets=0,
            target=None if first else target,
            limit=120,
        ),
        y=y,
        adjusted=adjusted,
        through="2019-12-31",
        p=p,
    )


def full_rows(mid, y=1, adjusted=False, year=2020):
    return [
        row(mid, point, 1, y=y, adjusted=adjusted, year=year)
        for point in (
            "first6",
            "first10",
            "first15",
            "break",
            "chase6",
            "chase10",
            "chase15",
        )
    ]


def early_match():
    return {
        "info": {"dates": ["2020-05-02"], "outcome": {"winner": "Y"}},
        "innings": [
            {"team": "X", "overs": overs(8)},
            {
                "team": "Y",
                "overs": [
                    {"over": 0, "deliveries": [ball(1, batter="YS", non_striker="YN")]}
                ],
            },
        ],
    }


def chase_exact_match():
    final_over = {
        "over": 5,
        "deliveries": [ball() for _ in range(5)]
        + [ball(1, batter="YS", non_striker="YN")],
    }
    return {
        "info": {"dates": ["2020-05-04"], "outcome": {"winner": "Y"}},
        "innings": [
            {"team": "X", "overs": overs(20)},
            {"team": "Y", "overs": overs(5) + [final_over]},
        ],
    }


def timing_match():
    first_five = overs(5)
    sixth = {
        "over": 5,
        "deliveries": [ball(1, wide=True), ball(2, noball=True)]
        + [ball() for _ in range(5)]
        + [ball(wicket="run out", out="N")],
    }
    seventh = {
        "over": 6,
        "deliveries": [ball(1, wide=True, batter="D", non_striker="S")],
    }
    return {
        "info": {"dates": ["2020-05-03"], "outcome": {}},
        "innings": [{"team": "X", "overs": first_five + [sixth, seventh]}],
    }


def synthetic_transition(mid, origin, delta):
    return Transition(
        year=2020,
        mid=mid,
        origin=origin,
        target_point="result",
        p_now=0.5,
        p_next=0.5 + delta,
        y=1,
        terminal=True,
        state={},
        x_state=(),
        x_augmented=(),
        innings=0,
        deliveries=0,
        pred_state=delta,
        pred_augmented=delta,
    )


def fitting_transition(year, mid, value):
    return Transition(
        year=year,
        mid=mid,
        origin="first6",
        target_point="first10",
        p_now=0.5,
        p_next=0.5 + 0.01 * (year - 2018),
        y=1,
        terminal=False,
        state={},
        x_state=(value,) * 8,
        x_augmented=(value,) * 16,
        innings=0,
        deliveries=0,
    )


class MiscountedOversTest(unittest.TestCase):
    def test_declared_exact_count_and_cumulative_end_offset(self):
        for over_number in (11, 19):
            with self.subTest(over_number=over_number):
                match = miscounted_match(over_number=over_number)
                self.assertEqual(
                    validate_overs(match["innings"][0]),
                    {"count": 1, "end_offset": 1},
                )
                scans = scan_match(match)
                self.assertEqual(scans[0].legal, 121)
                self.assertEqual(scans[0].declared_miscounted_overs, 1)

        short = miscounted_match(legal=5, declared=5)
        self.assertEqual(
            validate_overs(short["innings"][0]), {"count": 1, "end_offset": -1}
        )
        self.assertEqual(scan_match(short)[0].legal, 119)

        chase = scan_match(miscounted_match(innings_index=1))
        self.assertEqual(chase[1].legal, 121)
        self.assertEqual(chase[1].declared_miscounted_overs, 1)

        offsetting = miscounted_match()
        offsetting["innings"][0]["overs"][12]["deliveries"] = (
            offsetting["innings"][0]["overs"][12]["deliveries"][:5]
        )
        offsetting["innings"][0]["miscounted_overs"]["12"] = {"balls": 5}
        self.assertEqual(
            validate_overs(offsetting["innings"][0]),
            {"count": 2, "end_offset": 0},
        )
        self.assertEqual(scan_match(offsetting)[0].legal, 120)

    def test_miscount_declaration_counts_legal_not_attempts(self):
        match = miscounted_match()
        deliveries = match["innings"][0]["overs"][11]["deliveries"]
        deliveries.insert(0, ball(1, wide=True))
        self.assertEqual(
            validate_overs(match["innings"][0]), {"count": 1, "end_offset": 1}
        )
        self.assertEqual(scan_match(match)[0].legal, 121)

    def test_declared_miscounted_overs_are_reported(self):
        transitions, counts = build_transitions(
            [("miscounted", miscounted_match())], full_rows("miscounted")
        )
        self.assertTrue(transitions)
        self.assertEqual(counts["declared_miscounted_overs"], 1)
        self.assertEqual(
            counts["by_year"]["2020"]["declared_miscounted_overs"], 1
        )

    def test_undeclared_irregular_over_rejected(self):
        with self.assertRaisesRegex(ValueError, "Incomplete over"):
            scan_match(miscounted_match(declared=None))

    def test_mismatched_declared_count_rejected(self):
        with self.assertRaisesRegex(ValueError, "declaration mismatch"):
            scan_match(miscounted_match(declared=8))

    def test_truncation_drops_unreached_miscount_declaration(self):
        truncated = truncate_match(miscounted_match(), 0, 36)
        self.assertEqual(feature_snapshot(truncated, "first6").legal, 36)

    def test_incomplete_method_adjusted_target_may_be_nonterminal(self):
        scans = scan_match(adjusted_incomplete_match())
        self.assertEqual((scans[1].legal, scans[1].score), (27, 1))
        rows = [
            row("adjusted-incomplete", point, 1, y=1, adjusted=True)
            for point in ("first6", "first10", "first15", "break")
        ]
        transitions, counts = build_transitions(
            [("adjusted-incomplete", adjusted_incomplete_match())], rows
        )
        self.assertFalse(transitions)
        self.assertEqual(counts["excluded_method_adjusted"], 1)


class TimingTest(unittest.TestCase):
    def test_checkpoint_window_vacancy_and_future_boundary(self):
        match = timing_match()
        base = feature_snapshot(match, "first6")
        features = base.features
        self.assertEqual(base.deliveries, 38)
        self.assertEqual(features["window_legal"], 12)
        self.assertEqual(features["window_runs"], 3)
        self.assertEqual(features["window_wickets"], 1)
        self.assertEqual(features["pair_vacancies"], 1)
        self.assertEqual((features["pair_faced_low"], features["pair_faced_high"]), (0, 37))
        self.assertEqual(features["bowler_top_overs"], 6)

        truncated = truncate_match(match, 0, base.deliveries)
        self.assertEqual(feature_snapshot(truncated, "first6").features, features)
        future = mutate_future(match, 0, base.deliveries)
        self.assertIsNotNone(future)
        self.assertEqual(feature_snapshot(future, "first6").features, features)

        changed = mutate_delivery(match, 0, base.deliveries - 1)
        mutated = feature_snapshot(changed, "first6").features
        self.assertEqual(mutated["window_runs"], features["window_runs"] + 1)
        self.assertNotEqual(mutated, features)


class TransitionTest(unittest.TestCase):
    def test_first_innings_jump_and_chase_settlement(self):
        match = early_match()
        rows = [
            row("early", "first6", None, y=0, p=0.4),
            row("early", "break", 1, y=0, p=0.6),
        ]
        transitions, counts = build_transitions([("early", match)], rows)
        self.assertEqual(len(transitions), 2)
        first, break_row = transitions
        self.assertEqual((first.origin, first.target_point, first.p_next), ("first6", "break", 0.6))
        self.assertFalse(first.terminal)
        self.assertEqual((break_row.origin, break_row.target_point, break_row.p_next), ("break", "result", 0.0))
        self.assertTrue(break_row.early)
        self.assertEqual(counts["included_matches"], 1)
        self.assertEqual(counts["transitions"], 2)

    def test_chase_settled_exactly_on_checkpoint_uses_result(self):
        rows = [
            row("exact", point, 1, y=0)
            for point in ("first6", "first10", "first15", "break")
        ]
        transitions, counts = build_transitions(
            [("exact", chase_exact_match())], rows
        )
        self.assertNotIn("chase6", {r.origin for r in transitions})
        break_row = next(r for r in transitions if r.origin == "break")
        self.assertEqual((break_row.target_point, break_row.p_next), ("result", 0.0))
        self.assertTrue(break_row.early)
        self.assertEqual(
            counts["checkpoint_explanations"]["chase_settled_on_chase6"], 1
        )

    def test_unexplained_missing_checkpoint_rejected(self):
        rows = [r for r in full_rows("full") if r["state"]["point"] != "chase10"]
        with self.assertRaisesRegex(ValueError, "Unexplained checkpoint"):
            build_transitions([("full", full_match())], rows)

    def test_prefix_audit_covers_all_origins(self):
        matches = [("full", full_match())]
        transitions, _ = build_transitions(matches, full_rows("full"))
        result = prefix_audit(matches, transitions)
        self.assertEqual(result["origins"], 7)
        self.assertEqual(result["truncation"], 7)
        self.assertEqual(result["future_mutation"], 7)
        self.assertEqual(result["prefix_mutation"], 7)

    def test_void_and_adjusted_matches_are_excluded(self):
        matches = [
            ("void", full_match(winner=None)),
            ("adjusted", full_match(winner="X", method="D/L")),
        ]
        rows = full_rows("void", y=None) + full_rows("adjusted", adjusted=True)
        transitions, counts = build_transitions(matches, rows)
        self.assertFalse(transitions)
        self.assertEqual(counts["archive_matches"], 2)
        self.assertEqual(counts["replay_matches"], 2)
        self.assertEqual(counts["method_adjusted"], 1)
        self.assertEqual(counts["unresolved"], 1)
        self.assertEqual(counts["excluded_method_adjusted"], 1)
        self.assertEqual(counts["excluded_unresolved"], 1)
        self.assertEqual(counts["included_matches"], 0)


class AnnualIsolationTest(unittest.TestCase):
    def test_same_year_rows_do_not_enter_fit(self):
        rows = [
            fitting_transition(2018, "train18", 0.0),
            fitting_transition(2019, "train19", 1.0),
            fitting_transition(2020, "test20", 2.0),
        ]
        fits, tests = fit_year(rows, 2020)
        before = apply_year(fits, tests)
        poisoned = rows[:2] + [
            replace(
                rows[2],
                p_next=0.1,
                x_state=(99.0,) * 8,
                x_augmented=(99.0,) * 16,
            )
        ]
        poisoned_fits, _ = fit_year(poisoned, 2020)
        after = apply_year(poisoned_fits, tests)
        self.assertAlmostEqual(before[0].pred_state, after[0].pred_state, places=15)
        self.assertAlmostEqual(
            before[0].pred_augmented, after[0].pred_augmented, places=15
        )


class GroupingTest(unittest.TestCase):
    def test_equal_transitions_within_match_then_equal_matches(self):
        rows = [
            synthetic_transition("a", "first6", 0.2),
            synthetic_transition("a", "break", 0.0),
            synthetic_transition("b", "first6", 0.6),
        ]
        keys, means, sizes = match_means(rows, revision_values)
        self.assertEqual(keys, [(2020, "a"), (2020, "b")])
        self.assertEqual(sizes, [2, 1])
        self.assertAlmostEqual(means[0, 0], 0.02)
        self.assertAlmostEqual(means[1, 0], 0.36)
        self.assertAlmostEqual(means[:, 0].mean(), 0.19)
        np.testing.assert_allclose(means[:, 1:], 0, atol=1e-15)
        contrast = paired_contrasts(keys, means)["augmented_minus_zero"]
        self.assertAlmostEqual(contrast["mean"], -0.19)


if __name__ == "__main__":
    unittest.main()
