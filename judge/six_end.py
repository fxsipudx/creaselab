"""Chases nearly won: the section "A chase that is nearly won" in docs/research/next-six.md.

    PYTHONPATH=.:judge python judge/six_end.py YEAR      # one season's forecasts to leap-results/next6-end-YEAR.pkl
    PYTHONPATH=.:judge python judge/six_end.py score 2020 2021 2022 2023
    PYTHONPATH=.:judge python judge/six_end.py board     # the scoreboard-only brain, for companion/sixes.py

The winner is `blend`: what the page and the recorder use.
"""

import pickle
import sys
from pathlib import Path

import numpy as np

import next1
import six_chain
import six_direct

HERE = Path("leap-results")


def ends(X, cols):
    need, left, chase = X[:, cols.index("runs_needed")], X[:, cols.index("legal_left")], X[:, cols.index("innings")] == 1
    return (chase & (need <= 22)) | (left <= 3)


def possible(chain, direct):
    """Direct with nothing where Chain's rules allow nothing."""
    p = np.where(chain < 1e-6, 0, direct)
    return p / p.sum(1, keepdims=True)


def candidates(chain, direct, close):
    mix = lambda d: (chain + d) / 2
    c = mix(possible(chain, direct))
    return dict(A=mix(direct), B=chain, C=c, D=np.where(close[:, None], chain, c))


def blend(chain, direct, X, cols, target):
    """The rule's pick: D for six balls, C for the rest of the over. The floor is the exam's."""
    close = (X[:, cols.index("innings")] == 1) & (X[:, cols.index("runs_needed")] <= 6)
    p = candidates(chain, direct, close)["D" if target == "six" else "C"] + 1e-9
    return p / p.sum(1, keepdims=True)


def brain(model, X, target):
    """`model` is dict(cols, chain, six, over), fitted. X has all of cols."""
    cols = list(model["cols"])
    return blend(six_chain.predict(model["chain"], X, cols, target=target), six_direct.predict(model[target], X, cols), X, cols, target)


def board():
    """Block A only, on every season: what the exam compared the brain with. Kept and never refitted during the count."""
    out = HERE / "next6-board.pkl"
    assert not out.exists(), "it is frozen: the live count compares with this one"
    with open(HERE / "next6.pkl", "rb") as f:
        T = pickle.load(f)
    a = T["X"], T["Y"], T["ids"], T["cols"], T["blocks"]["A"]
    out.write_bytes(pickle.dumps(dict(cols=list(T["cols"]), chain=six_chain.fit(*a), **{t: six_direct.fit(*a, target=t) for t in ("six", "over")})))


def season(year):
    with open(HERE / "next6.pkl", "rb") as f:
        T = pickle.load(f)
    b, cols, ys = T["blocks"], T["cols"], np.array([i[2] for i in T["ids"]])
    use, old, now = b["A"] + b["B"] + b["C"], ys < year, np.flatnonzero((ys == year) & ends(T["X"], T["cols"]))
    ids, out = [i for i, k in zip(T["ids"], old) if k], dict(ids=[T["ids"][i] for i in now], X=T["X"][now], Y=T["Y"][now], cols=cols)
    chain = six_chain.fit(T["X"][old], T["Y"][old], ids, cols, use)
    for target in ("six", "over"):
        direct = six_direct.fit(T["X"][old], T["Y"][old], ids, cols, use, target=target)
        out[target] = six_chain.predict(chain, T["X"][now], cols, target=target), six_direct.predict(direct, T["X"][now], cols)
    (HERE / f"next6-end-{year}.pkl").write_bytes(pickle.dumps(out))
    print(year, len(now), "balls", flush=True)


def score(years):
    T = [pickle.loads((HERE / f"next6-end-{y}.pkl").read_bytes()) for y in years]
    X, Y, match = np.vstack([t["X"] for t in T]), np.vstack([t["Y"] for t in T]), np.array([i[0] + i[1] for t in T for i in t["ids"]])
    cols, ten = T[0]["cols"], [3, 4, 8, 9]
    need, chase = X[:, cols.index("runs_needed")], X[:, cols.index("innings")] == 1
    for target, (r, w) in (("six", (0, 1)), ("over", (3, 4))):
        P = candidates(*(np.vstack([t[target][k] for t in T]) for k in (0, 1)), chase & (need <= 6))
        y = next1.box(Y[:, r], Y[:, w])
        L = {k: next1.loss(np.maximum(p, 1e-9), y) for k, p in P.items()}
        for a, z in (("B", "A"), ("C", "A"), ("D", "A"), ("B", "C"), ("D", "C")):
            print(target, f"{a} against {z}: %+.4f [%+.4f, %+.4f] %d matches" % next1.change(L[a], L[z], match))
        for name, k in (("1-3 needed", chase & (need <= 3)), ("4-6", chase & (need > 3) & (need <= 6)), ("7-22", chase & (need > 6)), ("last balls, first innings", ~chase)):
            print(f"  {name:26}{k.sum():6} balls  loss", " ".join(f"{q} {L[q][k].mean():.4f}" for q in P), " 10 or more:", " ".join(f"{q} {P[q][k][:, ten].sum(1).mean():.1%}" for q in P), f"happened {np.isin(y[k], ten).mean():.1%}")


if __name__ == "__main__":
    if sys.argv[1] == "score":
        score(sys.argv[2:])
    elif sys.argv[1] == "board":
        board()
    else:
        season(int(sys.argv[1]))
