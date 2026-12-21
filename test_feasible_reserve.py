import unittest
from collections import Counter
from itertools import permutations

import numpy as np

from feasible_reserve import reserve, workloads
from first_par import ParHistory
from over_scenarios import History, Prefix
from remaining_depth import checkpoints
from test_first_par import fixture
from test_over import delivery


class FeasibleReserveTests(unittest.TestCase):
    def test_against_individually_named_tickets(self):
        tickets = "AAABBCCD"
        blocked = {"A", "C"}
        events = []
        for path in permutations(tickets, 6):
            if path[0] in blocked or any(a == b for a, b in zip(path, path[1:])):
                continue
            events.append([[path[0] == p, path[1:].count(p)] for p in "ABCD"])
        nominal, exact = workloads([3, 2, 2, 1], [True, False, True, False], 6)
        np.testing.assert_allclose(exact, np.mean(events, axis=0))
        np.testing.assert_allclose(nominal, np.outer([3, 2, 2, 1], [1, 5]) / 8)

    def test_dead_end_and_forced_rotation(self):
        self.assertIsNone(workloads([2, 1], [True, False], 3))
        _, exact = workloads([2, 1, 0], [False, False, False], 3)
        np.testing.assert_array_equal(exact, [[0, 2], [0, 1], [0, 0]])

    def test_shared_pool_expansion(self):
        h = History()
        s = Prefix(None)
        s.n = 15
        s.last = {"A"}
        s.used.update(A=1, B=2, C=4)
        features, expanded, _ = reserve(h, s, "ABCD")
        self.assertEqual(expanded, 1)
        self.assertAlmostEqual(features[0, -1], 5 / 9)
        np.testing.assert_array_equal(features[:, :4], 0)
        h.bowl["D"][0] = 60
        self.assertEqual(reserve(h, s, "ABCD")[1], 0)

    def test_no_future_spell_or_total(self):
        def first(name, total):
            m = fixture("2018-04-20")
            m["innings"][0]["overs"][6]["deliveries"] = [
                delivery(name, 6) for _ in range(6)
            ]
            h = ParHistory([("m", m)])
            h.prepare(m)
            return next(checkpoints("m", m, h, total, Counter(), reserve))[0]

        a, b = first("A", 160), first("D", 220)
        self.assertNotEqual(a.outcome, b.outcome)
        np.testing.assert_array_equal(a.blocks[-1][0], b.blocks[-1][0])
