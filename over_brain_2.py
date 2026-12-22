"""Match-ups, today's form, control and rest. See docs/research/over-brain-2.md.

    python over_brain_2.py develop
    python over_brain_2.py exam runs=M,D wickets=C
"""

import json
import pickle
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

import over_brain as ob
from companion import curve, ratings
from cricket import load

CACHE = Path("leap-results/brain2.pkl")
BLOCKS = dict(
    M=(("mr",), ("mo",)), X=(("xr",), ("xo",)), D=(("dr",), ("dr",)), C=(("cr",), ("cr",)), R=(("rest", "spell"), ("rest", "spell")),
)


def misses():
    """Mis-hit surplus by bowler and season, from ball descriptions."""
    with open("leap-results/ballfacts.pkl", "rb") as f:
        rows = pickle.load(f)
    mean, out = defaultdict(lambda: [0, 0]), defaultdict(lambda: defaultdict(lambda: [0, 0.0]))
    rows = [r for r in rows if not r["wide"]]
    for r in rows:
        m = mean[r["d"][:4], r["l"], ratings.phase(r["o"])]
        m[0] += 1
        m[1] += r["ctrl"] == "0"
    for r in rows:
        m, s = mean[r["d"][:4], r["l"], ratings.phase(r["o"])], out[r["bowlid"]][int(r["d"][:4])]
        s[0] += 1
        s[1] += (r["ctrl"] == "0") - m[1] / m[0]
    return out


def build():
    balls, known, miss, rows = ratings.Balls(), ratings.styles(), misses(), []
    style = ratings.style_arrays(balls, known)
    fits = {y: (ratings.fit(balls, f"{y}-01-01"), ratings.fit(balls, f"{y}-01-01", style=style)) for y in range(2018, 2027)}
    for league in ("ipl", "bbl"):
        base = {(r["id"], r["innings"], r["over"]): r for r in ob.overs(league, balls, {y: f[0] for y, f in fits.items()})}
        for mid, m in load(f"{league}_json.zip"):
            info, year = m["info"], int(m["info"]["dates"][0][:4])
            if year < 2018:
                continue
            reg, (r, s) = info["registry"]["people"], fits[year]
            for k, inn in enumerate([i for i in m["innings"] if not i.get("super_over")][:2]):
                pair, live, spells = [], defaultdict(lambda: [0, 0.0]), defaultdict(list)
                for o in inn["overs"]:
                    n, h, who = o["over"], ratings.phase(o["over"]), reg[o["deliveries"][0]["bowler"]]
                    row = base.get((mid, k, n))
                    if row:
                        j, side = s["players"].get(who), dict(runs=0.0, out=0.0)
                        for name in ("runs", "out"):
                            v = []
                            for p in pair:
                                i, hand, sort = s["players"].get(p), known.get(p, (0, None))[0], known.get(who, (0, None))[1]
                                a = s["kind_" + name][sort, hand, h] if sort is not None else 0.0
                                a += s["batkind_" + name][i, int(sort >= 2)] if i is not None and sort is not None else 0.0
                                v.append(a + (s["bowlhand_" + name][j, hand] if j is not None else 0.0))
                            side[name] = float(np.mean(v)) if v else 0.0
                            # X keeps only what is special about this pairing: how the
                            # bowler's kind fares against these hands beyond its usual mix.
                            u = []
                            for p in pair:
                                i, hand, sort = s["players"].get(p), known.get(p, (0, None))[0], known.get(who, (0, None))[1]
                                if sort is None:
                                    continue
                                t = s["kind_" + name][sort, :, h]
                                e = t[hand] - 0.7 * t[0] - 0.3 * t[1]
                                if i is not None:
                                    bk = s["batkind_" + name][i]
                                    e += bk[int(sort >= 2)] - 0.6 * bk[0] - 0.4 * bk[1]
                                if j is not None:
                                    bh = s["bowlhand_" + name][j]
                                    e += bh[hand] - 0.7 * bh[0] - 0.3 * bh[1]
                                u.append(e)
                            side["x" + name] = float(np.mean(u)) if u else 0.0
                        past = [miss[who][y] for y in miss[who] if y < year] if who in miss else []
                        t = live[who]
                        rows.append(dict(
                            row, mr=side["runs"], mo=side["out"], xr=side["xruns"], xo=side["xout"], er=ob.look(s, "bowl_runs", who, h), eo=ob.look(s, "bowl_out", who, h),
                            dr=t[1] / (t[0] + 24), cr=sum(c[1] for c in past) / (sum(c[0] for c in past) + 150),
                            rest=float(bool(spells[who]) and n - spells[who][-1] == 2), spell=float(len(spells[who])),
                        ))
                    for b in o["deliveries"]:
                        w, x = reg[b["bowler"]], b.get("extras", {})
                        c = b["runs"]["batter"] + x.get("wides", 0) + x.get("noballs", 0)
                        live[w][0] += 1
                        live[w][1] += c - [1.25, 1.27, 1.6][h] - ob.look(r, "bowl_runs", w, h)
                        if not spells[w] or spells[w][-1] != n:
                            spells[w].append(n)
                        gone = {reg[v["player_out"]] for v in b.get("wickets", [])}
                        pair = [p for p in (reg[b["batter"]], reg[b["non_striker"]]) if p not in gone]
    CACHE.write_bytes(pickle.dumps(rows))
    return rows


