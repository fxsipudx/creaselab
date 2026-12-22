"""Data for brave calls and the bowling room.

    python -m companion.captain

Brave calls: the project's next-bowler model (NEXT_OVER.md), fitted on earlier
seasons. Bowling room: the over model that passed docs/research/over-brain.md.
"""

import csv
import json
import pickle
import random
import zipfile
from collections import defaultdict
from datetime import date
from pathlib import Path

import numpy as np

import over_brain
import over_brain_2 as brain2
from companion import early, ratings
from compile_tactics import annual, compile_day
from cricket import load
from scoreboard_artifact import sha
from tactical_artifact import probabilities

ROOT = Path(__file__).resolve().parent.parent
# The last day each league's rules are known for. BBL moves with the calendar.
LAST = {"ipl": "2026-05-31", "bbl": "2027-01-26"}


def espn():
    with open(ROOT / "leap-results/people.csv", newline="") as f:
        return {r["identifier"]: r["key_cricinfo"] for r in csv.DictReader(f) if r["key_cricinfo"]}


def workload(day):
    """player -> [most overs to plan for, usual overs a match], from his last 15 T20s in the side.

    The most is his second-highest, so one odd game does not count. See judge.md part 7.
    """
    games = defaultdict(list)
    for _, path in ratings.archives():
        with zipfile.ZipFile(path) as z:
            for name in z.namelist():
                if not name.endswith(".json"):
                    continue
                m = json.loads(z.read(name))
                info, used = m["info"], defaultdict(int)
                when, reg = info["dates"][0], info["registry"]["people"]
                if info["gender"] != "male" or when >= day:
                    continue
                for inn in m["innings"][:2]:
                    for o in inn.get("overs", []):
                        if o["deliveries"] and o["over"] < 20:
                            used[reg[o["deliveries"][0]["bowler"]]] += 1
                for side in info["players"].values():
                    for p in side:
                        games[reg[p]].append((when, used[reg[p]]))
    out = {}
    for p, v in games.items():
        overs = [n for _, n in sorted(v)[-15:]]
        out[p] = [sorted(overs)[-2] if len(overs) > 1 else overs[0], round(sum(overs) / len(overs), 2)]
    return out


def active(matches, since="2025-01-01"):
    return {m["info"]["registry"]["people"][p] for _, m in matches if m["info"]["dates"][0] >= since for side in m["info"]["players"].values() for p in side}


def picker(league, matches, ids):
    day = min(date.today().isoformat(), LAST[league])
    raw = (ROOT / f"{league}_json.zip").read_bytes()
    full = compile_day(matches, league, day, sha(raw), annual(matches, int(day[:4])))
    keep = {p for p in active(matches) if p in ids}
    short = lambda v: [round(float(x), 4) for x in v]
    data = dict(
        through=full["through"], mean=list(map(float, full["mean"])), scale=list(map(float, full["scale"])), beta=list(map(float, full["beta"])),
        phases={ids[p]: [short(t) for t in v] for p, v in full["phases"].items() if p in keep},
        usage={ids[p]: v for p, v in full["usage"].items() if p in keep},
        pairs={ids[p]: {ids[h]: short(t) for h, t in v.items() if h in keep} for p, v in full["pairs"].items() if p in keep},
    )
    return full, data


RUNS, FALLS = ("br", "wr", "xr", "dr"), ("bo", "eo", "mo")


