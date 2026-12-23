"""The next six balls: the winner, and its one exam. Rules: docs/research/next-six.md.

    PYTHONPATH=.:judge python judge/six_table.py       # builds leap-results/next6.pkl
    PYTHONPATH=.:judge python judge/six_exam.py check  # development years again, from this code
    PYTHONPATH=.:judge python judge/six_exam.py OPEN   # 2024-26, once

Fixed before the exam: the plain average of six_chain and six_direct, blocks A, B and C.
"""
import pickle
import sys
from pathlib import Path

import numpy as np

import next1
import six_chain
import six_direct

LOG = Path("leap-results/next6-exam.txt")


def blend(T, train, X, use, target):
    ids = [i for i, k in zip(T["ids"], train) if k]
    a = six_chain.predict(six_chain.fit(T["X"][train], T["Y"][train], ids, T["cols"], use), X, T["cols"], target=target)
    b = six_direct.predict(six_direct.fit(T["X"][train], T["Y"][train], ids, T["cols"], use, target=target), X, T["cols"])
    p = (a + b) / 2 + 1e-9
    return p / p.sum(1, keepdims=True)


def run(years, level):
    T = pickle.load(open("leap-results/next6.pkl", "rb"))
    b, year = T["blocks"], np.array([int(i[2]) for i in T["ids"]])
    c = {k: n for n, k in enumerate(T["ycols"])}
    at = np.flatnonzero(np.isin(year, list(years)))
    match, league = np.array([i[0] + i[1] for i in T["ids"]])[at], np.array([i[0] for i in T["ids"]])[at]
    out = []
    for target, end in (("six", "6"), ("over", "_over_rest")):
        y = next1.box(T["Y"][at, c["runs" + end]], T["Y"][at, c["wkts" + end]])
        P = {}
        for name, use in (("board", b["A"]), ("brain", b["A"] + b["B"] + b["C"])):
            P[name] = np.zeros((len(at), 10))
            for v in years:
                P[name][year[at] == v] = blend(T, year < v, T["X"][at][year[at] == v], use, target)
        L = {k: next1.loss(p, y) for k, p in P.items()}
        for name, k in [("both", league != ""), ("ipl", league == "ipl"), ("bbl", league == "bbl")] + [(f"{g} {v}", (league == g) & (year[at] == v)) for g in ("ipl", "bbl") for v in years]:
            e, lo, hi, n = next1.change(L["brain"][k], L["board"][k], match[k], level)
            t = next1.tenth(P["brain"][k], y[k])
            near = all(abs(said - got) <= 0.04 for said, got, _ in t.values())
            word = ("PASS" if hi < 0 and near else "fail") if name in ("ipl", "bbl") else ""
            out.append(f"{target:4} {name:9} {e:+.5f} [{lo:+.5f}, {hi:+.5f}] {n} matches | wicket said {t['wicket'][0]}, happened {t['wicket'][1]} | 10 or more said {t['ten or more'][0]}, happened {t['ten or more'][1]} {word}")
    return "\n".join(out)


if __name__ == "__main__":
    if sys.argv[1] == "check":
        print(run(range(2020, 2024), 0.90))
    elif sys.argv[1] == "OPEN":
        assert not LOG.exists(), "the exam has been opened: see leap-results/next6-exam.txt"
        LOG.write_text(run(range(2024, 2027), 0.95) + "\n")
        print(LOG.read_text())
