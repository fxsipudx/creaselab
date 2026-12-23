"""The start of an innings: the section "The start of an innings" in docs/research/next-six.md.

    PYTHONPATH=.:judge python judge/six_start.py YEAR    # that season's brain on overs 1-6 of it and the two seasons before, to leap-results/next6-start-YEAR.pkl
    PYTHONPATH=.:judge python judge/six_start.py dev     # the six candidates, 2020-23
    PYTHONPATH=.:judge python judge/six_start.py check P 0.1    # 2024-26, for the one chosen
"""

import pickle
import sys
from pathlib import Path

import numpy as np

import next1
import six_chain
import six_direct
import six_end

HERE = Path("leap-results")
STEP = np.array([0, 1, 2, 3, 4] * 2, float)  # the run box, whatever the wickets
GAMES, OVERS = 100, 36
STRETCH = {"P": (("both", 0, 36),), "Q": ((0, 0, 36), (1, 0, 36)), "R": ((0, 0, 12), (0, 12, 36), (1, 0, 12), (1, 12, 36))}


def table():
    with open(HERE / "next6.pkl", "rb") as f:
        return pickle.load(f)


def season(year):
    T = table()
    b, X, Y, cols, ys = T["blocks"], T["X"], T["Y"], T["cols"], np.array([int(i[2]) for i in T["ids"]])
    use, old = b["A"] + b["B"] + b["C"], ys < year
    at = np.flatnonzero((ys <= year) & (ys >= year - 2) & (X[:, cols.index("legal_bowled")] < OVERS))
    ids = [i for i, k in zip(T["ids"], old) if k]
    model = dict(cols=cols, chain=six_chain.fit(X[old], Y[old], ids, cols, use), six=six_direct.fit(X[old], Y[old], ids, cols, use, target="six"))
    p = six_end.brain(model, X[at], "six")
    (HERE / f"next6-start-{year}.pkl").write_bytes(pickle.dumps(dict(at=at, p=p, model=model)))
    print(year, len(at), "balls", flush=True)


def tilted(p, t):
    q = p * np.exp(np.multiply.outer(t, STEP))
    return q / q.sum(-1, keepdims=True)


def tilt(p, y, match, looks, spread):
    """The one number that best fits these forecasts to what came, pulled towards nought. Newton's method."""
    _, inv = np.unique(match, return_inverse=True)
    w = looks / np.bincount(inv)[inv]
    t = 0.0
    for _ in range(30):
        q = tilted(p, t)
        mean = q @ STEP
        slope = w @ (STEP[y] - mean) - t / spread**2
        move = slope / (w @ (q @ STEP**2 - mean**2) + 1 / spread**2)
        t += move
        if abs(move) < 1e-9:
            break
    return t


def load(years):
    """For each season: rows with league, innings, ball, date, match, box and the brain's chances."""
    T = table()
    n, inn = T["X"][:, T["cols"].index("legal_bowled")], T["X"][:, T["cols"].index("innings")]
    for year in years:
        d = pickle.loads((HERE / f"next6-start-{year}.pkl").read_bytes())
        at, ids = d["at"], [T["ids"][k] for k in d["at"]]
        yield year, dict(p=d["p"], n=n[at], innings=inn[at], y=next1.box(T["Y"][at, 0], T["Y"][at, 1]), league=np.array([i[0] for i in ids]), match=np.array([i[0] + i[1] for i in ids]),
                         year=np.array([int(i[2]) for i in ids]), day=np.array([T["date"][k] for k in at]))


