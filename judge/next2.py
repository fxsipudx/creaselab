"""Development scores for the next six balls, 2020-23. Rules: docs/research/next-six.md.

    PYTHONPATH=.:judge python judge/next2.py score DATA DIRECT_PREDS CHAIN_PREDS
    PYTHONPATH=.:judge python judge/next2.py memory DATA MODEL.py
"""
import importlib.util
import pickle
import sys

import numpy as np

import next1

STEPS = ("A", "AB", "ABC", "ABCD1", "ABCD1D2")


def data(path):
    T = pickle.load(open(path, "rb"))
    at = np.flatnonzero(next1.rows(T["ids"]))
    c = {k: n for n, k in enumerate(T["ycols"])}
    y = {t: next1.box(T["Y"][at, c["runs" + e]], T["Y"][at, c["wkts" + e]]) for t, e in (("six", "6"), ("over", "_over_rest"))}
    return T, at, y, np.array([i[0] + i[1] for i in T["ids"]])[at]


def line(name, new, old, match, level=0.90):
    e, lo, hi, n = next1.change(new, old, match, level)
    print(f"  {name:34} {e:+.5f} [{lo:+.5f}, {hi:+.5f}] {n} matches{'  *' if hi < 0 else ''}")


def score(path, *files):
    T, at, y, match = data(path)
    league = np.array([i[0] for i in T["ids"]])[at]
    P = {}
    for name, f in zip(("direct", "chain"), files):
        q = pickle.load(open(f, "rb"))
        assert np.array_equal(q["index"], at), name
        P[name] = q["P"]
    for t in ("six", "over"):
        print(f"== {t}")
        get = lambda name, step: np.asarray(P[name][t][step], float)
        fair = lambda p: (p + 1e-9) / (p + 1e-9).sum(1, keepdims=True)
        L = {(m, s): next1.loss(fair(get(m, s)), y[t]) for m in P for s in STEPS}
        if len(P) == 2:
            for s in STEPS:
                L["average", s] = next1.loss(fair((get("direct", s) + get("chain", s)) / 2), y[t])
        names = list(P) + (["average"] if len(P) == 2 else [])
        full = STEPS[-1]
        for m in names:
            print(m, "loss by step", [round(float(np.bincount(np.unique(match, return_inverse=True)[1], L[m, s]).dot(1 / np.bincount(np.unique(match, return_inverse=True)[1])) / len(set(match))), 5) for s in STEPS])
            for a, b in zip(STEPS, STEPS[1:]):
                line(f"{b} against {a}", L[m, b], L[m, a], match)
            line("everything against scoreboard", L[m, full], L[m, "A"], match)
            for g in ("ipl", "bbl"):
                k = league == g
                line(f"  {g}", L[m, full][k], L[m, "A"][k], match[k])
            p = fair(get(m, full) if m != "average" else (get("direct", full) + get("chain", full)) / 2)
            print("  most worried tenth (said, happened, usual)", next1.tenth(p, y[t]))
        if len(P) == 2:
            line("chain against direct", L["chain", full], L["direct", full], match)
            line("average against direct", L["average", full], L["direct", full], match)
            line("average against chain", L["average", full], L["chain", full], match)


def borrowed(T, at, cols, seed=3):
    """For each row, one from another match that the scoreboard cannot tell apart. -1 if none."""
    c = {k: n for n, k in enumerate(T["cols"])}
    X, rng = T["X"][at], np.random.default_rng(seed)
    match = np.array([i[1] for i in T["ids"]])[at]
    same = X[:, [c[k] for k in ("league", "innings", "over_balls", "wickets", "runs_l6", "wkts_l6", "free_hit")]].astype(int)
    over = (X[:, c["legal_bowled"]] // 6).astype(int)
    pools = {}
    for n, k in enumerate(map(tuple, np.column_stack([same, over]))):
        pools.setdefault(k, []).append(n)
    pick = np.full(len(at), -1)
    for n in range(len(at)):
        near = sum((pools.get((*same[n], over[n] + d), []) for d in (-1, 0, 1)), [])
        near = [k for k in near if match[k] != match[n]]
        if near:
            pick[n] = near[rng.integers(len(near))]
    return pick


def memory(path, code):
    spec = importlib.util.spec_from_file_location("model", code)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    T, at, y, match = data(path)
    year, cols, b = np.array([int(i[2]) for i in T["ids"]]), T["cols"], T["blocks"]
    use = [k for s in ("A", "B", "C", "D1", "D2") for k in b[s]]
    pick = borrowed(T, at, cols)
    ok = pick >= 0
    print("rows with a match to borrow from", ok.mean().round(3))
    X = T["X"][at]
    swap = {}
    for name, block in (("D1", b["D1"]), ("D2", b["D2"]), ("D1 and D2", b["D1"] + b["D2"])):
        Z = X.copy()
        for k in block:
            if k != "over_runs":
                Z[ok, cols.index(k)] = X[pick[ok], cols.index(k)]
        swap[name] = Z
    real, fake = np.zeros((len(at), 10)), {k: np.zeros((len(at), 10)) for k in swap}
    for v in range(2020, 2024):
        old, now = year < v, year[at] == v
        fit = m.fit(T["X"][old], T["Y"][old], [i for i, o in zip(T["ids"], old) if o], cols, use, target="six")
        real[now] = m.predict(fit, X[now], cols)
        for k in swap:
            fake[k][now] = m.predict(fit, swap[k][now], cols)
    for k in swap:
        line(f"real {k} against borrowed", next1.loss(real, y["six"])[ok], next1.loss(fake[k], y["six"])[ok], match[ok])


if __name__ == "__main__":
    dict(score=score, memory=memory)[sys.argv[1]](*sys.argv[2:])
