import unittest
from copy import deepcopy
from dataclasses import replace
from datetime import date, timedelta

import numpy as np
from scipy.optimize import minimize

from bowling_components import (
    ARMS,
    CLASSES,
    PRIOR,
    VALUE_PRIOR,
    Attempt,
    Block,
    Norms,
    bootstrap,
    careers,
    classify,
    contrast_point,
    design,
    design_stack,
    donor_control,
    donor_losses,
    fit,
    gate,
    landmark,
    log_losses,
    newton,
    objective,
    predict,
    probabilities,
    ridge,
    training_blocks,
)


NORMS = np.tile(PRIOR, (3, 1))
VALUES = VALUE_PRIOR.copy()


def ball(bowler="X", runs=1, extras=None, wickets=None, non_boundary=False):
    result = dict(
        batter="B",
        non_striker="C",
        bowler=bowler,
        runs=dict(total=runs, batter=runs),
    )
    if extras:
        result["extras"] = extras
    if wickets:
        result["wickets"] = wickets
    if non_boundary:
        result["runs"]["non_boundary"] = True
    return result


def game(start, deliveries=(), end=None):
    end = end or start
    bowlers = {b["bowler"] for b in deliveries}
    people = {p: p for p in bowlers | {"B", "C"}}
    return dict(
        info=dict(dates=[start, end], registry=dict(people=people)),
        innings=[dict(overs=[dict(over=6, deliveries=list(deliveries))])],
    )


def attempt(mid, start, end=None, cls=3, runs=1.0):
    end = end or start
    return Attempt(start, end, mid, 1, cls, runs, NORMS[1], NORMS, VALUES)


def make_block(
    origin=date(2018, 1, 1),
    deadline=None,
    z=None,
    target_class=(3,),
    target_phase=None,
    shares=(0.0, 1.0, 0.0),
    player="p",
    league="x",
):
    deadline = deadline or origin + timedelta(days=365)
    target_class = np.array(target_class, dtype=int)
    if target_phase is None:
        target_phase = np.ones(len(target_class), dtype=int)
    return Block(
        league,
        player,
        origin,
        deadline,
        60,
        NORMS.copy(),
        VALUES.copy(),
        np.zeros(7) if z is None else np.asarray(z, dtype=float),
        0.0,
        0.0,
        np.asarray(shares, dtype=float),
        np.asarray(target_phase, dtype=int),
        target_class,
        np.zeros(len(target_class)),
        False,
        np.zeros(7),
        np.zeros(7) if len(target_class) else None,
    )


def synthetic_blocks(seed, count, weights, attempts=60):
    rng = np.random.default_rng(seed)
    weights = np.asarray(weights, dtype=float)
    blocks = []
    for i in range(count):
        z = rng.normal(0.0, 0.45, 7)
        phases = rng.choice(3, attempts, p=[0.45, 0.35, 0.20])
        classes = []
        for ph in phases:
            eta = np.log(NORMS[ph]) + weights * z
            classes.append(rng.choice(7, p=probabilities(eta)))
        blocks.append(
            make_block(
                z=z,
                target_class=classes,
                target_phase=phases,
                shares=np.bincount(phases, minlength=3) / attempts,
                player="p" + str(i),
            )
        )
    return blocks


