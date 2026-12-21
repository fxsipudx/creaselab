import unittest
from copy import deepcopy
from dataclasses import replace
from datetime import date
from unittest.mock import patch

import numpy as np

import component_bridge as cb
from bowling_components import PRIOR, VALUE_PRIOR


NORMS = np.tile(PRIOR, (3, 1))
VALUES = VALUE_PRIOR.copy()


def ball(bowler="P", runs=1):
    return dict(
        batter="B",
        non_striker="C",
        bowler=bowler,
        runs=dict(total=runs, batter=runs),
    )


def game(start, deliveries, end=None):
    bowlers = {b["bowler"] for b in deliveries}
    people = {p: p for p in bowlers | {"B", "C"}}
    return dict(
        info=dict(dates=[start, end or start], registry=dict(people=people)),
        innings=[dict(overs=[dict(over=6, deliveries=list(deliveries))])],
    )


def archives(ipl, bbl=(), cpl=(), psl=(), sma=()):
    return dict(ipl=ipl, bbl=bbl, cpl=cpl, psl=psl, sma=sma)


def manual_row(player, year=2018, classes=(2, 3), z=None):
    classes = np.array(classes, dtype=int)
    source = np.zeros((4, 3), dtype=np.int64)
    source[0, 1] = 10
    return cb.Row(
        player,
        date(year, 4, 1),
        year,
        source,
        np.linspace(0.0, 0.06, 7),
        np.linspace(-0.2, 0.2, 7) if z is None else np.asarray(z, dtype=float),
        0.1,
        0.2,
        NORMS.copy(),
        VALUES.copy(),
        np.ones(len(classes), dtype=int),
        classes,
        np.ones(len(classes), dtype=float),
    )


def mutate_row(row):
    return replace(
        row,
        x=row.x + 0.01,
        z=row.z + 0.01,
        r=row.r + 0.01,
        w=row.w + 0.01,
        norms=row.norms * 1.001,
        values=row.values + 0.01,
        target_class=(row.target_class + 1) % 7,
        target_runs=row.target_runs + 1.0,
    )


