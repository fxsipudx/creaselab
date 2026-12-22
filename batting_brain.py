"""Next batter: who comes in, and how he does. See docs/research/batting-brain.md.

    python batting_brain.py develop
    python batting_brain.py exam
"""

import json
import pickle
import sys
import zipfile
from collections import defaultdict, deque
from pathlib import Path

import numpy as np
from scipy.optimize import minimize
from sklearn.ensemble import HistGradientBoostingClassifier, HistGradientBoostingRegressor

import over_brain as ob
from companion import curve, ratings
from cricket import load

CACHE = Path("leap-results/batting.pkl")
FIRST = 12  # balls that count as his start


def positions():
    """player -> list of (day, position) over every T20 innings in the archives."""
    out = defaultdict(list)
    for _, path in ratings.archives():
        with zipfile.ZipFile(path) as z:
            for name in z.namelist():
                if not name.endswith(".json"):
                    continue
                m = json.loads(z.read(name))
                if m["info"]["gender"] != "male":
                    continue
                reg, day = m["info"]["registry"]["people"], m["info"]["dates"][0]
                for inn in m["innings"][:2]:
                    seen = []
                    for o in inn.get("overs", []):
                        for b in o["deliveries"]:
                            for p in (b["batter"], b["non_striker"]):
                                if reg[p] not in seen:
                                    seen.append(reg[p])
                    for i, p in enumerate(seen):
                        out[p].append((day, i + 1))
    for v in out.values():
        v.sort()
    return out


def usual(history, player, day):
    past = [i for d, i in history.get(player, ()) if d < day][-15:]
    return (sum(past) + 2 * 8.5) / (len(past) + 2)


def side_now(m):
    """Announced sides, before anyone was substituted in."""
    reg, coming = m["info"]["registry"]["people"], defaultdict(set)
    for inn in m["innings"]:
        for o in inn.get("overs", []):
            for b in o["deliveries"]:
                for r in b.get("replacements", {}).get("match", []):
                    coming[r["team"]].add(reg[r["in"]])
    return {t: {reg[p] for p in names} - coming[t] for t, names in m["info"]["players"].items()}


def build():
    balls, known, history, rows = ratings.Balls(), ratings.styles(), positions(), []
    style = ratings.style_arrays(balls, known)
    fits = {y: (ratings.fit(balls, f"{y}-01-01"), ratings.fit(balls, f"{y}-01-01", style=style)) for y in range(2018, 2027)}
    for league in ("ipl", "bbl"):
        matches = load(f"{league}_json.zip")
        par_on = curve.par_clock(matches)
        for mid, m in matches:
            info, day = m["info"], m["info"]["dates"][0]
            inns, year = [i for i in m["innings"] if not i.get("super_over")][:2], int(day[:4])
            if year < 2018 or len(inns) < 2 or info["outcome"].get("method") or inns[1].get("target", {}).get("overs") != 20:
                continue
            reg, xi, par, (r, s), target = info["registry"]["people"], side_now(m), par_on(day), fits[year], None
            for k, inn in enumerate(inns):
                bat = inn["team"]
                field = next(t for t in info["teams"] if t != bat)
                d = [(o["over"], b) for o in inn["overs"] for b in o["deliveries"]]
                seen, score, lost, legal, used = [], 0, 0, 0, defaultdict(set)
                for i, (over, b) in enumerate(d):
                    for q in b.get("replacements", {}).get("match", []):
                        xi[q["team"]].add(reg[q["in"]])
                        xi[q["team"]].discard(reg.get(q.get("out"), ""))
                    pair = [reg[b["batter"]], reg[b["non_striker"]]]
                    new = [p for p in pair if p not in seen]
                    if i and len(new) == 1 and lost and legal < 118:
                        who, mate, h = new[0], next(p for p in pair if p != new[0]), ratings.phase(over)
                        pool = sorted(p for p in xi[bat] if p not in seen)
                        if who in pool and len(pool) > 1:
                            mine = [(o2, b2) for o2, b2 in d[i:] if reg[b2["batter"]] == who and "wides" not in b2.get("extras", {})][:FIRST]
                            out = sum(any(reg[w["player_out"]] == who and w["kind"] not in ("retired hurt", "retired not out") for w in b2.get("wickets", [])) for _, b2 in mine)
                            bowlers = {p: 4 - len(used[p]) for p in used if len(used[p]) < 4}
                            spin = sum(v for p, v in bowlers.items() if (known.get(p, (0, None))[1] or 0) >= 2) / max(1, sum(bowlers.values()))
                            on = known.get(reg[b["bowler"]], (0, None))[1]
                            opts = []
                            for p in pool:
                                j, hand = s["players"].get(p), known.get(p, (0, None))[0]
                                bk = lambda f: s["batkind_" + f][j] if j is not None else np.zeros(2)
                                tilt = {f: float((bk(f)[1] - bk(f)[0]) * (spin - 0.4)) for f in ("runs", "out")}
                                now = {f: float(s["kind_" + f][on, hand, h] - 0.7 * s["kind_" + f][on, 0, h] - 0.3 * s["kind_" + f][on, 1, h]) if on is not None else 0.0 for f in ("runs", "out")}
                                opts.append(dict(p=p, pos=usual(history, p, day), rr=ob.look(r, "bat_runs", p, h), ro=ob.look(r, "bat_out", p, h), hand=hand, tr=tilt["runs"] + 0.3 * now["runs"], to=tilt["out"] + 0.3 * now["out"]))
                            rows.append(dict(
                                league=league, id=mid, year=year, h=h, over=over, innings=k, lost=lost, legal=legal, who=who, mate_hand=known.get(mate, (0, None))[0], opts=opts,
                                x=[over, k, lost, (target - score) / max(1, 120 - legal) * 6 if target else 0.0, par, legal],
                                faced=len(mine), runs=sum(b2["runs"]["batter"] for _, b2 in mine), out=out,
                            ))
                    seen += new
                    used[reg[b["bowler"]]].add(over)
                    score += b["runs"]["total"]
                    lost += sum(w["kind"] not in ("retired not out",) for w in b.get("wickets", []))
                    legal += not {"wides", "noballs"} & set(b.get("extras", {}))
                target = score + 1
    CACHE.write_bytes(pickle.dumps(rows))
    return rows


