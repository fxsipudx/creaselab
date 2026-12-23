"""Do a batter's slow and strong lengths hold in later seasons? Rules: docs/research/how-to-bowl.md.

    PYTHONPATH=.:judge python judge/bowlto1.py develop
    PYTHONPATH=.:judge python judge/bowlto1.py exam LINE      # once
"""
import sys

import numpy as np
import pandas as pd

import weak1

K = weak1.K
TOSS = weak1.LENGTHS.index("FULL_TOSS")


def settled(d, past):
    """Only balls to batters with 200 earlier balls of that pace or spin: tail-enders fare badly
    against some lengths, which would give every proper batter the same names."""
    n = past.groupby(["batid", "spin"]).size()
    return d[n.reindex(list(zip(d.batid, d.spin))).fillna(0).to_numpy() >= 200]


def record(past):
    """(batter, spin, length) -> corrected a, for lengths that may be named; and each batter's twin."""
    past = settled(past, past)
    x = past.assign(x=past.r - past.groupby(["bbl", "h", "spin", "length"]).r.transform("mean"))
    g = x.groupby(["batid", "spin"]).x.agg(["sum", "size"])
    own = g["sum"] / (g["size"] + K)
    t = x.groupby(["batid", "spin", "length"]).x.agg(["sum", "size"]).reset_index()
    who = list(zip(t.batid, t.spin))
    t["a"] = (t["sum"] - t["size"] * own.reindex(who).to_numpy()) / (t["size"] + K)
    enough = t["size"] >= 60
    many = t[enough].groupby(["batid", "spin"]).size()
    ok = enough & (t.length != TOSS) & (g["size"].reindex(who).to_numpy() >= 200) & (many.reindex(who).fillna(0).to_numpy() >= 2)
    a = {(p, s, k): v for p, s, k, v in zip(t.batid[ok], t.spin[ok], t.length[ok], t.a[ok])}
    twin = {}
    for spin in (0, 1):
        r = sorted({(p, s) for p, s, _ in a if s == spin}, key=lambda z: own[z])
        for n, z in enumerate(r):
            if len(r) > 1:
                twin[z] = r[n + 1] if n + 1 < len(r) else r[n - 1]
    return a, twin


def season(d, y):
    """The season's balls with their extra against the season itself, and what was said before it."""
    now = settled(d[d.year == y], d[d.year < y]).copy()
    now["x"] = now.r - now.groupby(["bbl", "h", "spin", "length"]).r.transform("mean")
    a, twin = record(d[d.year < y])
    z = list(zip(now.batid, now.spin, now.length))
    now["a"] = [a.get(k, 0.0) for k in z]
    now["wrong"] = [a.get((*twin[p, s], k), 0.0) if (p, s) in twin else 0.0 for p, s, k in z]
    return now


def effect(d, col, sign, line, seed=11):
    """Named length minus the batter's other balls, and 10,000 redraws of whole matches."""
    named = d[col] * sign >= line
    unit = pd.factorize(pd.Series(list(zip(d.year, d.batid, d.spin))))[0]
    match, ids = pd.factorize(d.i)
    use = np.bincount(unit, named)[unit] > 0
    unit, match, named, x = unit[use], match[use], named.to_numpy()[use], d.x.to_numpy()[use]
    n1, n0 = np.bincount(unit, named), np.bincount(unit, ~named)
    keep = (n1 > 0) & (n0 > 0)
    m1, m0 = (np.bincount(unit, x * f) / np.maximum(n, 1) for f, n in ((named, n1), (~named, n0)))
    w = n1 * n0 / np.maximum(n1 + n0, 1) * keep
    # Each ball's share of the estimate; whole matches then move together.
    part = keep[unit] * w[unit] * np.where(named, (x - m1[unit]) / np.maximum(n1[unit], 1), -(x - m0[unit]) / np.maximum(n0[unit], 1)) / w.sum()
    est = float((w * (m1 - m0)).sum() / w.sum())
    by = np.bincount(match, part, minlength=len(ids))
    draws = est + by[np.random.default_rng(seed).integers(0, len(by), (10000, len(by)))].sum(1)
    return est, draws, int(n1[keep].sum()), len(set(d.batid.to_numpy()[use]))


def show(name, d, sign, line):
    e, q, n, men = effect(d, "a", sign, line)
    w, _, m, _ = effect(d, "wrong", sign, line)
    lo, hi, lo2, hi2 = np.percentile(q, [2.5, 97.5, 0.625, 99.375])
    right = hi < 0 if sign < 0 else lo > 0
    wide = hi2 < 0 if sign < 0 else lo2 > 0
    ok = right and abs(w) * (w * e > 0) < abs(e) / 2
    print(f"{name:22} {e:+.3f} [{lo:+.3f}, {hi:+.3f}] wrong batter {w:+.3f}  {n} balls, {men} batters  {'PASS' if ok else 'fail'}{'' if wide or not ok else ' (just)'}")
    return e / q.std() * sign


if __name__ == "__main__":
    exam = sys.argv[1] == "exam"
    d = weak1.facts()
    if not exam:
        d = d[d.year <= 2023]
    s = pd.concat([season(d, y) for y in (range(2024, 2027) if exam else range(2020, 2024))])
    for line in ([float(sys.argv[2])] if exam else [0.03, 0.06, 0.09]):
        t = 0
        for spin, kind in ((0, "pace"), (1, "spin")):
            for sign, word in ((-1, "slow"), (1, "strong")):
                part = s[s.spin == spin]
                t += show(f"{line} {kind} {word}", part, sign, line)
                if exam:
                    for name, cut in (("ipl", part.bbl == 0), ("bbl", part.bbl == 1), ("2024", part.year == 2024), ("2025", part.year == 2025), ("2026", part.year == 2026), ("2025-26", part.year > 2024)):
                        show("   " + name, part[cut], sign, line)
        print("line", line, "sum of effect over error %.2f" % t)