class ComponentBridgeTests(unittest.TestCase):
    def test_same_day_external_excluded_and_overlapping_player_order_rejected(self):
        ipl = [("ipl1", game("2020-05-01", [ball("P", 1)]))]
        external = [
            ("bbl1", game("2020-04-30", [ball("P", 1)])),
            ("bbl2", game("2020-05-01", [ball("P", 4)])),
        ]
        rows, _ = cb.build_rows(archives(ipl, bbl=external))
        self.assertEqual(len(rows), 1)
        self.assertTrue(rows[0].covered)
        self.assertEqual(rows[0].external_attempts, 1)
        self.assertEqual(rows[0].source[0].sum(), 1)

        same_day = [
            ("a", game("2020-05-02", [ball("P")])),
            ("b", game("2020-05-02", [ball("Q")])),
        ]
        same_rows, _ = cb.build_rows(archives(same_day))
        by_player = {row.player: row for row in same_rows}
        np.testing.assert_array_equal(by_player["P"].norms, by_player["Q"].norms)

        overlapping = [
            ("a", game("2020-01-01", [ball("P")], end="2020-01-03")),
            ("b", game("2020-01-02", [ball("P")])),
        ]
        with self.assertRaises(ValueError):
            cb.build_rows(archives(overlapping))
        with self.assertRaises(ValueError):
            cb.build_rows(archives(ipl, bbl=[("ipl1", game("2019-01-01", [ball("P")]))]))

    def test_debut_features_freeze_when_future_target_mutates(self):
        ipl = [
            ("one", game("2020-01-01", [ball("P", 1), ball("P", 4)])),
            ("two", game("2020-01-03", [ball("P", 1)])),
        ]
        external = [
            ("ext", game("2019-01-01", [ball("P", 1)])),
            ("future", game("2020-01-02", [ball("P", 1)])),
        ]
        original = archives(ipl, bbl=external)
        rows, _ = cb.build_rows(original)
        changed_input = deepcopy(original)
        changed = changed_input["ipl"][1][1]["innings"][0]["overs"][0]["deliveries"][0]
        changed["runs"] = dict(total=6, batter=6)
        changed_input["bbl"][1][1]["innings"][0]["overs"][0]["deliveries"][0]["runs"] = dict(
            total=6, batter=6
        )
        changed_rows, _ = cb.build_rows(changed_input)
        before, after = rows[0], changed_rows[0]
        self.assertFalse(np.array_equal(before.target_class, after.target_class))
        self.assertEqual(before.external_attempts, 1)
        for name in ("source", "x", "z", "norms", "values"):
            np.testing.assert_array_equal(getattr(before, name), getattr(after, name))
        self.assertEqual((before.r, before.w), (after.r, after.w))

    def test_short_targets_are_included_and_targets_cap_at_60(self):
        deliveries = [ball("P", 1) for _ in range(65)] + [ball("Q", 1)]
        rows, _ = cb.build_rows(archives([("m", game("2021-03-01", deliveries))]))
        attempts = {row.player: row.attempts for row in rows}
        self.assertEqual(attempts, {"P": 60, "Q": 1})

    def test_short_and_long_training_targets_each_get_total_weight_one(self):
        rows = [
            manual_row("a", classes=(2,)),
            manual_row("b", classes=[2 + (i % 4) for i in range(50)]),
        ]
        captured = []

        def fake_newton(counts, base, offsets, matrices, spread, theta=None):
            captured.append(counts.copy())
            return np.zeros(len(spread))

        with patch.object(cb, "newton", fake_newton):
            cb.fit_rows(rows, 2020, "B")
        self.assertEqual(len(captured), 1)
        np.testing.assert_allclose(captured[0].sum(axis=(1, 2)), np.ones(2))

    def test_annual_fit_isolated_from_same_year_and_later_mutation(self):
        rows = [
            manual_row("train1", 2018, (2, 3, 2)),
            manual_row("train2", 2019, (3, 3, 4)),
            manual_row("current", 2020, (5, 5, 5)),
        ]

        def captured_fit(input_rows):
            captured = []

            def fake_newton(counts, base, offsets, matrices, spread, theta=None):
                captured.append((counts.copy(), base.copy(), matrices.copy()))
                return np.zeros(len(spread))

            with patch.object(cb, "newton", fake_newton):
                cb.fit_year(input_rows, 2020)
            return captured

        before = captured_fit(rows)
        mutated = [
            mutate_row(row) if row.year >= 2020 else row
            for row in rows
        ]
        after = captured_fit(mutated)
        self.assertEqual(len(before), len(after))
        for original, changed in zip(before, after, strict=True):
            for a, b in zip(original, changed, strict=True):
                np.testing.assert_array_equal(a, b)

    def test_donor_control_excludes_own_z_and_uses_own_z_only_when_alone(self):
        rows = [
            manual_row("a", 2020, (2, 3, 4), z=np.linspace(-0.3, 0.3, 7)),
            manual_row("b", 2020, (3, 2, 4), z=np.linspace(0.2, -0.2, 7)),
        ]
        fits = {
            2020: {arm: np.zeros(len(cb.spread(arm))) for arm in cb.ARMS}
        }
        fits[2020]["D"][56] = 0.8
        scored = cb.score_rows(rows, fits)
        got = cb.donor_report(scored, fits)
        expected_b = expected_d = 0.0
        for s in scored:
            other = next(x for x in rows if x.player != s.row.player)
            changed = replace(s.row, z=other.z)
            q = cb.predict("D", changed, fits[2020]["D"])
            p = q[s.row.target_phase]
            donor = float(
                -np.log(p[np.arange(s.row.attempts), s.row.target_class]).mean()
            )
            expected_b += donor - s.loss[cb.ARM_INDEX["B"]]
            expected_d += donor - s.loss[cb.ARM_INDEX["D"]]
        self.assertAlmostEqual(got["donor_minus_B"], expected_b / 2)
        self.assertAlmostEqual(got["donor_minus_own_D"], expected_d / 2)
        solo = cb.donor_report(scored[:1], fits)
        self.assertAlmostEqual(solo["donor_minus_own_D"], 0.0)

    def test_gate_requires_both_intervals_and_without2026_points(self):
        base = {
            "D-B": dict(high=-0.01, without2026=-0.01),
            "D-C": dict(high=-0.02, without2026=-0.02),
        }
        self.assertTrue(cb.gate_passed(base))
        for key in base:
            for field in ("high", "without2026"):
                broken = deepcopy(base)
                broken[key][field] = 0.0
                self.assertFalse(cb.gate_passed(broken), (key, field))


if __name__ == "__main__":
    unittest.main()