# --- who comes in -----------------------------------------------------------

def choice_x(r, simple):
    order = sorted(r["opts"], key=lambda o: o["pos"])
    x = []
    for o in r["opts"]:
        rank = order.index(o)
        base = [rank == 0, rank == 1, min(rank, 5), abs(o["pos"] - (r["lost"] + 2)), (o["pos"] - order[0]["pos"])]
        if not simple:
            net = o["rr"] - 5.5 * o["ro"]
            base += [net * (r["h"] == p) for p in range(3)] + [o["rr"] * (r["h"] == p) for p in range(3)] + [(o["hand"] != r["mate_hand"]) * 1.0, (o["hand"] != r["mate_hand"]) * (r["h"] == 1) * 1.0, (rank == 0) * (r["h"] == 2) * 1.0, min(rank, 5) * (r["h"] == 2), max(0.0, 7.5 - o["pos"]) * (r["h"] == 0)]
        x.append(base)
    return np.array(x, float)


def choice_fit(rows, simple):
    xs = [choice_x(r, simple) for r in rows]
    y = [[o["p"] for o in r["opts"]].index(r["who"]) for r in rows]
    size = np.array([len(x) for x in xs])
    x, start = np.vstack(xs), np.r_[0, np.cumsum(size)[:-1]]
    sd, hit = x.std(0) + 1e-9, start + np.array(y)
    x = x / sd

    def f(b):
        z = x @ b
        top = np.maximum.reduceat(z, start)
        e = np.exp(z - np.repeat(top, size))
        total = np.add.reduceat(e, start)
        p = e / np.repeat(total, size)
        return -(z[hit] - top - np.log(total)).sum() + b @ b, -(x[hit].sum(0) - x.T @ p) + 2 * b

    return minimize(f, np.zeros(x.shape[1]), jac=True, method="L-BFGS-B").x / sd


def choice_p(r, b, simple):
    z = choice_x(r, simple) @ b
    e = np.exp(z - z.max())
    return e / e.sum()


# --- how he does ------------------------------------------------------------

def states(x, y, z, w):
    a = HistGradientBoostingRegressor(max_iter=60, learning_rate=0.05, max_leaf_nodes=6, min_samples_leaf=150, l2_regularization=50, random_state=0).fit(x, y, sample_weight=w)
    b = HistGradientBoostingRegressor(max_iter=50, learning_rate=0.05, max_leaf_nodes=5, min_samples_leaf=200, l2_regularization=50, random_state=0).fit(x, z, sample_weight=w)
    return a, b


def own(r):
    return next(o for o in r["opts"] if o["p"] == r["who"])


def player_x(rows, name, t):
    """Rating by phase, and for M one match-up column."""
    h, key = np.array([r["h"] for r in rows]), "ro"[t]
    rate = np.array([own(r)["r" + key] for r in rows])
    cols = [rate * (h == p) for p in range(3)]
    if name == "M":
        cols.append(np.array([own(r)["t" + key] for r in rows]))
    return np.column_stack(cols)


def start_model(train, test):
    """Situation and batter are fitted in turns, so neither takes the other's credit."""
    get = lambda rows: (np.array([r["x"] for r in rows], float), np.array([[r["runs"] / r["faced"] for r in rows], [r["out"] / r["faced"] for r in rows]]), np.array([r["faced"] for r in rows], float))
    (x, goal, w), (tx, *_) = get(train), get(test)
    fold, out = np.unique([r["id"] for r in train], return_inverse=True)[1] % 5, dict(S=[None, None], P=[None, None], M=[None, None], Pw=[None, None], Mw=[None, None])
    pick = lambda fitted, t: fitted[t]
    for t in (0, 1):
        for name in "SPM":
            c, xx = None, None
            if name != "S":
                xx = player_x(train, name, t)
                sd = xx.std(0) + 1e-9
                c = np.zeros(xx.shape[1])
                for _ in range(3):
                    left, base = goal[t] - xx @ c, np.zeros(len(w))
                    for f in range(5):
                        k = fold != f
                        base[~k] = pick(states(x[k], left[k], left[k], w[k]), t).predict(x[~k])
                    c = ob.linear(xx / sd, goal[t] - base, w, 400.0) / sd
            left = goal[t] - (xx @ c if c is not None else 0.0)
            s = pick(states(x, left, left, w), t).predict(tx)
            out[name][t] = s + (player_x(test, name, t) @ c if c is not None else 0.0)
            if c is not None:
                out[name + "w"][t] = c
    return out