def brain(balls, today, ids):
    """The exam-passing over model, refitted on every season, as plain numbers."""
    rows = pickle.loads(brain2.CACHE.read_bytes()) if brain2.CACHE.exists() else brain2.build()
    base, prob, y, z, _ = brain2.fold_states(rows)
    rx, wx = brain2.columns(rows, RUNS), over_brain.by_phase(rows, *FALLS)
    rs, ws = rx.std(0) + 1e-12, wx.std(0) + 1e-12
    rc = over_brain.linear(rx / rs, y - base, np.ones(len(y)), 60.0) / rs
    wc = over_brain.logistic(wx / ws, over_brain.logit(prob), z, 25.0) / ws
    known = ratings.styles()
    plain, full = ratings.fit(balls, today), ratings.fit(balls, today, style=ratings.style_arrays(balls, known))
    weight = plain["bowl_recent"]
    r3 = lambda v, d=4: [round(float(x), d) for x in v]
    players = {}
    for player, k in balls.players.items():
        if player not in ids:
            continue
        hand, sort = known.get(player, (0, None))
        row = dict(h=hand)
        if plain["bat_balls"][k] >= 60:
            row.update(br=r3(full["batkind_runs"][k]), bo=r3(full["batkind_out"][k], 5))
        if plain["bowl_balls"][k] >= 60:
            row.update(k=sort, wr=r3(plain["bowl_runs"][k]), eo=r3(full["bowl_out"][k], 5), hr=r3(full["bowlhand_runs"][k]), ho=r3(full["bowlhand_out"][k], 5))
        players[player] = row
    phases = [[q for q in rows if q["h"] == h] for h in range(3)]
    with_w, without = ([float(np.mean([q["runs"] for q in p if q["wicket"] == v])) for p in phases] for v in (1, 0))
    data = dict(
        run=dict(wr=r3(rc[3:6]), x=round(float(rc[6]), 4), d=round(float(rc[7]), 4)), out=dict(eo=r3(wc[3:6]), mo=r3(wc[6:9])),
        kind=dict(r=[[r3(v) for v in k] for k in full["kind_runs"]], o=[[r3(v, 5) for v in k] for k in full["kind_out"]]),
        usual=dict(wr=[round(float(np.average(plain["bowl_runs"][:, h], weights=weight)), 4) for h in range(3)], eo=[round(float(np.average(full["bowl_out"][:, h], weights=weight)), 5) for h in range(3)]),
        fresh=dict(wr=over_brain.NEW["bowl_runs"], eo=over_brain.NEW["bowl_out"]), today=[1.25, 1.27, 1.6],
        wicket=[round(float(np.mean([q["wicket"] for q in p])), 3) for p in phases], dip=[round(a - b, 2) for a, b in zip(with_w, without)],
    )
    # What an average bowler's match-up number looks like, so gaps are against him.
    data["usual"]["mo"] = [round(float(np.mean([q["mo"] for q in p])), 5) for p in phases]
    return data, players


def brain_vectors(data, players, ids, n=300):
    """Python's own answers for made-up over starts, for the browser to match."""
    rng, out = random.Random(9), []
    bowlers = [p for p, v in players.items() if "wr" in v]
    batters = [p for p, v in players.items() if "br" in v]
    for _ in range(n):
        w, pair, over = rng.choice(bowlers), rng.sample(batters, rng.choice([1, 2, 2, 2])), rng.randint(6, 19)
        h, live = ratings.phase(over), [rng.randint(0, 18), rng.uniform(-8, 12)]
        b, x, m = players[w], [], []
        for p in pair:
            q, r = players[p], []
            for f, bk, bh in (("r", "br", "hr"), ("o", "bo", "ho")):
                t = [data["kind"][f][b["k"]][s][h] for s in (0, 1)] if b["k"] is not None else [0, 0]
                spin = int((b["k"] or 0) >= 2)
                special = t[q["h"]] - 0.7 * t[0] - 0.3 * t[1] + q[bk][spin] - 0.6 * q[bk][0] - 0.4 * q[bk][1] + b[bh][q["h"]] - 0.7 * b[bh][0] - 0.3 * b[bh][1]
                r.append((0.0 if b["k"] is None else special, t[q["h"]] + (q[bk][spin] if b["k"] is not None else 0.0) + b[bh][q["h"]]))
            x.append(r[0][0])
            m.append(r[1][1])
        runs = data["run"]["wr"][h] * (b["wr"][h] - data["usual"]["wr"][h]) + data["run"]["x"] * np.mean(x) + data["run"]["d"] * live[1] / (live[0] + 24)
        lift = data["out"]["eo"][h] * (b["eo"][h] - data["usual"]["eo"][h]) + data["out"]["mo"][h] * (np.mean(m) - data["usual"]["mo"][h])
        out.append(dict(bowler=ids[w], pair=[ids[p] for p in pair], over=over, live=live, runs=float(runs), lift=float(lift)))
    return out


