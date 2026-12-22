"""Offline cricket-mechanics invariants using modern kernels and planners."""

import unittest
from collections import Counter

import numpy as np

from over_kernel import event, kernel, propagate
from over_scenarios import compare
from scoreboard import checkpoints, replay
from tactical_rotation import allocations, bowling_state
from two_over_kernel import event_table, play


def ball(
    total=0,
    bat=None,
    *,
    extras=None,
    wickets=None,
    striker="S",
    partner="N",
    bowler="P",
):
    if bat is None:
        bat = total
    out = dict(
        batter=striker,
        non_striker=partner,
        bowler=bowler,
        runs=dict(total=total, batter=bat),
    )
    if extras:
        out["extras"] = extras
    if wickets:
        out["wickets"] = wickets
    return out


def caught_ball():
    return ball(0, 0, wickets=[dict(kind="caught", player_out="S")])


def wide_ball(run_out=False):
    wickets = [dict(kind="run out", player_out="N")] if run_out else None
    return ball(1, 0, extras={"wides": 1}, wickets=wickets)


def no_ball():
    return ball(1, 0, extras={"noballs": 1})


def synthetic_events(illegal_balls, dismissal_balls=None):
    examples = [ball(0, 0), ball(1), ball(3), ball(4), ball(6)]
    examples.extend(dismissal_balls or [caught_ball()])
    examples.extend(illegal_balls)
    return kernel(Counter(map(event, examples)))


def class_logits(*labels):
    logits = np.full((3, 7), -np.inf)
    logits[:, labels] = 0.0
    return logits


def play_over(draws, base, table):
    return play(
        np.asarray(draws, dtype=float),
        base,
        np.zeros((7, 6)),
        table,
        30,
        0,
        0,
        10,
        0,
        1,
        0,
        0,
    )


def rotation_input():
    return dict(
        completed=10,
        overs=[
            ["A"],
            ["B"],
            ["C"],
            ["D"],
            ["E"],
            ["B"],
            ["C"],
            ["D"],
            ["E"],
            ["A", "B"],
        ],
        eligible=list("ABCDEF"),
        strike=["A", "B"],
    )


def quiet_over(bowler, striker, partner):
    return [
        ball(0, 0, bowler=bowler, striker=striker, partner=partner)
        for _ in range(6)
    ]


def scenario_request(**changes):
    prefix = []
    for index, bowler in enumerate("ABCDEF"):
        striker, partner = ("S", "N") if index % 2 == 0 else ("N", "S")
        prefix.append(quiet_over(bowler, striker, partner))
    data = dict(
        league="ipl",
        date="2018-04-20",
        target=160,
        limit=120,
        adjusted=False,
        prefix=prefix,
        eligible=list("ABCDEF"),
        surge="none",
        penalty_outside=5,
    )
    data.update(changes)
    return data


def completed_innings(team, score, target=None, scoring_index=0):
    deliveries = [ball(0, 0) for _ in range(120)]
    deliveries[scoring_index] = ball(score, score)
    innings = dict(
        team=team,
        overs=[
            dict(over=n, deliveries=deliveries[6 * n : 6 * n + 6])
            for n in range(20)
        ],
    )
    if target is not None:
        innings["target"] = dict(overs=20, runs=target)
    return innings


def super_over_innings(team):
    return dict(
        team=team,
        super_over=True,
        overs=[dict(over=0, deliveries=[ball(6) for _ in range(6)])],
    )


def scoreboard_match(day, chase_score, outcome, tie=False, chase_scoring_index=0):
    innings = [
        completed_innings("X", 1),
        completed_innings(
            "Y", chase_score, target=2, scoring_index=chase_scoring_index
        ),
    ]
    if tie:
        innings.extend([super_over_innings("X"), super_over_innings("Y")])
    return dict(info=dict(dates=[day], outcome=outcome), innings=innings)


def decided_match(day, winner):
    return scoreboard_match(
        day,
        0 if winner == "X" else 2,
        {"winner": winner},
        chase_scoring_index=119,
    )


def tiebreak_match(day, key, winner):
    return scoreboard_match(day, 1, {"result": "tie", key: winner}, tie=True)