class ComponentTests(unittest.TestCase):
    def test_classification_priority_and_boundary_exceptions(self):
        wide_wicket = ball(
            runs=0,
            extras={"wides": 1},
            wickets=[dict(kind="bowled", player_out="B")],
        )
        self.assertEqual(classify(wide_wicket), CLASSES.index("illegal"))
        byes = ball(runs=0, extras={"byes": 4})
        self.assertEqual(classify(byes), CLASSES.index("dot"))
        all_run = ball(runs=4, non_boundary=True)
        self.assertEqual(classify(all_run), CLASSES.index("other"))
        self.assertEqual(classify(ball(runs=4)), CLASSES.index("four"))
        self.assertEqual(classify(ball(runs=6)), CLASSES.index("six"))
        running_wicket = ball(
            runs=1, wickets=[dict(kind="caught", player_out="B")]
        )
        self.assertEqual(classify(running_wicket), CLASSES.index("wicket"))
        for runs in (2, 3, 5):
            self.assertEqual(classify(ball(runs=runs)), CLASSES.index("other"))
        self.assertEqual(classify(ball(runs=1)), CLASSES.index("one"))

    def test_same_day_and_multiday_matches_do_not_leak_into_norms(self):
        first = game(
            "2020-01-01", [ball("A", 1) for _ in range(6)], end="2020-01-03"
        )
        empty = lambda day: game(day, [], end=day)
        matches = [
            ("a", first),
            ("b", empty("2020-01-02")),
            ("b2", empty("2020-01-02")),
            ("c", empty("2020-01-03")),
            ("d", empty("2020-01-04")),
        ]
        _, snapshots, _ = careers(matches)
        np.testing.assert_array_equal(snapshots["b"][0], snapshots["b2"][0])
        np.testing.assert_array_equal(snapshots["b"][0], snapshots["c"][0])
        self.assertGreater(
            snapshots["d"][0][1, CLASSES.index("one")],
            snapshots["c"][0][1, CLASSES.index("one")],
        )

    def test_norm_decay_half_life_and_undecayed_values(self):
        end = date(2020, 1, 1)
        clock = Norms()
        clock.update(
            game(end.isoformat(), [ball("A", 1) for _ in range(6)], end=end.isoformat()),
            "m",
        )
        norms, values = clock.freeze(end + timedelta(days=730))
        decayed = 6 * 0.5
        pooled = (decayed + 100 * PRIOR[CLASSES.index("one")]) / (decayed + 100)
        expected = (decayed + 100 * pooled) / (decayed + 100)
        self.assertAlmostEqual(norms[1, CLASSES.index("one")], expected)
        self.assertAlmostEqual(values[CLASSES.index("one")], 1.0)

    def test_target_excludes_remainder_same_day_and_respects_365_day_boundary(self):
        origin = date(2019, 6, 1)
        end = origin + timedelta(days=2)
        deadline = origin + timedelta(days=365)
        events = [
            attempt("landmark", origin, end, cls=3),
            attempt("landmark", origin, end, cls=4),
            attempt("same", end, end, cls=4),
            attempt("inside", end + timedelta(days=1), cls=3),
            attempt("boundary", end + timedelta(days=2), deadline, cls=4),
            attempt("late", end + timedelta(days=3), deadline + timedelta(days=1), cls=5),
        ]
        block = landmark("x", "p", events, 1, deadline)
        np.testing.assert_array_equal(
            block.target_class, [CLASSES.index("one"), CLASSES.index("four")]
        )
        self.assertEqual(len(block.target_class), 2)
        self.assertEqual(block.deadline, deadline)
        self.assertFalse(block.open)

    def test_completed_target_is_not_trainable_before_its_deadline(self):
        block = make_block(
            origin=date(2018, 1, 1),
            deadline=date(2019, 1, 1),
            target_class=[CLASSES.index("one")] * 60,
        )
        np.testing.assert_array_equal(fit([block], 2019, "A"), np.zeros(7))
        self.assertGreater(np.abs(fit([block], 2020, "A")).max(), 0.1)
        empty = make_block(
            origin=date(2016, 1, 1), deadline=date(2017, 1, 1), target_class=[]
        )
        np.testing.assert_array_equal(fit([empty], 2020, "C"), np.zeros(15))

    def test_future_outcomes_leave_features_fit_and_prediction_identical(self):
        origin = date(2019, 3, 1)
        prefix = [attempt("m", origin, origin, cls=3, runs=1)]
        remainder = [attempt("m", origin, origin, cls=4, runs=4)]
        changed_remainder = [attempt("m", origin, origin, cls=5, runs=6)]
        later = [attempt("n", origin + timedelta(days=2), cls=3, runs=1)]
        changed = [attempt("n", origin + timedelta(days=2), cls=5, runs=6)]
        a = landmark("x", "eval", prefix + remainder + later, 1, date(2021, 1, 1))
        b = landmark("x", "eval", prefix + changed_remainder + changed, 1, date(2021, 1, 1))
        for name in ("norms", "values", "z", "prefix_shares", "past"):
            np.testing.assert_array_equal(getattr(a, name), getattr(b, name))
        self.assertEqual((a.r, a.w), (b.r, b.w))
        train = make_block(
            origin=date(2016, 1, 1),
            deadline=date(2017, 1, 1),
            target_class=[CLASSES.index("one")] * 60,
            player="train",
        )
        fit_a = fit([train, a], 2019, "C")
        fit_b = fit([train, b], 2019, "C")
        np.testing.assert_array_equal(fit_a, fit_b)
        np.testing.assert_array_equal(
            predict("C", a, fit_a), predict("C", b, fit_b)
        )

    def test_probabilities_sum_to_one(self):
        block = make_block(z=np.linspace(-0.4, 0.4, 7))
        theta = np.linspace(-0.02, 0.02, 15)
        q = predict("C", block, theta)
        np.testing.assert_allclose(q.sum(axis=1), np.ones(3), atol=1e-14)

    def test_runs_wickets_design_uses_scalar_residuals(self):
        block = replace(make_block(), r=2.0, w=3.0)
        _, matrix = design("R", block)
        np.testing.assert_array_equal(matrix[:, 7], 2.0 * VALUES)
        self.assertEqual(matrix[CLASSES.index("wicket"), 8], 3.0)
        self.assertEqual(matrix[CLASSES.index("dot"), 8], 0.0)

    def test_newton_matches_scipy_on_small_problem(self):
        rng = np.random.default_rng(7)
        counts = rng.integers(0, 5, size=(5, 3, 7)).astype(float)
        raw = rng.uniform(0.05, 0.3, size=(5, 3, 7))
        base = np.log(raw / raw.sum(axis=2, keepdims=True))
        offsets = rng.normal(scale=0.05, size=(5, 7))
        matrices = rng.normal(scale=0.2, size=(5, 7, 4))
        spread = np.array([0.25, 0.25, 100.0, 100.0])
        ours = newton(counts, base, offsets, matrices, spread)

        def both(x):
            loss, grad, _ = objective(x, counts, base, offsets, matrices, spread)
            return loss, grad

        result = minimize(
            both,
            np.zeros(4),
            jac=True,
            method="BFGS",
            options=dict(gtol=1e-8, maxiter=1000),
        )
        self.assertLess(result.fun, 1e8)
        np.testing.assert_allclose(ours, result.x, atol=2e-5)

    def test_newton_converges_at_real_data_scale(self):
        train = synthetic_blocks(14, 1000, np.linspace(0.4, 1.0, 7))
        theta = fit(train, 2020, "C")
        counts, base, offsets, matrices = design_stack(training_blocks(train, 2020), "C")
        attempts = float(counts.sum())
        self.assertGreaterEqual(attempts, 50000.0)
        _, grad, _ = objective(theta, counts, base, offsets, matrices, ridge("C"))
        self.assertLessEqual(
            np.linalg.norm(grad, ord=np.inf), 1e-9 * max(1.0, attempts)
        )

    def test_planted_unequal_weights_are_recovered(self):
        planted = np.array([0.25, 0.85, 1.25, 0.45, 1.10, 0.65, 0.95])
        train = synthetic_blocks(11, 500, planted)
        theta = fit(train, 2020, "C")
        recovered = theta[7] + theta[8:15]
        correlation = np.corrcoef(planted, recovered)[0, 1]
        self.assertGreater(correlation, 0.97)
        np.testing.assert_allclose(recovered, planted, atol=0.22)

    def test_common_weight_null_gives_c_no_material_out_of_sample_advantage(self):
        train = synthetic_blocks(12, 300, np.full(7, 0.7))
        test = synthetic_blocks(13, 160, np.full(7, 0.7))
        c = fit(train, 2020, "C")
        s = fit(train, 2020, "S")
        difference = 0.0
        attempts = 0
        for block in test:
            difference += float(
                (log_losses(predict("C", block, c), block)
                 - log_losses(predict("S", block, s), block)).sum()
            )
            attempts += len(block.target_class)
        self.assertGreater(difference / attempts, -0.0005)

    def test_vectorized_donor_losses_match_brute_force(self):
        block = make_block(
            z=np.linspace(-0.2, 0.2, 7),
            target_class=[0, 2, 3, 4, 5, 6],
            target_phase=[0, 1, 1, 2, 2, 1],
        )
        donors = np.array(
            [np.linspace(-0.3, 0.3, 7), np.linspace(0.2, -0.2, 7), np.zeros(7)]
        )
        theta = np.linspace(-0.03, 0.03, 15)
        fast = donor_losses(block, donors, theta, chunk=2)
        slow = []
        for z in donors:
            changed = replace(block, z=z)
            slow.append(log_losses(predict("C", changed, theta), changed))
        np.testing.assert_allclose(fast, np.array(slow), atol=1e-12)

    def test_donor_control_matches_brute_force_loop(self):
        theta_c = np.linspace(-0.02, 0.02, 15)
        theta_a = np.linspace(-0.01, 0.01, 7)
        blocks = [
            make_block(
                z=np.linspace(-0.2 + i * 0.1, 0.2 - i * 0.1, 7),
                target_class=[2 + i, 3],
                target_phase=[1, 1],
                player="p" + str(i),
            )
            for i in range(3)
        ]
        rows = []
        for block in blocks:
            loss = np.zeros((len(ARMS), len(block.target_class)))
            loss[ARMS.index("C")] = log_losses(predict("C", block, theta_c), block)
            loss[ARMS.index("A")] = log_losses(predict("A", block, theta_a), block)
            rows.append(dict(block=block, attempts=len(block.target_class), loss=loss))
        fits = {blocks[0].origin.year: {"C": theta_c, "A": theta_a}}
        got = donor_control(rows, blocks, fits)
        expected = {"donor-A": [0.0, 0.0], "donor-C": [0.0, 0.0]}
        for row in rows:
            own = row["block"]
            per_donor = []
            for donor in blocks:
                if donor is own:
                    continue
                changed = replace(own, z=donor.z)
                per_donor.append(log_losses(predict("C", changed, theta_c), changed))
            averaged = np.mean(per_donor, axis=0)
            for arm in ("A", "C"):
                key = "donor-" + arm
                expected[key][0] += float(
                    (averaged - row["loss"][ARMS.index(arm)]).sum()
                )
                expected[key][1] += row["attempts"]
        for key in expected:
            self.assertAlmostEqual(got[key], expected[key][0] / expected[key][1])

    def test_donor_control_excludes_own_z_unless_alone(self):
        theta_c = np.linspace(-0.03, 0.03, 15)
        theta_a = np.linspace(-0.02, 0.02, 7)
        target = make_block(
            z=np.linspace(-0.15, 0.15, 7),
            target_class=[2, 3, 4],
            target_phase=[0, 1, 2],
            player="target",
        )
        donors = [
            make_block(
                z=np.linspace(-0.3, 0.3, 7),
                target_class=[2],
                player="donor-one",
            ),
            make_block(
                z=np.linspace(0.3, -0.3, 7),
                target_class=[3],
                player="donor-two",
            ),
        ]
        loss = np.zeros((len(ARMS), len(target.target_class)))
        loss[ARMS.index("A")] = log_losses(predict("A", target, theta_a), target)
        loss[ARMS.index("C")] = log_losses(predict("C", target, theta_c), target)
        row = dict(block=target, attempts=len(target.target_class), loss=loss)
        fits = {target.origin.year: {"A": theta_a, "C": theta_c}}

        def expected(zs):
            changed = [replace(target, z=z) for z in zs]
            donor = np.mean(
                [log_losses(predict("C", b, theta_c), b) for b in changed], axis=0
            )
            return {
                "donor-" + arm: float(
                    (donor - loss[ARMS.index(arm)]).sum() / row["attempts"]
                )
                for arm in ("A", "C")
            }

        for blocks, zs in (
            ([target, *donors], [b.z for b in donors]),
            ([target], [target.z]),
        ):
            got = donor_control([row], blocks, fits)
            for key, value in expected(zs).items():
                self.assertAlmostEqual(got[key], value)

    def test_gate_requires_every_condition(self):
        keys = ("C-A", "C-R", "C-S")
        base = dict(
            contrasts={key: dict(high=-0.01) for key in keys},
            omit_year={
                2019: {key: -0.01 for key in keys},
                2020: {key: -0.01 for key in keys},
            },
            complete_60=dict(contrasts={key: -0.01 for key in keys}),
            unknown={key: -0.01 for key in keys},
        )
        self.assertTrue(gate(base))
        cases = (
            ("interval", None),
            ("omit", 2019),
            ("omit", 2020),
            ("complete", None),
            ("unknown", None),
        )
        for key in keys:
            for kind, year in cases:
                broken = deepcopy(base)
                if kind == "interval":
                    broken["contrasts"][key]["high"] = 0.0
                elif kind == "omit":
                    broken["omit_year"][year][key] = 0.0
                elif kind == "complete":
                    broken["complete_60"]["contrasts"][key] = 0.0
                else:
                    broken["unknown"][key] = 0.0
                self.assertFalse(gate(broken), (key, kind, year))

    def test_bootstrap_ratio_of_sums_with_unequal_attempts(self):
        def row(player, c_loss, a_loss, attempts):
            loss = np.zeros((len(ARMS), attempts))
            loss[ARMS.index("C")] = c_loss
            loss[ARMS.index("A")] = a_loss
            return dict(
                block=make_block(player=player),
                attempts=attempts,
                loss=loss,
            )

        rows = [row("one", 0.0, 1.0, 10), row("two", 0.5, 0.0, 30)]
        result = bootstrap(rows, draws=1000)
        self.assertAlmostEqual(result["C-A"]["mean"], 0.125)
        self.assertAlmostEqual(result["C-A"]["low"], -1.0)
        self.assertAlmostEqual(result["C-A"]["high"], 0.5)
        self.assertAlmostEqual(
            contrast_point(rows, "C", "A"), 0.125
        )

    def test_unknown_phase_mixture_equals_known_loss_in_single_phase_case(self):
        block = make_block(
            z=np.linspace(-0.2, 0.2, 7),
            target_class=[3, 4, 3, 2],
            target_phase=[1, 1, 1, 1],
            shares=(0.0, 1.0, 0.0),
        )
        q = predict("C", block, np.linspace(-0.02, 0.02, 15))
        np.testing.assert_allclose(
            log_losses(q, block, unknown=True), log_losses(q, block), atol=1e-14
        )


if __name__ == "__main__":
    unittest.main()
