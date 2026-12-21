import unittest

import numpy as np
from scipy.optimize import approx_fprime

from first_par import Context
from innings_split import corrections, objective
from over_kernel import event
from test_over import delivery


def row(par, venue, era, runs):
    ctx = Context((par, venue, era), None, None, 0)
    observed = [(0, event(delivery("A", runs)))] * 6
    return (None,) * 6 + (np.zeros((3, 48)), 0, 0, 8, 10, ctx, observed)


class SplitTests(unittest.TestCase):
    def test_gradient_and_offset_shift(self):
        rng = np.random.default_rng(123)
        x = rng.normal(size=(42, 4))
        logits = rng.normal(size=(42, 7))
        labels = np.arange(42) % 7
        w = rng.normal(size=28) * 0.1
        value, grad = objective(w, x, logits, labels)
        numerical = approx_fprime(w, lambda v: objective(v, x, logits, labels)[0], 1e-7)
        np.testing.assert_allclose(grad, numerical, atol=1e-5)
        shifted = objective(w, x, logits + 1e3, labels)
        self.assertAlmostEqual(value, shifted[0])
        np.testing.assert_allclose(grad, shifted[1], atol=1e-10)

    def test_unseen_era_and_future_labels_cannot_change_fit(self):
        train = [row(150, -5, 0, 0), row(180, 5, 0, 6)]
        test = [row(165, 1, 0, 1), row(165, 1, 1, 6)]
        offsets = dict(corrections(train, np.zeros((2, 3, 7)), np.zeros((7, 6)), test))
        for v in offsets.values():
            np.testing.assert_array_equal(v[0], v[1])
        np.testing.assert_allclose(offsets["era"], offsets["intercept"])

    def test_singletons_do_not_consume_other_features(self):
        train = [row(150, -5, 0, 0), row(180, 5, 1, 6)]
        test = [row(150, 0, 1, 1), row(180, 0, 1, 1)]
        offsets = dict(corrections(train, np.zeros((2, 3, 7)), np.zeros((7, 6)), test))
        for k in ("venue", "era", "intercept"):
            np.testing.assert_array_equal(*offsets[k])
        self.assertGreater(offsets["par"][1, 4], offsets["par"][0, 4])
