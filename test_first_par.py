import unittest

import numpy as np

from first_par import (
    Context,
    ParHistory,
    actors,
    law,
    path_features,
    prefix_xi,
    surplus_grid,
)
from over_kernel import propagate
from over_scenarios import Prefix, panel
from resource_value import Resource
from test_dynamic_over import examples
from test_over_scenarios import game


def fixture(day):
    m = game(day)
    players = {"home": list("XYZabcdefgh"), "away": list("ABCDEFGHIJK")}
    m["info"].update(
        players=players,
        venue="ground",
        toss=dict(winner="home", decision="bat"),
        outcome=dict(winner="home"),
    )
    m["info"]["registry"]["people"] = {u: u for xi in players.values() for u in xi}
    for i, name in enumerate(players):
        m["innings"][i]["team"] = name
    return m


class ParTests(unittest.TestCase):
    def test_same_day_par_and_future_substitute(self):
        a, b, c = map(fixture, ["2023-04-01", "2023-04-01", "2023-04-02"])
        b["info"]["players"]["home"].insert(0, "sub")
        b["info"]["registry"]["people"]["sub"] = "sub"
        inn = b["innings"][0]
        inn["overs"][6]["deliveries"][0]["replacements"] = {
            "match": [{"in": "sub", "out": "Z", "team": "home"}]
        }
        matches = list(enumerate((a, b, c)))
        h = ParHistory(matches)
        x, y, z = list(panel(matches, h, extension=h))
        self.assertEqual(x[11].environment, y[11].environment)
        self.assertEqual(x[11].environment, (160, 0, 1))
        self.assertEqual(z[11].environment[0], 42)
        self.assertEqual(y[11].candidates, 9)
        ids = b["info"]["registry"]["people"]
        xi = a["info"]["players"]["home"]
        self.assertNotIn("sub", prefix_xi(xi, inn, ids, 6)[0])
        self.assertIn("sub", prefix_xi(xi, inn, ids, 7)[0])
        self.assertNotIn("Z", prefix_xi(xi, inn, ids, 7)[0])

    def test_compiled_path_matches_training(self):
        s = Prefix(None)
        s.n, s.score, s.w = 15, 135, 3
        grid = surplus_grid(Resource().table(), 180, s)
        ctx = Context((180, 0, 1), grid, np.ones(8), 6)
        for need in (0, 40):
            row = [None] * 13
            row[6], row[8], row[11] = np.zeros((3, 48)), need, ctx
            for arm, width in (("S", 7), ("T", 8)):
                slopes = np.random.default_rng(7).normal(size=(7, width))
                dynamic, offsets = law(slopes, ctx, not need)
                for legal, falls in ((0, 0), (2, 1), (5, 2)):
                    u = np.array([[legal, 9, falls, 0, 0, 0.0]])
                    direct = path_features(row, u, arm)[0]
                    np.testing.assert_allclose(
                        slopes @ direct, dynamic @ u[0] + offsets[legal, falls]
                    )
            if not need:
                self.assertEqual(
                    path_features(row, np.array([[6, 0, 0, 0, 0, 0]]), "S")[0, 6],
                    grid[6, 0],
                )
                replacement = actors(row, "R")
                self.assertEqual(replacement[2].sum(), 8)
                self.assertFalse(replacement[:2].any())
                self.assertFalse(row[6].any())

    def test_wicket_changes_branch_not_opening(self):
        logits = np.full((3, 7), -np.inf)
        logits[:, [0, 5]] = 0
        offsets = np.zeros((6, 10, 7))
        offsets[:, 1:, 5] = -np.inf
        joint, _, _ = propagate(
            logits, *examples(), 0, 0, 10, np.zeros((7, 6)), 30, offsets
        )
        self.assertAlmostEqual(joint[0, 0], 1 / 64)
        self.assertAlmostEqual(joint[0, 1], 63 / 64)
