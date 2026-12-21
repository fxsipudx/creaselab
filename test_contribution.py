import unittest
from copy import deepcopy
from unittest.mock import patch

import numpy as np

import cricket
from contribution import State, legal_rates
from contribution_study import forecast
from opportunity import LENGTHS
from test_challenger import game


SHARES = np.full((2, 3, 11), 1 / 11)
BUDGETS = np.tile(LENGTHS, (2, 1))


class ContributionTest(unittest.TestCase):
    def test_wicket_can_also_be_illegal(self):
        # Half the wicket attempts consume no ball.
        conversion = np.array([[1, 0, 1], [0, 1, 0.5], [1, 0, 0]])
        np.testing.assert_allclose(
            legal_rates(np.array([0.6, 0.2, 0.2]), conversion), [0.8 / 0.7, 0.2 / 0.7]
        )

    def test_quota_and_phase_boundary(self):
        for n, stage in ((36, 1), (60, 1), (90, 2)):
            s = State(
                "A", [list(range(11)), list(range(11, 22))], legal=n, last=n // 6 - 1
            )
            s.overs[11].add(s.last)
            s.overs[12].update([0, 1, 2, 3])
            shares = SHARES.copy()
            shares[1, :, 0] = 10
            shares[1] /= shares[1].sum(axis=1, keepdims=True)
            b = s.allocations(shares, BUDGETS, np.full(3, 0.05))[1]
            self.assertAlmostEqual(b.sum(), 120 - n)
            self.assertEqual(b[:, 1].sum(), 0)
            self.assertLessEqual(b.sum(axis=0).max(), 24.000001)
            self.assertLessEqual(b[stage, 0], 24 if n == 36 else 12)

    def test_active_pair_retirement_and_replacement(self):
        s = State("X", [list("ABCDEFGHIJK"), list("LMNOPQRSTUV")])
        ids = {k: k for k in "ABCDEFGHIJKLMNOPQRSTUVWXYZ"}
        ball = dict(
            batter="A",
            non_striker="B",
            bowler="L",
            runs={"total": 1},
            replacements={"match": [dict(team="X", out="K", **{"in": "Z"})]},
            wickets=[dict(kind="retired hurt", player_out="A")],
        )
        s.observe(0, ball, ids)
        self.assertEqual(s.slots[0][-1], "Z")
        self.assertEqual(s.wickets, 0)
        self.assertEqual(s.pair, {"B"})
        ball.pop("replacements")
        ball["wickets"] = [dict(kind="bowled", player_out="B")]
        ball.update(batter="B", non_striker="C")
        s.observe(0, ball, ids)
        s.legal = 36
        allocation = s.allocations(SHARES, BUDGETS, np.full(3, 0.05))[0]
        self.assertEqual(allocation[:, :2].sum(), 0)
        self.assertGreater(allocation[1, 2], allocation[1, 3])
        ball.update(batter="A", wickets=[])
        s.observe(6, ball, ids)
        self.assertNotIn("A", s.retired)

    def test_delayed_replacement_record(self):
        s = State(
            "X", [list("ABCDEFGHIJK"), list("LMNOPQRSTUV")], legal=60, pair={"A", "Z"}
        )
        a = s.allocations(SHARES, BUDGETS, np.full(3, 0.05))
        self.assertEqual(s.participants(0)[-1], "Z")
        self.assertGreater(a[0, 1, -1], 0)
        self.assertEqual(a[0, 1, -1], a[0, 1, 0])
        np.testing.assert_allclose(a.sum(axis=2), [[0, 30, 30]] * 2)
        self.assertEqual(a[1, :, -1].sum(), 0)

    def test_no_lookahead_at_wicket_on_checkpoint(self):
        m = game("2024-04-01")
        ball = m["innings"][0]["overs"][5]["deliveries"][-1]
        ball["wickets"] = [dict(kind="bowled", player_out="A")]
        truncated = deepcopy(m)
        truncated["innings"][0]["overs"] = truncated["innings"][0]["overs"][:6]
        table = np.zeros((121, 11))

        def probe(state, *_, moments=None):
            return np.array([[len(state.pair), len(state.out)], [state.legal, 0]])

        def run(match):
            it = forecast(
                match, cricket.fixture(m), None, None, None, 160, table, table
            )
            return [next(it), next(it)]

        with patch("contribution_study.contribution", side_effect=probe):
            full = run(m)
            self.assertEqual(full, run(truncated))
            self.assertEqual(full[0]["effects"][0], [0, 0])
            self.assertEqual(full[1]["effects"][0], [1, 1])
