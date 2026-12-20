import unittest
from copy import deepcopy
import numpy as np
from live_types import predict_types, adapt, encode, LEVELS
from live_data import history_features
from live_context_check import context


class TestContext(unittest.TestCase):
    def test_free_hit_survives_wide_and_faced_is_striker_specific(self):
        deliveries = [
            {"batter": "X", "extras": {"noballs": 1}},
            {"batter": "Y", "extras": {"wides": 1}},
            {"batter": "Y"},
            {"batter": "X"},
        ]
        match = {
            "info": {"dates": ["2022-05-01"]},
            "innings": [
                {"overs": [{"over": 0, "deliveries": deliveries}]},
                {"overs": [{"over": 0, "deliveries": [{"batter": "X"}]}]},
            ],
        }
        x = context([("m", match)])
        np.testing.assert_array_equal(x[:, 0], [1, 1, 1, 0, 1])
        np.testing.assert_allclose(x[:, 1], [0, 0, 0, np.log(2), 0])
        np.testing.assert_array_equal(x[:, 2], [0, 1, 1, 0, 0])


LS, LI, VA = LEVELS
FIELDS = ("length", "line", "variation")
pick = lambda v, i: v[i % len(v)]
tgt = lambda a, b, c: {"length": a, "line": b, "variation": c}
full = lambda i: tgt(pick(LS, i), pick(LI, i), pick(VA, i))
prior = lambda n: np.hstack(
    [np.tile(np.full(len(v), 1.0 / len(v)), (n, 1)) for v in LEVELS]
)


def ball(
    year=2019,
    mid="m1",
    inn=1,
    bowler="bw",
    batter="bt",
    phase=1,
    history=(),
    target=None,
):
    return dict(
        year=year,
        id=mid,
        inn=inn,
        bowler=bowler,
        batter=batter,
        phase=phase,
        state={},
        history=history,
        previous=(),
        targets=dict(target or {}),
    )


def blocks(x):
    return np.split(x, np.cumsum([len(v) for v in LEVELS])[:-1], axis=1)


def expected(rows, p, i):
    ans = []
    for f, vals in enumerate(LEVELS):
        counts = np.zeros(len(vals))
        start = sum(len(v) for v in LEVELS[:f])
        for row in rows[:i]:
            lab = row["targets"].get(FIELDS[f])
            if lab in vals:
                counts[vals.index(lab)] += 1
        ans.append(
            (12 * p[i, start : start + len(vals)] + counts) / (12 + counts.sum())
        )
    return np.concatenate(ans)


class TestAdapt(unittest.TestCase):
    def test_posterior_missing_and_resets(self):
        rows = [
            ball(target=full(0)),
            ball(target={"length": pick(LS, 1), "variation": pick(VA, 1)}),
            ball(target=full(2)),
            ball(target=full(3)),
        ]
        rows += [
            ball(bowler="bw2", target=full(4)),
            ball(bowler="bw2", inn=2, target=full(5)),
            ball(bowler="bw2", inn=2, mid="m2", target=full(6)),
        ]
        p = prior(len(rows))
        out = adapt(deepcopy(rows), p.copy(), alpha=12)
        self.assertIsInstance(out, np.ndarray)
        self.assertEqual(out.shape, (len(rows), 24))
        np.testing.assert_allclose(out[0], p[0])
        np.testing.assert_allclose(out[3], expected(rows, p, 3), rtol=1e-7, atol=1e-9)
        for i in (4, 5, 6):
            np.testing.assert_allclose(out[i], p[i])

    def test_current_target_affects_only_later_rows(self):
        rows = [ball(target=full(0)), ball(target=full(1)), ball(target=full(2))]
        other = deepcopy(rows)
        other[1]["targets"]["length"] = pick(LS, 2)
        a = adapt(rows, prior(3), alpha=12)
        b = adapt(other, prior(3), alpha=12)
        np.testing.assert_allclose(a[:2], b[:2])
        self.assertFalse(np.allclose(a[2], b[2]))


def toy_rows():
    n = max(map(len, LEVELS))
    rows = [
        ball(
            mid="tr" + str(i % 2),
            inn=1 + i % 2,
            bowler="bw" + str(i % 2),
            batter="bt" + str(i % 3),
            phase=1 + i % 3,
            target=full(i),
        )
        for rep in range(3)
        for i in range(n)
    ]
    return rows + [
        ball(year=2020, mid="te", bowler="bw0", batter="bt0", target=full(0))
        for _ in range(4)
    ]


class TestLive(unittest.TestCase):
    def test_predict_types_yearly_probs_and_target_blindness(self):
        np.random.seed(0)
        rows = toy_rows()
        out = np.asarray(predict_types(rows))
        old = np.array([r["year"] == 2019 for r in rows])
        new = ~old
        self.assertEqual(out.shape, (len(rows), 24))
        self.assertTrue(np.isnan(out[old]).all())
        self.assertTrue(np.isfinite(out[new]).all())
        for part in blocks(out[new]):
            self.assertTrue((part >= -1e-9).all())
            np.testing.assert_allclose(
                part.sum(axis=1), np.ones(part.shape[0]), atol=1e-6
            )
        changed = deepcopy(rows)
        for r in changed:
            if r["year"] == 2020:
                r["targets"] = full(1)
        np.random.seed(0)
        out2 = np.asarray(predict_types(changed))
        np.testing.assert_allclose(out[new], out2[new])

    def test_history_features_ignore_targets_and_mix_order(self):
        h1 = (pick(LS, 0), pick(LI, 0), pick(VA, 0), "dot", "bw")
        h2 = (pick(LS, 1), pick(LI, 1), pick(VA, 1), "boundary", "bw")
        rows = [
            ball(history=(h1, h2), target=full(0)),
            ball(history=(h2, h1), target=full(0)),
        ]
        lag, mix = history_features(rows)
        changed = deepcopy(rows)
        for r in changed:
            r["targets"] = full(2)
        lag2, mix2 = history_features(changed)
        np.testing.assert_allclose(lag, lag2)
        np.testing.assert_allclose(mix, mix2)
        np.testing.assert_allclose(mix[0], mix[1])
        self.assertFalse(np.allclose(lag[0], lag[1]))


if __name__ == "__main__":
    unittest.main()