def vectors(league, matches, full, ids, n=40):
    """Real over breaks, as the page would see them, with Python's answer."""
    rng, out = random.Random(3), []
    recent = [m for _, m in matches if m["info"]["dates"][0] >= "2025-01-01" and len(m["innings"]) > 1]
    while len(out) < n:
        m = rng.choice(recent)
        reg, inn = m["info"]["registry"]["people"], rng.choice(m["innings"][:2])
        k = rng.randint(6, 18)
        overs, balls, score, lost = [], [], 0, 0
        for o in inn["overs"][:k]:
            d = []
            for b in o["deliveries"]:
                w = [dict(w, player_out=reg[w["player_out"]]) for w in b.get("wickets", [])]
                d.append(dict(b, bowler=reg[b["bowler"]], batter=reg[b["batter"]], non_striker=reg[b["non_striker"]], wickets=w))
                x = b.get("extras", {})
                score += b["runs"]["total"]
                lost += sum(v["kind"] not in ("retired hurt", "retired not out") for v in w)
                gone = {v["player_out"] for v in w}
                balls.append(dict(over=o["over"] + 1, bowler=ids.get(d[-1]["bowler"]), pair=[ids.get(p) for p in (d[-1]["batter"], d[-1]["non_striker"]) if p not in gone],
                                  charged=b["runs"]["batter"] + x.get("wides", 0) + x.get("noballs", 0), credit=sum(v["kind"] in full["credit"] for v in w)))
            overs.append(d)
        keep = active(matches)
        if len(overs) < k or any(b["bowler"] is None or None in b["pair"] for b in balls) or any(d[-1][f] not in keep for d in overs for f in ("batter", "non_striker", "bowler")):
            continue
        try:
            p = probabilities(full, score, lost, overs)
        except ValueError:
            continue
        out.append(dict(league=league, balls=balls, p={ids.get(q, q): v for q, v in p.items()}))
    return out


def early_vectors(league, matches, model, known, ids, n=40):
    """Real starts of overs 1-6 with the team sheet, and Python's chances."""
    rng, out = random.Random(5), []
    recent = [m for _, m in matches if m["info"]["dates"][0] >= "2025-01-01" and len(m["innings"]) > 1]
    while len(out) < n:
        m = rng.choice(recent)
        reg, inn, k = m["info"]["registry"]["people"], rng.choice(m["innings"][:2]), len(out) % 6
        side = next(t for t in m["info"]["teams"] if t != inn["team"])
        squad = sorted({reg[p] for p in m["info"]["players"][side]})
        first = [reg[o["deliveries"][0]["bowler"]] for o in inn["overs"][:k]]
        if len(first) < k or any(p not in ids for p in squad):
            continue
        spells = {p: [i for i, q in enumerate(first) if q == p] for p in squad}
        pool = [p for p in squad if not (k and first[-1] == p)]
        p = early.chances(np.array([early.features(known(q), k, spells[q]) for q in pool]), *(np.array(model[f]) for f in ("mean", "scale", "beta")))
        out.append(dict(league=league, squad=[ids[q] for q in squad], balls=[dict(over=i + 1, bowler=ids[q], pair=[], charged=0, credit=0) for i, q in enumerate(first)],
                        p={ids[q]: float(v) for q, v in zip(pool, p)}))
    return out


def main():
    ids, today = espn(), date.today().isoformat()
    balls = ratings.Balls()
    data, players = brain(balls, today, ids)
    data.update(built=today, players={})
    for p, (most, usual) in workload(today).items():
        if p in players:
            players[p].update(cap=most, w=usual)
    opening, known = early.export(balls, today)
    cases, starts = [], []
    for league in ("ipl", "bbl"):
        matches = load(ROOT / f"{league}_json.zip")
        full, data[league] = picker(league, matches, ids)
        keep = active(matches)
        data["players"].update({ids[p]: v for p, v in players.items() if p in keep})
        cases += vectors(league, matches, full, ids)
        if league in opening:
            data[league]["early"] = opening[league]
            for p in keep:
                if p in ids:
                    data["players"].setdefault(ids[p], {})["e"] = known(p)
            starts += early_vectors(league, matches, opening[league], known, ids)
    here = {p: v for p, v in players.items() if ids[p] in data["players"]}
    cases = dict(pick=cases, early=starts, brain=brain_vectors(data, here, ids))
    for path, name, value in (("website/data/captain-data.js", "CAPTAIN", data), ("website/test/captain-vectors.js", "CAPTAIN_VECTORS", cases)):
        text = json.dumps(value, separators=(",", ":"), allow_nan=False)
        (ROOT / path).write_text(f"var {name}={text};\n")
        print(path, len(text) // 1024, "KB")
    print(len(data["players"]), "players;", {k: data[k] for k in ("run", "out", "wicket", "dip")})


if __name__ == "__main__":
    main()
