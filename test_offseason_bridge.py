import unittest
from copy import deepcopy
from dataclasses import replace
from datetime import date
from unittest.mock import patch

import numpy as np

import offseason_bridge as ob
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


def manual_row(player, year=2019, classes=(2, 3), covered=True):
    classes = np.array(classes, dtype=int)
    source = np.zeros((4, 3), dtype=np.int64)
    source[0, 1] = 10
    return ob.Row(
        player,
        year,
        date(year, 3, 1),
        date(year - 1, 4, 30),
        source if covered else np.zeros((4, 3), dtype=np.int64),
        np.linspace(0.0, 0.06, 7) if covered else None,
        np.linspace(-0.2, 0.2, 7) if covered else None,
        0.1 if covered else None,
        0.2 if covered else None,
        np.linspace(0.2, -0.2, 7) if covered else None,
        np.array([0.2, 0.3, 0.2, 0.1]),
        np.linspace(-0.1, 0.1, 7),
        np.array([10.0, 20.0, 30.0]),
        NORMS.copy(),
        VALUES.copy(),
        np.ones(len(classes), dtype=int),
        classes,
        np.ones(len(classes), dtype=float),
    )


def mutate_row(row):
    return replace(
        row,
        x=None if row.x is None else row.x + 0.01,
        z=None if row.z is None else row.z + 0.01,
        r=None if row.r is None else row.r + 0.01,
        w=None if row.w is None else row.w + 0.01,
        stale_z=None if row.stale_z is None else row.stale_z + 0.01,
        ipl_x=row.ipl_x + 0.01,
        z_ipl=row.z_ipl + 0.01,
        previous_phase_counts=row.previous_phase_counts + 1.0,
        norms=row.norms * 1.001,
        values=row.values + 0.01,
        target_phase=(row.target_phase + 1) % 3,
        target_class=(row.target_class + 1) % 7,
        target_runs=row.target_runs + 1.0,
    )


