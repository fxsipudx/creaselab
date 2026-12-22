import unittest

import numpy as np

import batting_brain as bb


def moment(rng, i):
    opts = [dict(p=f"p{j}", pos=float(j + 3), hand=int(rng.random() < 0.3), rr=float(rng.normal(0, 0.1)), ro=0.0, tr=0.0, to=0.0) for j in range(6)]
    # Captains here follow the usual order, but like a left-right pair.
    want = [-1.2 * j + 1.5 * (o["hand"] != 0) + rng.gumbel() for j, o in enumerate(opts)]
    return dict(id=str(i), h=1, lost=1, mate_hand=0, opts=opts, who=f"p{int(np.argmax(want))}")


class Batting(unittest.TestCase):
    def test_usual_position_uses_only_earlier_matches(self):
        history = {"a": [("2020-01-01", 1), ("2021-01-01", 11)]}
        self.assertEqual(bb.usual(history, "a", "2020-06-01"), (1 + 17) / 3)
        self.assertEqual(bb.usual(history, "a", "2020-01-01"), 8.5)

    def test_choice_model_learns_a_planted_habit_and_is_honest(self):
        rng = np.random.default_rng(0)
        rows = [moment(rng, i) for i in range(2500)]
        train, test = rows[:1800], rows[1800:]
        loss = {}
        for simple in (True, False):
            b = bb.choice_fit(train, simple)
            p = [bb.choice_p(r, b, simple) for r in test]
            loss[simple] = np.mean([-np.log(q[int(r["who"][1])]) for q, r in zip(p, test)])
        self.assertLess(loss[False], loss[True] - 0.05)
        flat = np.concatenate(p)
        was = np.concatenate([[o["p"] == r["who"] for o in r["opts"]] for r in test])
        low = flat < 0.07
        self.assertAlmostEqual(flat[low].mean(), was[low].mean(), delta=0.015)

    def test_a_substitute_is_not_known_before_he_comes_in(self):
        m = dict(info=dict(registry=dict(people=dict(A="a", B="b", C="c")), players=dict(X=["A", "B", "C"])), innings=[dict(overs=[dict(deliveries=[dict(replacements=dict(match=[dict(team="X", **{"in": "C", "out": "A"})]))])])])
        self.assertEqual(bb.side_now(m)["X"], {"a", "b"})


if __name__ == "__main__":
    unittest.main()
