import unittest
from itertools import permutations

import numpy as np
from scipy.special import softmax

from deployment import losses, panel, paths, training_row, weights
from test_first_par import fixture
from test_over import delivery


def innings(next_bowler):
    m = fixture("2018-05-27")
    sequence = "ABCDEF" + next_bowler + "BCDEFABCDEFA"
    overs = [
        dict(over=i, deliveries=[delivery(p) for _ in range(6)])
        for i, p in enumerate(sequence)
    ]
    # One more reached, incomplete over ending all out.
    for o in overs[7:16]:
        o["deliveries"][0]["wickets"] = [dict(kind="bowled", player_out="X")]
    final = dict(delivery("G"), wickets=[dict(kind="bowled", player_out="X")])
    overs.append(dict(over=19, deliveries=[final]))
    m["innings"][0]["overs"] = overs
    return m


class DeploymentTest(unittest.TestCase):
    def test_choices_agree_with_fit_and_ignore_future(self):
        def first(next_bowler):
            return panel([("m", innings(next_bowler))])[1][2018][0]

        a, labels = first("A")
        b, other = first("G")
        self.assertNotEqual(labels, other)
        self.assertEqual(len(labels), 14)
        self.assertEqual(labels[-1], "G")
        beta = np.random.default_rng(1).normal(size=(16, 2)) * 0.1
        w = weights(a, beta)
        np.testing.assert_array_equal(w, weights(b, beta))
        ix = np.flatnonzero((a.quota > 0) & (a.previous != a.n))
        gap = np.where(a.previous < 0, 0, a.n + 1 - a.previous)
        raw = w[0, a.quota[ix], gap[ix], ix]
        x, label = training_row(a, labels[0])
        self.assertEqual(a.names[ix[label]], "A")
        np.testing.assert_allclose(raw / raw.sum(0), softmax(x @ beta, axis=0))

    def test_joint_paths_and_legal_ticket_marginals(self):
        rng = np.random.default_rng(221)
        quota = np.array([3, 2, 2, 1])
        previous = np.array([16, 16, -1, 12])
        u = rng.random((20000, 4))
        sample = paths(quota, previous, np.ones((4, 5, 21, 4, 2)), u, rng)
        self.assertTrue((sample[:, :, 0] >= 2).all())
        self.assertTrue((np.diff(sample, axis=2) != 0).all())
        for k, q in enumerate(quota):
            self.assertTrue(((sample == k).sum(axis=2) <= q).all())
        exact = np.array(
            [
                p
                for p in permutations([0, 0, 0, 1, 1, 2, 2, 3], 4)
                if p[0] >= 2 and all(i != j for i, j in zip(p, p[1:]))
            ]
        )
        for k in range(4):
            np.testing.assert_allclose(
                (sample[0] == k).mean(0), (exact == k).mean(0), atol=0.015
            )
        np.testing.assert_array_equal(sample[1], sample[2])

    def test_unavailable_and_unreached(self):
        p = np.array([[[[0.8, 0.2], [0.5, 0.5], [1.0, 0.0]]]])
        np.testing.assert_allclose(
            losses(("A", "B"), p, ["A", "sub"])[:, 0, 0], [0.08, 1.5]
        )
