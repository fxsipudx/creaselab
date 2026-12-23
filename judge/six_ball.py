"""The very next ball: the last section of docs/research/next-six.md.

    PYTHONPATH=.:judge OPENBLAS_NUM_THREADS=1 .venv/bin/python -B judge/six_ball.py
"""

import pickle

import numpy as np
from numba import njit, prange

import six_chain as chain

NAMES = ["dot", "one", "two or three", "four", "six", "wicket", "extra"]
# six_chain.GROUPS to the seven outcomes the page names
TO = np.array([0, 1, 2, 2, 3, 4, 5, 5, 6, 6, 6, 6, 6, 6, 5, 5])


@njit(parallel=True)
def balls(X, W, fhm, use):
    out = np.zeros((len(X), chain.NG))
    for n in prange(len(X)):
        chain.group_probs(X[n] * use, np.zeros(chain.NFEAT), W, fhm, int(X[n, chain.FH] > 0), out[n])
    return out


def seven(p):
    out = np.zeros((len(p), 7))
    np.add.at(out.T, TO, p.T)
    return out


def main():
    with open("leap-results/next6.pkl", "rb") as f:
        t = pickle.load(f)
    X, Y, ids, cols = t["X"].astype(float), t["Y"], t["ids"], t["cols"]
    assert list(cols) == list(chain.COLS)
    year, league = np.array([i[2] for i in ids]), np.array([i[0] for i in ids])
    match = np.unique([f"{i[0]}{i[1]}" for i in ids], return_inverse=True)[1]
    truth = TO[chain.classes(Y, t["ycols"])]
    A = t["blocks"]["A"]
    said = {"A": np.zeros((len(X), 7)), "ABC": np.zeros((len(X), 7))}
    for y in (2024, 2025, 2026):
        old, now = year < y, year == y
        for name, use in (("A", A), ("ABC", A + t["blocks"]["B"] + t["blocks"]["C"])):
            m = chain.fit(X[old], Y[old], [i for i, k in zip(ids, old) if k], cols, use)
            said[name][now] = seven(balls(X[now], m["W"], m["fhm"], m["mask"]))
    rng = np.random.default_rng(6)
    for g in ("ipl", "bbl"):
        k = (year >= 2024) & (league == g)
        r = np.arange(k.sum())
        gain = np.log(said["A"][k][r, truth[k]]) - np.log(said["ABC"][k][r, truth[k]])
        each = np.array([gain[match[k] == i].mean() for i in np.unique(match[k])])
        low, high = np.percentile(each[rng.integers(0, len(each), (10000, len(each)))].mean(1), [2.5, 97.5])
        print(f"{g}: change {each.mean():+.4f} [{low:+.4f}, {high:+.4f}], {len(each)} matches, {k.sum()} balls")
        for j, name in enumerate(NAMES):
            p, z = said["ABC"][k][:, j], truth[k] == j
            top = p >= np.quantile(p, 0.9)
            print(f"  {name:13} all {p.mean():6.1%} {z.mean():6.1%}   most likely tenth {p[top].mean():6.1%} {z[top].mean():6.1%}", "" if abs(p.mean() - z.mean()) <= 0.015 and abs(p[top].mean() - z[top].mean()) <= 0.03 else "FAILS")


if __name__ == "__main__":
    main()
