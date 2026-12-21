import unittest
from types import SimpleNamespace

import numpy as np

from state_occupancy import observed, split, tally
from test_over import delivery
from test_two_over import binary
from two_over_kernel import simulate


class OccupancyTests(unittest.TestCase):
    def test_exposure_hazard_and_unmatched(self):
        x = np.zeros((2, 12, 2, 3, 2))
        x[:, 2, 0, 0] = [[2, 0.4], [1, 0.1]]
        x[1, 5, 1, 2] = [0.5, 0.05]
        np.testing.assert_allclose(
            split(x), [0.25, 0.15, 0.15, -0.05, 0, 0, 0.5], atol=1e-12
        )

    def test_reindexed_survivor_and_incoming_across_overs(self):
        args = binary()
        args[2][:, 1] = -np.inf
        args[2][:, 5] = 0
        args[3][:, :, 2:] = -np.inf
        args[3][:, :, 5] = 0
        args[3][:, :, 0] = -np.inf
        u = np.zeros((2, 27))
        # Final legal ball wicket. Survivor faces a single, incoming
        # faces the second dismissal; the other path has no wicket.
        u[0, [6, 16]] = 0.8
        trace = np.empty((2, 3), dtype=np.int64)
        audit = np.empty((2, 26), dtype=np.int16)
        traced = simulate(u, *args, np.zeros((2, 2)), trace, audit=audit)[0]
        np.testing.assert_array_equal(traced[:, 0], simulate(u, *args)[0][:, 3])
        cells, hits, info, choices = tally(trace, audit, 2)
        np.testing.assert_array_equal(cells[6, 0, 0], [0.5, 0])
        np.testing.assert_array_equal(cells[7, 1, 0], [0.5, 0.5])
        self.assertEqual(hits[5], 0.5)
        self.assertEqual(info[4], 0)
        self.assertEqual(choices.sum(), 0.5)

    def test_illegal_non_striker_wicket_and_pressure(self):
        wide = dict(
            delivery("A", 0),
            extras={"wides": 1},
            runs=dict(total=1, batter=0),
            wickets=[dict(kind="run out", player_out="Y")],
        )
        ball = dict(
            delivery("A", 0),
            non_striker="Z",
            wickets=[dict(kind="caught", player_out="X")],
        )
        w = SimpleNamespace(key=("m", 2, 18), need=25, left=2)
        y = SimpleNamespace(first_over_falls=2, wickets=2, second=None)
        cells, hits, info, _ = observed(w, y, [dict(deliveries=[wide, ball])], [])
        np.testing.assert_array_equal(cells[0, 0, 2], [1, 1])
        self.assertEqual(hits[0], 1)
        self.assertEqual(info[2], 12)
        self.assertEqual(info[4], 0)

    def test_rejected_path_has_no_exposure(self):
        trace = np.array([[0, -1, -1], [-1, 0, 0]])
        audit = np.zeros((2, 26), dtype=np.int16)
        cells, hits, info, _ = tally(trace, audit, 1)
        self.assertEqual(cells.sum() + hits.sum(), 0)
        self.assertEqual(info[1], 1)