class OffseasonBridgeTests(unittest.TestCase):
    def test_external_window_strict_boundaries_and_nonreturner_retained(self):
        ipl = [
            ("ipl19", game("2019-04-10", [ball("P", 1)])),
            ("ipl20", game("2020-03-10", [ball("Q", 1)])),
        ]
        external = [
            ("start_boundary", game("2019-04-10", [ball("P", 4)], end="2019-04-11")),
            ("valid", game("2019-12-01", [ball("P", 1)], end="2019-12-02")),
            ("end_boundary", game("2020-03-09", [ball("P", 6)], end="2020-03-10")),
        ]
        rows, _ = ob.build_rows(archives(ipl, bbl=external))
        self.assertEqual([(r.player, r.year) for r in rows], [("P", 2020)])
        row = rows[0]
        self.assertEqual(row.attempts, 0)
        self.assertTrue(row.covered)
        self.assertEqual(row.external_attempts, 1)
        self.assertEqual(row.source[0].sum(), 1)
        table = ob.opportunity_report(rows)[2020]["covered"]
        self.assertEqual(table["0"]["players"], ["P"])
        self.assertEqual(table["1-59"]["count"], 0)

    def test_stale_z_uses_prior_offseason_window(self):
        ipl = [
            ("y18", game("2018-04-01", [ball("P", 1)])),
            ("y19", game("2019-03-01", [ball("P", 1)])),
            ("y20", game("2020-03-01", [ball("P", 1)])),
        ]
        external = [
            ("prior", game("2018-12-01", [ball("P", 4)], end="2018-12-02")),
            ("current", game("2019-12-01", [ball("P", 1)], end="2019-12-02")),
        ]
        rows, _ = ob.build_rows(archives(ipl, bbl=external))
        by_key = {(r.player, r.year): r for r in rows}
        row = by_key["P", 2020]
        self.assertIsNotNone(row.z)
        self.assertIsNotNone(row.stale_z)
        self.assertFalse(np.array_equal(row.z, row.stale_z))
        self.assertIsNone(by_key["P", 2019].stale_z)

    def test_cross_year_archive_overlap_and_ambiguous_order_rejected(self):
        cross = [("x", game("2019-12-31", [ball("P")], end="2020-01-01"))]
        with self.assertRaises(ValueError):
            ob.build_rows(archives(cross))
        ipl = [("same", game("2019-01-01", [ball("P")]))]
        with self.assertRaises(ValueError):
            ob.build_rows(archives(ipl, bbl=[("same", game("2019-01-01", [ball("P")]))]))
        overlapping = [
            ("a", game("2019-01-01", [ball("P")], end="2019-01-03")),
            ("b", game("2019-01-02", [ball("P")])),
        ]
        with self.assertRaises(ValueError):
            ob.build_rows(archives(overlapping))

    def test_short_targets_cap_at_60_and_opener_features_exclude_target_year(self):
        ipl = [
            ("old", game("2019-04-01", [ball("P"), ball("R", 2)])),
            (
                "new",
                game(
                    "2020-03-01",
                    [ball("P", 1) for _ in range(65)] + [ball("R", 4)],
                ),
            ),
        ]
        rows, _ = ob.build_rows(archives(ipl))
        attempts = {row.player: row.attempts for row in rows}
        self.assertEqual(attempts, {"P": 60, "R": 1})
        for row in rows:
            self.assertAlmostEqual(row.ipl_x[0], np.log1p(1) / 5)
            self.assertEqual(row.previous_phase_counts.sum(), 1.0)

    def test_training_is_historically_isolated_and_short_rows_weigh_one(self):
        rows = [
            manual_row("short", 2018, (2,)),
            manual_row("long", 2019, [2 + (i % 4) for i in range(50)]),
            manual_row("current", 2020, (5, 5, 5)),
            manual_row("future", 2021, (3, 3, 3)),
        ]

        def captured_fit(input_rows):
            captured = []

            def fake_newton(counts, base, offsets, matrices, spread, theta=None):
                captured.append((counts.copy(), base.copy(), matrices.copy()))
                return np.zeros(len(spread))

            with patch.object(ob, "newton", fake_newton):
                ob.fit_year(input_rows, 2020)
            return captured

        before = captured_fit(rows)
        mutated = [mutate_row(r) if r.year >= 2020 else r for r in rows]
        after = captured_fit(mutated)
        self.assertEqual(len(before), len(after))
        for original, changed in zip(before, after, strict=True):
            for a, b in zip(original, changed, strict=True):
                np.testing.assert_array_equal(a, b)
        for counts, _, _ in before:
            np.testing.assert_allclose(counts.sum(axis=(1, 2)), np.ones(2))

    def test_external_arms_require_coverage_while_ipl_arms_are_defined(self):
        row = manual_row("uncovered", 2020, covered=False)
        for arm in ("A", "B"):
            theta = np.zeros(len(ob.spread(arm)))
            q = ob.predict(arm, row, theta)
            np.testing.assert_allclose(q.sum(axis=1), np.ones(3))
        with self.assertRaises(ValueError):
            ob.predict("C", row, np.zeros(len(ob.spread("C"))))

    def test_unknown_phase_uses_previous_ipl_counts(self):
        row = manual_row("P")
        q = np.array(
            [
                [0.04, 0.05, 0.34, 0.38, 0.10, 0.05, 0.04],
                [0.05, 0.06, 0.30, 0.35, 0.12, 0.07, 0.05],
                [0.06, 0.07, 0.28, 0.32, 0.13, 0.08, 0.06],
            ]
        )
        q = q / q.sum(axis=1, keepdims=True)
        pi = (row.previous_phase_counts + 10.0) / (row.previous_phase_counts.sum() + 30.0)
        np.testing.assert_allclose(ob.distributions(q, row, True)[0], pi @ q)
        self.assertGreater(row.external_phases.sum(), 0)

    def test_donor_control_uses_every_other_z_exactly(self):
        rows = [
            replace(manual_row("a", 2020, (2, 3, 4)), z=np.linspace(-0.3, 0.3, 7)),
            replace(manual_row("b", 2020, (3, 2, 4)), z=np.linspace(0.2, -0.2, 7)),
        ]
        fits = {2020: {arm: np.zeros(len(ob.spread(arm))) for arm in ob.ARMS}}
        fits[2020]["E"][-1] = 0.8
        scored = ob.score_rows(rows, fits)
        got = ob.donor_report(scored, fits)
        expected_c = expected_e = 0.0
        for s in scored:
            other = next(r for r in rows if r.player != s.row.player)
            changed = replace(s.row, z=other.z)
            donor = ob.row_loss(changed, "E", fits[2020]["E"])
            expected_c += donor - s.loss[ob.ARM_INDEX["C"]]
            expected_e += donor - s.loss[ob.ARM_INDEX["E"]]
        self.assertAlmostEqual(got["donor_minus_C"], expected_c / 2)
        self.assertAlmostEqual(got["donor_minus_own_E"], expected_e / 2)

    def test_bootstrap_ratio_keeps_repeated_player_rows_together(self):
        def scored(player, year, delta):
            loss = np.zeros(len(ob.ARMS))
            loss[ob.ARM_INDEX["E"]] = delta
            return ob.Score(
                manual_row(player, year), loss, loss.copy(), np.zeros(5), np.zeros(5)
            )

        rows = [scored("A", 2018, 1.0), scored("A", 2019, 3.0), scored("B", 2020, -2.0)]

        class FakeRNG:
            def multinomial(self, n, p, size):
                self.assert_n = n
                return np.array([[1, 0], [0, 1]])[:size]

        with patch.object(ob.np.random, "default_rng", lambda seed: FakeRNG()):
            report = ob.contrast_report(rows, draws=2)
        self.assertAlmostEqual(report["E-B"]["mean"], 2 / 3)
        self.assertAlmostEqual(report["E-B"]["low"], -1.9)
        self.assertAlmostEqual(report["E-B"]["high"], 1.9)

    def test_gate_requires_both_intervals_and_without2026_points(self):
        base = {
            "E-B": dict(high=-0.01, without2026=-0.01),
            "E-C": dict(high=-0.02, without2026=-0.02),
        }
        self.assertTrue(ob.gate_passed(base))
        for key in base:
            for field in ("high", "without2026"):
                broken = deepcopy(base)
                broken[key][field] = 0.0
                self.assertFalse(ob.gate_passed(broken), (key, field))


if __name__ == "__main__":
    unittest.main()
