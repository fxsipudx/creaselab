import unittest

import numpy as np
from scipy.optimize import minimize

from bowling_projection import CAP, ChaseBudget, project
from opportunity import LENGTHS


class ProjectionTest(unittest.TestCase):
    def test_feasible_unchanged(self):
        shares = np.full((3, 11), 1 / 11)
        np.testing.assert_allclose(project(shares, LENGTHS), shares * LENGTHS[:, None])
        shares[0, 0] = 0
        with self.assertRaises(ValueError):
            project(shares, LENGTHS)

    def test_joint_solution_matches_independent_primal(self):
        shares = np.ones((3, 11))
        shares[0, 0] = 40
        shares[1, :2] = [20, 30]
        shares[2, 2] = 40
        shares /= shares.sum(axis=1, keepdims=True)
        b = np.array([34.0, 51.0, 27.0])
        raw = (shares * b[:, None]).ravel()
        allocation = project(shares, b)
        self.assertTrue((allocation > 0).all())
        np.testing.assert_allclose(allocation.sum(axis=1), b)
        self.assertLessEqual(allocation.sum(axis=0).max(), 24 + 1e-7)
        self.assertTrue((allocation <= CAP + 1e-7).all())
        primal = minimize(
            lambda x: np.sum(x * np.log(x / raw) - x + raw),
            np.repeat(b / 11, 11),
            jac=lambda x: np.log(x / raw),
            method="SLSQP",
            bounds=[(1e-9, c) for c in np.repeat(CAP, 11)],
            constraints=[
                dict(type="eq", fun=lambda x: x.reshape(3, 11).sum(axis=1) - b),
                dict(type="ineq", fun=lambda x: 24 - x.reshape(3, 11).sum(axis=0)),
            ],
            options={"ftol": 1e-10, "maxiter": 500},
        )
        self.assertTrue(primal.success, primal.message)
        np.testing.assert_allclose(primal.x, allocation.ravel(), atol=2e-5)

    def test_chase_release_and_missing_phases(self):
        clock = ChaseBudget()
        rows = [
            dict(inn=i, role=1, stage=0, n=12, actual=[6 if i else 12]) for i in (0, 1)
        ]
        clock.queue("2022-05-01", rows)
        np.testing.assert_array_equal(clock.before("2023-03-01"), LENGTHS)
        clock.queue("2023-03-03", rows)
        np.testing.assert_array_equal(clock.before("2023-03-03"), LENGTHS)
        np.testing.assert_array_equal(clock.before("2023-03-04"), [18, 54, 30])
