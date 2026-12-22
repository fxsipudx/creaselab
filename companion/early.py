"""Who captains give overs 1-6. One model per league, over the whole team sheet.

Used by companion.captain. Judged in docs/research/judge.md, part 8: the IPL passed and
the Big Bash did not, so only the IPL is exported.
"""

import json
import zipfile
from bisect import bisect_left
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor

import numpy as np
from threadpoolctl import threadpool_limits

import batting_brain
import over_brain
from companion import curve, ratings
from cricket import load
from over_data import charge
from over_study import fit_choice

FIRST = {"ipl": 2010, "bbl": 2012}
PASSED = ("ipl",)


def history():
    """player -> overs bowled as (day, over), and player -> overs in each T20 as (day, count)."""
    use, games = defaultdict(list), defaultdict(list)
    for _, path in ratings.archives():
        with zipfile.ZipFile(path) as z:
            for name in z.namelist():
                if not name.endswith(".json"):
                    continue
                m = json.loads(z.read(name))
                info, count = m["info"], defaultdict(int)
                if info["gender"] != "male":
                    continue
                g, day = info["registry"]["people"], info["dates"][0]
                for inn in m["innings"][:2]:
                    for o in inn.get("overs", []):
                        if o["deliveries"] and o["over"] < 20:
                            who = g[o["deliveries"][0]["bowler"]]
                            use[who].append((day, o["over"]))
                            count[who] += 1
                for side in info["players"].values():
                    for p in side:
                        games[g[p]].append((day, count[g[p]]))
    for d in (use, games):
        for v in d.values():
            v.sort()
    return use, games


def before(v, day, n):
    k = bisect_left(v, (day,))
    return [x for _, x in v[max(0, k - n):k]]


def record(use, games, rating, p, day):
    """What is known about a man before the match: near-counts for overs 1-6, his last
    40 overs, usual overs a match over 15 T20s, and his rating in overs 1-6."""
    v, g = before(use.get(p, []), day, 40), before(games.get(p, []), day, 15)
    c = np.bincount(v, minlength=20).astype(float) if v else np.zeros(20)
    near = c + 0.5 * np.r_[c[1:], 0] + 0.5 * np.r_[0, c[:-1]]
    skill = over_brain.look(rating, "bowl_runs", p, 0) - 5.5 * over_brain.look(rating, "bowl_out", p, 0)
    return [float(x) for x in near[:6]] + [float(len(v)), round(sum(g) / len(g), 2) if g else 0.0, round(float(skill), 4)]


def features(r, n, spells):
    """One man, before over n + 1. website/js/captain.js does the same."""
    done, hab = len(spells), float(np.log((r[n] + 0.3) / (r[6] + 6)))
    return [hab, hab * (n == 0), hab * (n >= 4), hab * (done > 0), float(done == 0), (done == 0) * n / 6, float(done), done * n / 6,
            float(done > 0 and spells[-1] == n - 2), r[8], r[6] / 40, float(r[6] < 6), r[7], r[7] * (done == 0)]


def chances(x, mean, scale, beta):
    z = (x - mean) / scale @ beta
    p = np.exp(z - z.max())
    return p / p.sum()


def change(xi, g, ball):
    """Someone came on and someone went off, before this ball."""
    for q in ball.get("replacements", {}).get("match", []):
        xi[q["team"]].add(g[q["in"]])
        xi[q["team"]].discard(g.get(q.get("out"), ""))


def rows(league, use, games, fits):
    """Every choice in overs 1-6, with what happened."""
    matches, out, off = load(f"{league}_json.zip"), [], 0
    par = curve.par_clock(matches)
    for mid, m in matches:
        info = m["info"]
        day = info["dates"][0]
        year = int(day[:4])
        if year < FIRST[league] or info["outcome"].get("method") or len(m["innings"]) < 2 or m["innings"][1].get("target", {}).get("overs", 20) != 20:
            continue
        g, xi, known, target = info["registry"]["people"], batting_brain.side_now(m), {}, 0
        for k, inn in enumerate(m["innings"][:2]):
            side = next(t for t in info["teams"] if t != inn["team"])
            spells, pair, balls, score, lost, prev = defaultdict(list), [], [], 0, 0, None
            for o in inn["overs"]:
                n, who, net = o["over"], g[o["deliveries"][0]["bowler"]], [0, 0]
                if n > 5:  # only the changes of side matter now, for the other innings
                    for b in o["deliveries"]:
                        change(xi, g, b)
                    continue
                change(xi, g, o["deliveries"][0])  # a swap before the over comes before the choice
                for p in xi[side]:
                    if p not in known:
                        known[p] = record(use, games, fits[year], p, day)
                pool = [p for p in sorted(xi[side]) if not (spells[p] and spells[p][-1] == n - 1)]
                upto, start = len(balls), (score, lost)
                here = list(pair)
                for b in o["deliveries"]:
                    c, cr = charge(b)
                    if g[b["bowler"]] == who:
                        net[0] += c
                        net[1] += cr
                    w = b.get("wickets", [])
                    gone = {v["player_out"] for v in w}
                    pair = [g[q] for q in (b["batter"], b["non_striker"]) if q not in gone]
                    balls.append(dict(over=n + 1, bowler=g[b["bowler"]], pair=pair, charged=c, credit=int(cr)))
                    score += b["runs"]["total"]
                    lost += sum(v["kind"] not in ("retired hurt", "retired not out") for v in w)
                if who in pool:
                    out.append(dict(id=mid, year=year, inn=k, n=n, score=start[0], lost=start[1], target=target, par=par(day), pool=pool, k=pool.index(who),
                                    x=[features(known[p], n, spells[p]) for p in pool], total=[known[p][6] for p in pool], used=[len(spells[p]) for p in pool],
                                    pair=here, bl=balls[:upto], r=net[0], w=net[1], prev=prev))
                else:
                    off += 1
                for b in o["deliveries"][1:]:
                    change(xi, g, b)
                spells[who].append(n)
                prev = net[0] - 5.5 * net[1]
            target = sum(b["runs"]["total"] for o in inn["overs"] for b in o["deliveries"]) + 1
    print(league, len(out), "choices; bowler not on the sheet:", off)
    return out


def fit(data):
    size = [len(r["pool"]) for r in data]
    start = np.cumsum([0] + size[:-1])
    scaler, beta = fit_choice(np.vstack([r["x"] for r in data]), start, start + np.array([r["k"] for r in data]))
    return scaler.mean_, scaler.scale_, beta


def everything(leagues=tuple(FIRST), past=None, balls=None):
    """Rows for each league, with each year's ratings from before 1 January."""
    use, games = past or history()
    balls = balls or ratings.Balls()
    years = range(min(FIRST.values()), max(int(d[:4]) for v in games.values() for d, _ in v[-1:]) + 1)
    with threadpool_limits(1), ThreadPoolExecutor(3) as ex:
        fits = dict(zip(years, ex.map(lambda y: ratings.fit(balls, f"{y}-01-01"), years)))
    return {league: rows(league, use, games, fits) for league in leagues}


def export(balls, day):
    """The model for each league that passed, and what is known about any man on `day`."""
    past, now = history(), ratings.fit(balls, day)
    with threadpool_limits(1):
        models = {league: dict(zip(("mean", "scale", "beta"), (list(map(float, v)) for v in fit(data)))) for league, data in everything(PASSED, past, balls).items()}
    return models, lambda p: record(*past, now, p, day)