def run(rows, years, level):
    test, pick, starts = [], defaultdict(list), defaultdict(list)
    for y in years:
        train, now = [r for r in rows if r["year"] < y], [r for r in rows if r["year"] == y]
        for simple in (True, False):
            b = choice_fit(train, simple)
            for r in now:
                p = choice_p(r, b, simple)
                i = [o["p"] for o in r["opts"]].index(r["who"])
                pick[simple].append((p[i], p.argmax() == i, p))
        a, c = [r for r in train if r["faced"]], [r for r in now if r["faced"]]
        o = start_model(a, c)
        for k in "SPM":
            starts[k].append(np.array(o[k]))
        for k in "PM":
            starts["e" + k].append(np.array([player_x(c, k, i) @ o[k + "w"][i] for i in (0, 1)]))
        test += now
        print(y, "weights runs %s outs %s" % (np.round(o["Mw"][0], 2), np.round(o["Mw"][1], 2)))
    league = np.array([r["league"] for r in test])
    ll = {k: -np.log(np.array([v[0] for v in pick[k]])) for k in pick}
    hit = {k: np.array([v[1] for v in pick[k]]) for k in pick}
    print("moments", len(test), "| who comes in, top pick right: position rule %.0f%%, model %.0f%%" % (100 * hit[True].mean(), 100 * hit[False].mean()))
    for where in ("both", "ipl", "bbl"):
        m = np.ones(len(test), bool) if where == "both" else league == where
        print("  %-5s log loss change %s" % (where, gap([r for r, k in zip(test, m) if k], (ll[False] - ll[True])[m], None, level)))
    flat, was = np.concatenate([v[2] for v in pick[False]]), np.concatenate([[o["p"] == r["who"] for o in r["opts"]] for r in test])
    print("  honesty", [("%.0f-%.0f%%" % (100 * a, 100 * b), "said %.1f was %.1f" % (100 * flat[k].mean(), 100 * was[k].mean())) for a, b in ((0, 0.02), (0.02, 0.07), (0.07, 0.2), (0.2, 0.5), (0.5, 1)) if (k := (flat >= a) & (flat < b)).any()], "picks under 7%% per match %.2f" % (np.mean([v[0] < 0.07 for v in pick[False]]) * len(test) / len({r["id"] for r in test})))
    t = [r for r in test if r["faced"]]
    lg, w = np.array([r["league"] for r in t]), np.array([r["faced"] for r in t], float)
    goal = [np.array([r["runs"] / r["faced"] for r in t]), np.array([r["out"] / r["faced"] for r in t])]
    q = {k: np.concatenate(v, axis=1) for k, v in starts.items()}
    effect = {k: q["e" + k] for k in "PM"}
    for i, what in enumerate(("runs", "outs")):
        for k, ref in (("P", "S"), ("M", "P")):
            for where in ("both", "ipl", "bbl"):
                m = np.ones(len(t), bool) if where == "both" else lg == where
                # Compare batters met in the same season and phase, given what is left to explain.
                part = effect[k][i][m]
                group = np.array([r["year"] * 10 + r["h"] for r in t])[m]
                c = part - within(part, w[m], group)
                e = (goal[i] - q[k][i] + effect[k][i])[m]
                slope = (w[m] * c * e).sum() / (w[m] * c**2).sum()
                scale = 1000 if i else 1
                print("  %-4s %s v %s %-5s %s honesty %.2f" % (what, k, ref, where, gap([r for r, kk in zip(t, m) if kk], scale * ((goal[i] - q[k][i]) ** 2 - (goal[i] - q[ref][i]) ** 2)[m], w[m], level), slope))


def within(v, w, group):
    g = np.unique(group, return_inverse=True)[1]
    return (np.bincount(g, v * w) / np.bincount(g, w))[g]


def gap(rows, value, weight, level):
    ids, inv = np.unique([r["id"] for r in rows], return_inverse=True)
    weight = np.ones(len(value)) if weight is None else weight
    n, d, rng = np.bincount(inv, value * weight), np.bincount(inv, weight), np.random.default_rng(42)
    q = np.quantile([n[i].sum() / d[i].sum() for i in (rng.integers(0, len(ids), len(ids)) for _ in range(4000))], [(1 - level) / 2, (1 + level) / 2])
    return "%+.4f [%+.4f, %+.4f]" % (n.sum() / d.sum(), *q)


if __name__ == "__main__":
    data = pickle.loads(CACHE.read_bytes()) if CACHE.exists() else build()
    run(data, *((range(2020, 2024), 0.90) if sys.argv[1] == "develop" else (range(2024, 2027), 0.95)))
