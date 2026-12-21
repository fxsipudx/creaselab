import unittest
from copy import deepcopy
from unittest.mock import patch

import numpy as np

from opportunity import History, LENGTHS, design, panel
from test_challenger import game


class OpportunityTest(unittest.TestCase):
    def test_external_fallback_is_role_specific_and_expires_at_sixty(self):
        history = History()
        m = game("2019-04-01")
        history.update("bbl", m)
        with self.assertRaises(ValueError):
            history.workload(["A"], 0, "2019-04-01")
        day = "2019-04-02"
        self.assertGreater(history.workload(["A"], 0, day)[0, 0], 36 / 11)
        history.exposure["A", 0] = 60
        np.testing.assert_allclose(history.workload(["A"], 0, day)[0], LENGTHS / 11)
        self.assertGreater(history.workload(["C"], 1, day)[0, 0], 36 / 11)
        self.assertLess(history.workload(["B"], 0, day)[0, 0], 36 / 11)

    def test_rank_ties_and_roster_order(self):
        work = np.tile(LENGTHS / 11, (11, 1))
        work[:2] *= 2
        p, x = design(work)
        reverse, rx = design(work[::-1])
        np.testing.assert_allclose(p, reverse[:, ::-1])
        np.testing.assert_array_equal(x, rx[:, ::-1])
        np.testing.assert_array_equal(x[:, 0], x[:, 1])

    def test_substitute_changes_labels_not_inputs(self):
        m = game("2024-03-01")
        m["info"]["outcome"] = {"winner": "X"}
        changed = deepcopy(m)
        changed["info"]["players"]["X"].append("Z")
        changed["info"]["registry"]["people"]["Z"] = "Z"
        ball = changed["innings"][0]["overs"][0]["deliveries"][0]
        ball.update(
            batter="Z",
            replacements={
                "match": [{"in": "Z", "out": "A", "reason": "impact_player"}]
            },
        )

        def build(match):
            with patch(
                "opportunity.events",
                return_value=[("forecast", ("2024-03-01", "m", "ipl", match))],
            ):
                return list(panel())

        before, after = build(m), build(changed)
        for a, b in zip(before, after, strict=True):
            self.assertEqual(a["xi"], b["xi"])
            self.assertNotIn("Z", b["xi"])
            np.testing.assert_array_equal(a["prior"], b["prior"])
            np.testing.assert_array_equal(a["x"], b["x"])
        self.assertEqual(
            sum(r["actual"].sum() for r in before)
            - sum(r["actual"].sum() for r in after),
            1,
        )
