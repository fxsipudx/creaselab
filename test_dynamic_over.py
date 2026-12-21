import unittest
from collections import Counter
from itertools import product
from math import exp

import numpy as np
from scipy.special import softmax

from delivery_study import fitted
from dynamic_over import compile_law
from over_kernel import event, kernel, propagate, update_law
from test_over import delivery


def examples():
    balls = [delivery("P", n) for n in (0, 1, 2, 4, 6)]
    balls.extend(
        [
            dict(delivery("P", 0), wickets=[dict(kind="caught", player_out="X")]),
            dict(delivery("P", 0), extras={"noballs": 1}, runs=dict(total=1, batter=0)),
        ]
    )
    return kernel(Counter(map(event, balls)))


class DynamicTest(unittest.TestCase):
    def test_against_all_64_paths(self):
        expected = np.zeros(7)
        for seq in product((0, 1), repeat=6):
            runs, prob = 0, 1.0
            for legal, outcome in enumerate(seq):
                p = 1 / (1 + exp(1 - 0.3 * legal - 0.2 * runs))
                prob *= p if outcome else 1 - p
                runs += outcome
            expected[runs] += prob
        logits = np.full((3, 7), -np.inf)
        logits[:, :2] = [0, -1]
        slopes = np.zeros((7, 6))
        slopes[1, :2] = [0.3, 0.2]
        joint, rewards, dropped = propagate(logits, *examples(), 0, 0, 10, slopes, 30)
        np.testing.assert_allclose(joint[:7, 0], expected, atol=1e-14)
        self.assertAlmostEqual(rewards[:, 0].sum(), expected @ np.arange(7))
        self.assertEqual(dropped, 0)

    def test_unscaled_path_logits_match_estimator(self):
        rng = np.random.default_rng(42)
        x = rng.normal(size=(140, 10)) * np.arange(1, 11) + 3
        scale, model = fitted(x, slice(None), np.arange(len(x)) % 7)
        base, slopes = compile_law(scale, model, x[:3, :4])
        allowed = np.ones((2, 7))
        allowed[1, 5] = 0
        for free in (0, 1):
            law = np.empty(7)
            update_law(law, base[0, 1], slopes, 2, 7, 1, 30, 30, free, allowed)
            row = np.r_[x[1, :4], 2, 7, 1, 23, 6 * 23 / 28, free]
            ref = model.predict_proba(scale.transform([row]))[0] * allowed[free]
            np.testing.assert_allclose(law * allowed[free], ref / ref.sum(), atol=1e-13)

    def test_zero_slopes_restore_control_with_chase_and_illegals(self):
        logits = np.random.default_rng(7).normal(size=(3, 7))
        args = (*examples(), -1, 13, 2)
        fixed = propagate(softmax(logits, axis=1), *args)
        dynamic = propagate(logits, *args, np.zeros((7, 6)), 12)
        for a, b in zip(fixed, dynamic, strict=True):
            np.testing.assert_allclose(a, b, atol=1e-13)