def fold_states(train):
    x, y, z = (np.array([r[k] for r in train], float) for k in ("x", "runs", "wicket"))
    fold = np.unique([r["id"] for r in train], return_inverse=True)[1] % 5
    base, prob = np.zeros(len(y)), np.zeros(len(y))
    for f in range(5):
        a, b = ob.state_models(x[fold != f], y[fold != f], z[fold != f])
        base[fold == f], prob[fold == f] = a.predict(x[fold == f]), b.predict_proba(x[fold == f])[:, 1]
    return base, prob, y, z, ob.state_models(x, y, z)


def names(blocks, side):
    """Rating columns, taking the match-up fit's own bowler rating when M is in."""
    core = ("br", "er" if "M" in blocks else "wr") if side == 0 else ("bo", "eo" if "M" in blocks else "wo")
    return core + tuple(n for b in blocks for n in BLOCKS[b][side])


def score(rows, years, runs, wickets):
    """Predictions for W and for each named model. `runs`, `wickets`: name -> blocks."""
    test, out = [], defaultdict(list)
    for year in years:
        train, now = [r for r in rows if r["year"] < year], [r for r in rows if r["year"] == year]
        base, prob, y, z, (a, b) = fold_states(train)
        tx = np.array([r["x"] for r in now], float)
        s, p = a.predict(tx), ob.logit(b.predict_proba(tx)[:, 1])
        for name, blocks in runs.items():
            c = ob.linear(scaled(train, train, names(blocks, 0)), y - base, np.ones(len(y)), 60.0 if blocks else 0.0 + 60.0)
            v = scaled(now, train, names(blocks, 0))
            out["r", name].append(s + v @ c)
            out["who", name].append(v[:, 3:] @ c[3:])
        for name, blocks in wickets.items():
            c = ob.logistic(scaled(train, train, names(blocks, 1)), ob.logit(prob), z, 25.0)
            out["w", name].append(1 / (1 + np.exp(-p - scaled(now, train, names(blocks, 1)) @ c)))
        test += now
    return test, {k: np.concatenate(v) for k, v in out.items()}


WHOLE = {"xr", "xo", "dr"}  # one weight for the innings, not one per phase


def columns(rows, cols):
    split = [c for c in cols if c not in WHOLE]
    whole = [np.array([r[c] for r in rows])[:, None] for c in cols if c in WHOLE]
    return np.column_stack([ob.by_phase(rows, *split), *whole])


def scaled(rows, train, cols):
    a, b = columns(rows, cols), columns(train, cols)
    return a / (b.std(0) + 1e-12)


def gap(rows, value, level=0.95):
    ids, inv = np.unique([r["id"] for r in rows], return_inverse=True)
    v = np.bincount(inv, value) / np.bincount(inv)
    rng = np.random.default_rng(42)
    q = np.quantile([v[rng.integers(0, len(v), len(v))].mean() for _ in range(5000)], [(1 - level) / 2, (1 + level) / 2])
    return "%+.5f [%+.5f, %+.5f] n=%d" % (v.mean(), *q, len(v))


def report(rows, q, runs, wickets, level):
    y, z = np.array([r["runs"] for r in rows], float), np.array([r["wicket"] for r in rows], float)
    ll = lambda p: -np.where(z == 1, np.log(p), np.log(1 - p))
    league = np.array([r["league"] for r in rows])
    for where in ("both", "ipl", "bbl"):
        m = np.ones(len(rows), bool) if where == "both" else league == where
        sub = [r for r, k in zip(rows, m) if k]
        for n in runs:
            if n == "W":
                continue
            part = q["who", n][m]
            c = part - part.mean()
            rest = (y - q["r", n])[m] + part
            print("%-5s runs    %-6s %s  honesty %.2f  spread %.2f" % (where, n, gap(sub, ((y - q["r", n]) ** 2 - (y - q["r", "W"]) ** 2)[m], level), (c * rest).sum() / (c**2).sum(), part.std()))
        for n in wickets:
            if n != "W":
                print("%-5s wickets %-6s %s  spread %.3f" % (where, n, gap(sub, (ll(q["w", n]) - ll(q["w", "W"]))[m], level), (ob.logit(q["w", n]) - ob.logit(q["w", "W"]))[m].std()))


if __name__ == "__main__":
    data = pickle.loads(CACHE.read_bytes()) if CACHE.exists() else build()
    if sys.argv[1] == "develop":
        sets = {k: "" if k == "W" else k for k in sys.argv[2].split(",")} if len(sys.argv) > 2 else dict(W="", M="M", D="D", C="C", R="R")
        t, q = score(data, range(2020, 2024), sets, sets)
        report(t, q, sets, sets, 0.90)
    else:
        picked = dict(a.split("=") for a in sys.argv[2:])
        r, w = (dict(W="", NEW=picked.get(k, "").replace(",", "")) for k in ("runs", "wickets"))
        t, q = score(data, range(2024, 2027), r, w)
        report(t, q, r, w, 0.95)