def run(d, year, kind, spread):
    """The season's forecasts with the tilt each match would have had on its day."""
    out, seen = d["p"].copy(), []
    for league in ("ipl", "bbl"):
        L = d["league"] == league
        for day in np.unique(d["day"][L & (d["year"] == year)]):
            order = sorted({(a, m) for a, m in zip(d["day"][L], d["match"][L]) if a < day})[-GAMES:]
            before = L & np.isin(d["match"], [m for _, m in order])
            for innings, lo, hi in STRETCH[kind]:
                part = (d["n"] >= lo) & (d["n"] < hi) & (np.True_ if innings == "both" else d["innings"] == innings)
                k, now = before & part, L & (d["day"] == day) & part
                looks = (hi - lo) / 6 * (2 if innings == "both" else 1)
                t = tilt(d["p"][k], d["y"][k], d["match"][k], looks, spread)
                out[now] = tilted(d["p"][now], t)
                seen.append((league, innings, lo, day, t))
    return out, seen


def today(model):
    """The tilts for the next match, from the last matches in the table: [league][innings][balls 0-11, balls 12-35]."""
    T = table()
    X, cols = T["X"], T["cols"]
    n, inn, lg, out = X[:, cols.index("legal_bowled")], X[:, cols.index("innings")], np.array([i[0] for i in T["ids"]]), []
    match, day = np.array([i[0] + i[1] for i in T["ids"]]), np.array(T["date"])
    for league in ("ipl", "bbl"):
        L = lg == league
        last = [m for _, m in sorted(set(zip(day[L].tolist(), match[L].tolist())))[-GAMES:]]
        at = np.flatnonzero(L & (n < OVERS) & np.isin(match, last))
        p, y, t = six_end.brain(model, X[at], "six"), next1.box(T["Y"][at, 0], T["Y"][at, 1]), []
        for innings, lo, hi in STRETCH["R"]:
            k = (inn[at] == innings) & (n[at] >= lo) & (n[at] < hi)
            t.append(round(float(tilt(p[k], y[k], match[at][k], (hi - lo) / 6, 0.1)), 4))
        out.append([t[:2], t[2:]])
    return out


def score(years, kinds, level=0.90):
    D = list(load(years))
    now = [d["year"] == y for y, d in D]
    cat = lambda c: np.concatenate([d[c][k] for (_, d), k in zip(D, now)])
    p, y, match, league, n, inn, yr = (cat(c) for c in ("p", "y", "match", "league", "n", "innings", "year"))
    base, out = next1.loss(p, y), {}
    for kind, spread in kinds:
        got = [run(d, v, kind, spread) for v, d in D]
        q = np.concatenate([g[0][k] for g, k in zip(got, now)])
        L = next1.loss(q, y)
        out[kind, spread] = next1.change(L, base, match, level)
        print(kind, spread, "all  %+.5f [%+.5f, %+.5f] %d matches" % out[kind, spread], " ".join("%s %+.5f [%+.5f, %+.5f]" % ((g,) + next1.change(L[league == g], base[league == g], match[league == g], level)[:3]) for g in ("ipl", "bbl")))
        if len(kinds) == 1:
            ten = [3, 4, 8, 9]
            for g in ("ipl", "bbl"):
                for i in (0, 1):
                    for v in list(years) + ["25-26"]:
                        for lo, hi in ((0, 12), (12, 36)):
                            k = (league == g) & (inn == i) & (n >= lo) & (n < hi) & ((yr >= 2025) if v == "25-26" else (yr == v))
                            if k.any():
                                print(f"  {g} innings {i + 1} {v} balls {lo}-{hi - 1}: 10 or more: brain {p[k][:, ten].sum(1).mean():.1%} tilted {q[k][:, ten].sum(1).mean():.1%} happened {np.isin(y[k], ten).mean():.1%} ({len(set(match[k]))} matches)")
            for g in got:
                print("  tilts at the last day:", [(a, b, c, round(t, 3)) for a, b, c, day, t in g[1][-8:]])
    return out


if __name__ == "__main__":
    if sys.argv[1] == "dev":
        score(range(2020, 2024), [(k, s) for k in "PQR" for s in (0.1, 0.2)])
    elif sys.argv[1] == "check":
        score(range(2024, 2027), [(sys.argv[2], float(sys.argv[3]))], 0.95)
    else:
        season(int(sys.argv[1]))
