import unittest
from collections import defaultdict
from itertools import product

import numpy as np
from scipy.special import softmax

import captain_context
import over_data
from distribution_study import DistributionHistory, run_crps
from over_scenarios import Prefix
from test_dynamic_over import examples
from test_over import delivery
from test_over_scenarios import game
from two_over import compile_window, direct, metrics, neighbors, selection
from two_over_kernel import context_index, event_table, play, simulate
from two_over_panel import Label


def binary():
    base = np.full((3, 7), -np.inf)
    base[:, :2] = 0
    second = np.zeros((10, 100, 7))
    second[:, :, 2:] = -np.inf
    return [
        event_table(*examples()),
        np.zeros((7, 6)),
        base,
        second,
        np.zeros((3, 7)),
        np.zeros((2, 7)),
        np.zeros(7),
        np.full((64, 2), 0.5),
        np.full(2, 0.5),
        (9, 70, 2, 0, 0, 0, 0),
    ]


class TwoOverTests(unittest.TestCase):
    def test_crps_energy_identity_including_unseen_totals(self):
        rng = np.random.default_rng(44)
        for k in (1, 5, 41):
            p = rng.dirichlet(np.ones(k), size=(2, 3))
            x = np.arange(k)
            distances = abs(x[:, None] - x)
            dispersion = np.einsum("...i,ij,...j->...", p, distances, p)
            for y in (0, k - 1, k, k + 9):
                expected = p @ abs(x - y) - dispersion / 2
                np.testing.assert_allclose(run_crps(p, y), expected, atol=1e-12, rtol=0)

    def test_unbalanced_draws_cannot_overrun_second_half(self):
        with self.assertRaises(ValueError):
            simulate(np.zeros((3, 27)), *binary())

    def test_exact_selection_and_survival(self):
        args = binary()
        # A fair choice between dot and striker wicket. Over 2 is all
        # dots or all singles depending on the selected bowler.
        args[2][:, 1] = -np.inf
        args[2][:, 5] = 0
        args[5][0, 1] = -np.inf
        args[5][1, 0] = -np.inf
        args[7][:] = [0.75, 0.25]
        for idx in range(64):
            if idx & 2:
                args[7][idx] = [0.25, 0.75]
        u = np.zeros((256, 27))
        u[:, 1:7] = np.repeat(list(product((0.25, 0.75), repeat=6)), 4, axis=0)
        u[:, 13] = np.tile([0.125, 0.375, 0.625, 0.875], 64)
        hist, _, picks = simulate(u, *args)
        expected = np.zeros_like(hist[0, 3])
        for path in product((0, 1), repeat=6):
            p = 0.75 if sum(path) else 0.25
            expected[6, sum(path)] += p / 64
            expected[0, sum(path)] += (1 - p) / 64
        np.testing.assert_allclose(
            hist[:, 3].sum(axis=0) / 256, expected, rtol=0, atol=1e-10
        )
        np.testing.assert_allclose(
            picks[:, 1].sum(axis=0) / 256, expected[[0, 6]].sum(axis=1)
        )

    def test_faced_split_and_entry_runs_survive(self):
        args = binary()
        # Both paths finish 2/0 with actor 1 to start. Faced counts
        # differ, so a fixed next uniform can produce different rewards.
        args[6][1] = 1
        u = np.zeros((2, 27))
        u[0, [1, 2]] = 0.75
        u[1, [1, 6]] = 0.75
        u[:, 15] = 0.25
        hist, _, _ = simulate(u, *args)
        self.assertEqual(hist[0, 3, 2, 0], 1)
        self.assertEqual(hist[1, 3, 3, 0], 1)
        self.assertEqual(hist[:, 1, 2, 0].sum(), 2)
        args[6][1] = 0
        args[3][0, 2, 1] = 2
        hist, _, _ = simulate(u, *args)
        self.assertEqual(hist[:, 1, 3, 0].sum(), 2)
        self.assertEqual(hist[:, 0, 2, 0].sum(), 2)

    def test_direct_distribution_score(self):
        ref = neighbors([(i, [0, 0], i % 2, 0) for i in range(202)])
        joint = direct(ref, [0, 0], (100, 11))
        y = Label(1, 0, 12, "B", "horizon", False, False)
        m = metrics(joint, y)
        self.assertAlmostEqual(m[0], 0.25)
        self.assertAlmostEqual(m[3], 0.25)
        self.assertAlmostEqual(m[-1], 0.5)

    def test_exhaustive_handoff(self):
        # Exact product measure: over 1 fair dot/one, then 1/4 or 3/4
        # by surviving end. Enumerate all 4096 outcomes independently.
        args = binary()
        args[4][:2, 1] = [-np.log(3), np.log(3)]
        expected = np.zeros(13)
        for path in product((0, 1), repeat=12):
            a = 0
            prob = 1 / 64
            for i, run in enumerate(path):
                if i == 6:
                    a = 1 - a
                if i >= 6:
                    prob *= 0.75 if run == a else 0.25
                a ^= run
            expected[sum(path)] += prob
        # Quadrature over uniform draws, not random sampling.
        u = np.zeros((4096, 27))
        u[:, 15:21] = list(product((0.125, 0.375, 0.625, 0.875), repeat=6))
        got = np.zeros(13)
        for path in product((0.25, 0.75), repeat=6):
            u[:, 1:7] = path
            hist, _, picks = simulate(u, *args)
            got += hist[:, 3, :13, 0].sum(axis=0) / 4096 / 64
            np.testing.assert_allclose(picks.sum(axis=0) / 4096, 0.5, atol=1e-10)
        np.testing.assert_allclose(got, expected, rtol=0, atol=1e-10)

    def test_exposure_and_absorption(self):
        args = binary()
        table, slopes, base = args[:3]

        def handoff(seq):
            return play(np.array(seq), base, slopes, table, 30, 0, 0, 10, 0, 1, 0, 0)

        a = handoff([0.75, 0.75, 0.25, 0.25, 0.25, 0.25])
        b = handoff([0.75, 0.25, 0.25, 0.25, 0.25, 0.75])
        self.assertEqual(a[:4], b[:4])
        self.assertNotEqual(a[4:6], b[4:6])
        args[-1] = (18, 100, 2, 1, -1, 2, 4)
        u = np.full((2, 27), 0.75)
        u[0, 0] = 0.25
        hist, _, picks = simulate(u, *args)
        self.assertFalse(picks.any())
        self.assertTrue((hist[:, :, 1, 0] == 1).all())
        base[:, 1] = -np.inf
        base[:, 5] = 0
        self.assertEqual(handoff([0.25] * 5 + [0.75])[2:4], (1, 2))
        args[-1] = (18, 100, 9, 0, 0, 0, 0)
        hist, _, picks = simulate(u, *args)
        self.assertFalse(picks.any())
        self.assertTrue((hist[:, :, 0, 1] == 1).all())

    def test_no_ball_and_free_hit(self):
        table, slopes, base = binary()[:3]
        base[:, 1] = -np.inf
        base[:, [5, 6]] = 0
        # .45 selects a wicket normally, but a dot on the free hit.
        result = play(
            np.array([0.9, 0.45] + [0.1] * 5),
            base,
            slopes,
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
        self.assertEqual(result[:6], (1, 0, 1, 0, 0, 7))

    def test_selector_matches_contextual_training(self):
        m = game("2018-04-01")
        inn = m["innings"][0]
        inn["overs"].append(dict(over=7, deliveries=[delivery("B")] * 6))
        ids = m["info"]["registry"]["people"]
        h = over_data.History()
        h.update(m)
        meta = type("Meta", (), dict(hands={}, styles={}))
        _, options, extra, _ = list(captain_context.context(inn, ids, h, meta))[-1]
        x = list(over_data.examples("m", m, h))[-1][2]
        s = Prefix(None)
        spells = defaultdict(list)
        live = defaultdict(lambda: np.zeros(3))
        for o in inn["overs"][:6]:
            s.observe(o["deliveries"])
            for p in s.last:
                spells[p].append(o["over"])
                live[p] += (6, 6, 0)
        beta = np.linspace(-0.3, 0.2, 24)
        opts, prob, _ = selection(s, "A", h, spells, live, beta)
        self.assertEqual(opts, options)
        self.assertEqual(opts, ["B", None])
        idx = context_index(0, 1, 42, 0, False, 6, 0, 36, 0, 7)
        np.testing.assert_allclose(prob[idx], softmax(np.c_[x, extra[:, :7]] @ beta))

    def test_compiled_second_logits(self):
        for width in (7, 8):
            with self.subTest(width=width):
                self.check_compiled_logits(width)

    def check_compiled_logits(self, width):
        m = game("2018-04-01")
        s = Prefix(135)
        s.n, s.score, s.w, s.pair = 14, 100, 3, ["X", "Y"]
        h = DistributionHistory()
        m["info"]["venue"] = "ground"
        h.prepare(m)
        rng = np.random.default_rng(42)
        coef = rng.normal(size=(54, width))
        bias = rng.normal(size=width)
        fit = event_table(*examples()), coef, bias, np.zeros(24)
        _, args = compile_window(
            s,
            "A",
            h,
            over_data.History(),
            {"B": [8]},
            defaultdict(lambda: np.zeros(3)),
            fit,
        )
        s.n, s.score, s.w, s.last_runs, s.last_falls, s.faced["X"] = (
            15,
            115,
            4,
            15,
            1,
            5,
        )
        x = h.features(s, "B")[0][0]
        actual = args[3][1, 15] + args[4][0] + args[5][0] + args[6] * np.log(6)
        np.testing.assert_allclose(actual, x @ coef[:-6] + bias, atol=1e-10)
