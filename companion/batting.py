"""Data for the batting brain on the live page.

    python -m companion.batting

The two models passed docs/research/batting-brain.md and are refitted here on
every season. The page uses them for who is likely next and who suits the moment.
"""

import json
import pickle
import random
from collections import defaultdict
from datetime import date
from pathlib import Path

import numpy as np

import batting_brain as bb
import over_brain as ob
from companion import ratings
from companion.captain import active, espn
from cricket import load

ROOT = Path(__file__).resolve().parent.parent
# How much an average rating and a phase speciality count, for runs then dismissals.
# Learned on seasons before 2026 and judged in docs/research/judge.md part 6.
NOW = [[0.52, 0.98], [0.53, 1.25]]
FACED = (1, 3, 6, 11, 21)  # balls faced where the "new batter" adjustment changes


def start_weights(rows):
    """Weight on a rating, per phase, for runs and dismissals."""
    train = [r for r in rows if r["faced"]]
    m = bb.start_model(train, train[:50])
    return [[round(float(v), 3) for v in m["Pw"][t]] for t in (0, 1)]


def innings_shape(balls, weights):
    """Average runs and dismissals a ball by phase, and how slowly batters start."""
    fits, rows = {}, defaultdict(list)
    for league in ("ipl", "bbl"):
        for _, m in load(ROOT / f"{league}_json.zip"):
            year, reg = int(m["info"]["dates"][0][:4]), m["info"]["registry"]["people"]
            if year < 2021:
                continue
            if year not in fits:
                fits[year] = ratings.fit(balls, f"{year}-01-01")
            for inn in m["innings"][:2]:
                faced = defaultdict(int)
                for o in inn["overs"]:
                    h = ratings.phase(o["over"])
                    for b in o["deliveries"]:
                        if "wides" in b.get("extras", {}):
                            continue
                        p = reg[b["batter"]]
                        faced[p] += 1
                        rows[league].append((faced[p], h, ob.look(fits[year], "bat_runs", p, h), ob.look(fits[year], "bat_out", p, h), b["runs"]["total"], any(w["player_out"] == b["batter"] for w in b.get("wickets", [])), year))
    base, every = {}, np.array(rows["ipl"] + rows["bbl"], float)
    w = np.array(weights)
    h = every[:, 1].astype(int)
    bucket = np.searchsorted(FACED, every[:, 0], side="right") - 1
    left = [every[:, 4] - w[0][h] * every[:, 2], every[:, 5] - w[1][h] * every[:, 3]]
    shape = [[[round(float(v[(h == p) & (bucket == k)].mean() - v[h == p].mean()), 4) for k in range(len(FACED))] for p in range(3)] for v in left]
    for league, r in rows.items():
        a = np.array(r, float)
        a = a[a[:, 6] >= a[:, 6].max() - 1]  # the last two seasons set today's level
        g = a[:, 1].astype(int)
        base[league] = [[round(float((a[:, c] - w[t][g] * a[:, 2 + t])[g == p].mean()), 4) for p in range(3)] for t, c in ((0, 4), (1, 5))]
    return base, shape


def main():
    ids, today, balls = espn(), date.today().isoformat(), ratings.Balls()
    rows = pickle.loads(bb.CACHE.read_bytes()) if bb.CACHE.exists() else bb.build()
    weights, beta = start_weights(rows), bb.choice_fit(rows, False)
    base, shape = innings_shape(balls, weights)
    known, history, r = ratings.styles(), bb.positions(), ratings.fit(balls, today)
    keep = {p for league in ("ipl", "bbl") for p in active(load(ROOT / f"{league}_json.zip")) if p in ids}
    players = {}
    for p in keep:
        players[ids[p]] = dict(h=known.get(p, (0, None))[0], pos=round(bb.usual(history, p, today), 2), n=len(history.get(p, ())), r=[round(float(ob.look(r, "bat_runs", p, h)), 4) for h in range(3)], o=[round(float(ob.look(r, "bat_out", p, h)), 5) for h in range(3)])
    data = dict(now=NOW, built=today, beta=[round(float(b), 6) for b in beta], w=weights, base=base, faced=FACED, shape=shape, players=players, fresh=dict(h=0, pos=8.5, n=0, r=[ob.NEW["bat_runs"]] * 3, o=[ob.NEW["bat_out"]] * 3))
    rng, cases = random.Random(4), []
    for _ in range(200):
        pool = rng.sample(sorted(players), rng.randint(2, 9))
        q = dict(h=rng.randint(0, 2), lost=rng.randint(1, 8), mate_hand=rng.randint(0, 1), opts=[dict(p=p, pos=players[p]["pos"], hand=players[p]["h"], rr=0, ro=0) for p in pool])
        for o in q["opts"]:
            o["rr"], o["ro"] = players[o["p"]]["r"][q["h"]], players[o["p"]]["o"][q["h"]]
        cases.append(dict(pool=pool, h=q["h"], lost=q["lost"], mate=q["mate_hand"], p=[float(v) for v in bb.choice_p(q, np.array(data["beta"]), False)]))
    for path, name, value in (("website/data/batting-data.js", "BATTING", data), ("website/test/batting-vectors.js", "BATTING_VECTORS", cases)):
        text = json.dumps(value, separators=(",", ":"), allow_nan=False)
        (ROOT / path).write_text(f"var {name}={text};\n")
        print(path, len(text) // 1024, "KB")
    print(len(players), "batters; weights", weights, "; level", base, "; first balls", [s[0] for s in shape[0]])


if __name__ == "__main__":
    main()
