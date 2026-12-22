import unittest

import numpy as np

from continuation_check import continuation
from over_kernel import propagate


EVENTS = np.array(
    [
        (0, 0, 0, 0, 0, 0, 1),
        (1, 1, 1, 0, 1, 0, 1),
        (2, 2, 2, 0, 0, 0, 1),
        (3, 4, 4, 0, 0, 0, 1),
        (4, 6, 6, 0, 0, 0, 1),
        (5, 0, 0, 0, 0, 1, 1),
        (6, 1, 0, 1, 0, 0, 1),
    ],
    dtype=np.int64,
)
WEIGHTS = np.ones(7)


def certain(label):
    p = np.zeros((3, 7))
    p[:, label] = 1.0
    return p


class ContinuationTest(unittest.TestCase):
    def test_terminal_mass_and_all_out_tie_interval(self):
        joint, _, overflow = propagate(certain(4), EVENTS, WEIGHTS, 0, 6, 10)
        self.assertEqual(overflow, 0)
        self.assertEqual(joint[6, 0], 1)
        won = continuation(
            joint,
            (1, 84, 100, 0, 106),
            lambda states: np.full(len(states), 0.5),
        )
        self.assertEqual(won["branch_mass"], 1)
        self.assertEqual(won["terminal_mass"], 1)
        self.assertEqual(won["branch_kind_mass"], {"chase_win": 1})
        self.assertEqual((won["low"], won["high"], won["neutral"]), (0, 0, 0))
        self.assertEqual(won["expected_runs"], 6)

        joint, _, overflow = propagate(certain(5), EVENTS, WEIGHTS, 0, 1, 1)
        self.assertEqual(overflow, 0)
        self.assertEqual(joint[0, 1], 1)
        tied = continuation(
            joint,
            (1, 84, 100, 9, 101),
            lambda states: np.full(len(states), 0.5),
        )
        self.assertEqual(tied["branch_mass"], 1)
        self.assertEqual(tied["tie_mass"], 1)
        self.assertEqual(tied["branch_kind_mass"], {"all_out_tied": 1})
        self.assertEqual((tied["low"], tied["high"], tied["neutral"]), (0, 1, 0.5))

    def test_continuation_minus_direct_sign(self):
        joint = np.zeros((5, 2))
        joint[0, 1] = 0.5
        joint[1, 0] = 0.5
        seen = []

        def prob90(states):
            seen.extend(states)
            return np.full(len(states), 0.2)

        result = continuation(joint, (1, 84, 100, 9, 104), prob90)
        self.assertEqual(seen, [(1, 90, 101, 9, 104)])
        self.assertEqual(
            result["branch_kind_mass"], {"active": 0.5, "all_out_short": 0.5}
        )
        self.assertAlmostEqual(result["neutral"], 0.6)
        self.assertGreater(result["neutral"] - 0.4, 0)
        self.assertLess(result["neutral"] - 0.8, 0)


if __name__ == "__main__":
    unittest.main()
