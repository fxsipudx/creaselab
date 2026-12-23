"""How much could knowing a batter's weak ball ever be worth? Rules: docs/research/weak-ball.md, follow-up.

    PYTHONPATH=.:judge python judge/weak2.py [style]
"""
import sys

import numpy as np

import weak1

CELL = ["bbl", "h", "spin"]  # what a ball's usual result depends on, beside its type
K, rng = weak1.K, np.random.default_rng(7)


def human(d):
    """The same balls with the workbook's own labels in place of the ones read from text."""
    d = d[d.tag.notna()].copy()
    d["length"] = d.tag.map(lambda t: weak1.LENGTHS.index(t[0]) if t[0] in weak1.LENGTHS else -1)
    d["line"] = d.tag.map(lambda t: weak1.LINES.get(t[1], -1))
    return d[(d.length >= 0) & (d.line >= 0)]


def rates(past, now, v, fam):
    """For each ball of `now`: usual, batter's and bowler's own rate, a for its type, and the wrong batter's a."""
    cell = CELL + [fam]
    x = past.assign(x=past[v] - past.groupby(cell)[v].transform("mean"))
    usual = now[cell].merge(past.groupby(cell)[v].mean().rename("u").reset_index(), how="left", on=cell).u.fillna(past[v].mean()).to_numpy()

    def own(who):
        g = x.groupby([who, "spin"]).x.agg(["sum", "size"])
        return g["sum"] / (g["size"] + K), g["size"]
    bat, n = own("batid")
    ball, _ = own("bowlid")
    t = x.groupby(["batid", "spin", fam]).x.agg(["sum", "size"])
    q = bat.reindex(t.index.droplevel(2)).to_numpy()
    a = ((t["sum"] - t["size"] * q) / (t["size"] + K)).to_dict()
    twin = {}
    for spin in (0, 1):  # the next batter in overall rate, among those with 200 balls
        r = bat[(bat.index.get_level_values(1) == spin) & (n >= 200)].sort_values().index
        twin.update({p: r[k + 1 if k + 1 < len(r) else k - 1] for k, p in enumerate(r)})
    who, spin, kind = now.batid.to_numpy(), now.spin.to_numpy(), now[fam].to_numpy()
    look = lambda s, p: s.reindex(list(zip(p, spin))).fillna(0).to_numpy()
    right = np.array([a.get(k, 0.0) for k in zip(who, spin, kind)])
    known = np.array([(p, s) in twin for p, s in zip(who, spin)])
    wrong = np.array([a.get((*twin[p, s], k), 0.0) if (p, s) in twin else 0.0 for p, s, k in zip(who, spin, kind)])
    return np.column_stack([usual, look(bat, who), look(ball, now.bowlid), right, wrong]), known


def known_ball(d, name):
    years = [y for y in range(2019, 2024) if (d.year < y).any() and (d.year == y).any()]
    for v in ("r", "out"):
        for fam in ("length", "line"):
            part = [(d[d.year == y],) + rates(d[d.year < y], d[d.year == y], v, fam) for y in years]
            for spin in (0, 1):
                gain = {3: [], 4: []}
                ids, slope = [], []
                for k in range(1, len(part)):
                    fit = [(p[0][v].to_numpy() - p[1][:, 0], p[1][:, 1:], p[2] & (p[0].spin == spin).to_numpy()) for p in part[: k + 1]]
                    y0, x0 = (np.concatenate([f[j][f[2]] for f in fit[:-1]]) for j in (0, 1))
                    y1, x1 = fit[-1][0][fit[-1][2]], fit[-1][1][fit[-1][2]]
                    err = {}
                    for c, cols in ((0, [0, 1]), (3, [0, 1, 2]), (4, [0, 1, 3])):
                        w = np.linalg.lstsq(np.column_stack([np.ones(len(y0)), x0[:, cols]]), y0, rcond=None)[0]
                        err[c] = (y1 - w[0] - x1[:, cols] @ w[1:]) ** 2
                        if c == 3:
                            slope.append(w[3])
                    for c in gain:
                        gain[c].append(err[c] - err[0])
                    ids.append(part[k][0].i.to_numpy()[fit[-1][2]])
                m, inv = np.unique(np.concatenate(ids), return_inverse=True)
                n = np.bincount(inv)
                pick = rng.integers(0, len(m), (4000, len(m)))
                say = []
                for c in (3, 4):
                    s = np.bincount(inv, np.concatenate(gain[c]))
                    lo, hi = np.percentile(s[pick].sum(1) / n[pick].sum(1), [5, 95])
                    say.append("%+.6f [%+.6f, %+.6f]" % (s.sum() / n.sum(), lo, hi))
                print(f"{name:6} {v:3} {fam:6} {'spin' if spin else 'pace'} own {say[0]} wrong {say[1]} balls {n.sum()} weights {np.round(slope, 1)}")


def true_size(d, name, least=30):
    odd = d.i.map({i: n % 2 for n, i in enumerate(sorted(d.i.unique()))})
    for v in ("r", "out"):
        for fam in ("length", "line"):
            x = d.assign(x=d[v] - d.groupby(CELL + [fam])[v].transform("mean"), odd=odd)
            for spin in (0, 1):
                q = x[x.spin == spin]
                own = q.groupby(["batid", "odd"]).x.mean()
                t = q.groupby(["batid", fam, "odd"]).x.agg(["mean", "size"]).reset_index()
                t["a"] = t["mean"] - own.reindex(list(zip(t.batid, t.odd))).to_numpy()
                w = t.pivot(index=["batid", fam], columns="odd", values=["a", "size"]).dropna()
                w = w[(w["size"] >= least).all(axis=1)]
                n, men = w["size"].min(axis=1).to_numpy(), w.index.get_level_values(0).to_numpy()
                m, inv = np.unique(men, return_inverse=True)
                top, low = np.bincount(inv, n * (w["a"][0] * w["a"][1]).to_numpy()), np.bincount(inv, n)
                pick = rng.integers(0, len(m), (4000, len(m)))
                var, (lo, hi) = top.sum() / low.sum(), np.percentile(top[pick].sum(1) / low[pick].sum(1), [5, 95])
                sd = lambda z: 2 * np.sqrt(max(z, 0))
                print(f"{name:6} {v:3} {fam:6} {'spin' if spin else 'pace'} an over, two balls moved: {sd(var):.3f} [{sd(lo):.3f}, {sd(hi):.3f}]  {len(m)} batters, {len(w)} batter-types")


if __name__ == "__main__":
    d = weak1.facts()
    d = d[d.year <= 2023]
    if "style" in sys.argv:  # take off what batting hand and the six bowling kinds explain
        styles = weak1.ratings.styles()
        d["style"] = d.batid.map(lambda p: styles.get(p, (0, None))[0]) * 10 + d.bowlid.map(lambda p: styles[p][1])
        CELL.append("style")
    for name, e in (("read", d), ("human", human(d))):
        known_ball(e, name)
        true_size(e, name)