class CricketMechanicsAudit(unittest.TestCase):
    def test_no_ball_then_wide_keeps_free_hit_and_consumes_no_legal_ball(self):
        table = event_table(*synthetic_events([wide_ball(), no_ball()]))
        result = play_over(
            [0.95, 0.70, 0.40] + [0.10] * 5,
            class_logits(0, 5, 6),
            table,
        )
        self.assertEqual(result[:6], (2, 0, 1, 0, 0, 7))

    def test_legal_catch_and_wide_runout_have_distinct_ball_accounting(self):
        caught = caught_ball()
        wide_runout = wide_ball(run_out=True)
        self.assertEqual(event(caught), (5, 0, 0, 0, 0, 1, 0))
        self.assertEqual(event(wide_runout), (6, 1, 0, 1, 0, 2, 1))

        table = event_table(*synthetic_events([wide_runout, no_ball()], [caught]))
        base = class_logits(0, 5, 6)
        legal = play_over([0.50] + [0.10] * 5, base, table)
        illegal = play_over([0.95, 0.70, 0.40] + [0.10] * 5, base, table)
        self.assertEqual(legal[:6], (0, 1, 1, 2, 0, 5))
        self.assertEqual(illegal[:6], (2, 1, 2, 0, 0, 7))

    def test_strike_parity_and_over_end_change(self):
        table = event_table(*synthetic_events([wide_ball()]))
        base = class_logits(0, 1)
        all_dots = play_over([0.25] * 6, base, table)
        first_single = play_over([0.75] + [0.25] * 5, base, table)
        last_single = play_over([0.25] * 5 + [0.75], base, table)
        self.assertEqual(all_dots[:6], (0, 0, 1, 0, 0, 6))
        self.assertEqual(first_single[:6], (1, 0, 0, 1, 1, 5))
        self.assertEqual(last_single[:6], (1, 0, 0, 1, 6, 0))

    def test_winning_boundary_counts_full_value_and_stops(self):
        events, weights = synthetic_events([wide_ball()])
        probs = np.zeros((3, 7))
        probs[:, 3] = 1.0
        joint, rewards, overflow = propagate(probs, events, weights, 0, 1, 10)
        self.assertEqual(overflow, 0)
        self.assertAlmostEqual(joint[4, 0], 1.0)
        self.assertAlmostEqual(joint.sum(), 1.0)
        self.assertAlmostEqual(rewards[0, 0], 4.0)
        self.assertAlmostEqual(rewards[1, 0], 0.0)

    def test_split_over_consumes_both_quotas_and_blocks_both_next_over(self):
        used, last, strike = bowling_state(rotation_input())
        self.assertEqual((used["A"], used["B"]), (2, 3))
        self.assertEqual(last, {"A", "B"})
        result = allocations(used, last, 10, strike)
        self.assertEqual(result["blocked_last"], ["A", "B"])
        self.assertEqual(
            (result["remaining"]["A"], result["remaining"]["B"]), (2, 1)
        )
        self.assertEqual(set(result["feasible_next"]), set("CDEF"))
        self.assertNotIn("A", result["choices"])
        self.assertNotIn("B", result["choices"])

    def test_unavailable_bowler_is_not_returned_to_the_future_pool(self):
        data = rotation_input()
        data["eligible"] = ["A", "C", "D", "E", "F"]
        data["strike"] = ["A", "C"]
        used, last, strike = bowling_state(data)
        self.assertNotIn("B", used)
        self.assertEqual(last, {"A", "B"})
        result = allocations(used, last, 10, strike)
        self.assertEqual(set(result["feasible_next"]), set("CDEF"))
        self.assertNotIn("B", result["remaining"])
        self.assertNotIn("B", result["choices"])
        with self.assertRaises(ValueError):
            bowling_state(dict(data, cannot_bowl=["A"]))

    def test_interrupted_innings_is_rejected_by_scenario_planner(self):
        for change in (dict(adjusted=True), dict(limit=114)):
            with self.subTest(change=change):
                with self.assertRaisesRegex(ValueError, "uninterrupted regulation"):
                    compare(scenario_request(**change), [])

    def test_super_over_innings_do_not_feed_scoreboard_checkpoints(self):
        match = tiebreak_match("2018-01-01", "eliminator", "X")
        match["innings"].insert(1, match["innings"].pop(2))
        states = list(checkpoints(match))
        self.assertEqual(
            [state["point"] for state in states],
            [
                "first6",
                "first10",
                "first15",
                "break",
                "chase6",
                "chase10",
                "chase15",
            ],
        )
        self.assertEqual(
            [state["score"] for state in states], [1, 1, 1, 0, 1, 1, 1]
        )
        self.assertEqual(states[3]["target"], 2)

    def test_eliminator_and_bowl_out_supply_tiebreak_winner_labels(self):
        training = [
            ("train-win", decided_match("2017-01-01", "X")),
            ("train-loss", decided_match("2017-01-02", "Y")),
        ]
        tied = [
            ("tie-eliminator", tiebreak_match("2018-01-01", "eliminator", "X")),
            ("tie-bowl-out", tiebreak_match("2018-01-02", "bowl_out", "Y")),
        ]
        rows, *_ = replay(training + tied, start=2018)
        labels = {}
        for row in rows:
            labels.setdefault(row["id"], set()).add(row["y"])
            self.assertLessEqual(row["state"]["score"], 1)
        self.assertEqual(labels, {"tie-eliminator": {1}, "tie-bowl-out": {0}})
