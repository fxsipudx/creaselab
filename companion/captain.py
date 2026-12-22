"""Data for brave calls and the bowling room.

    python -m companion.captain

Brave calls: the project's next-bowler model (NEXT_OVER.md), fitted on earlier
seasons. Bowling room: the over model that passed docs/research/over-brain.md.
"""

import csv
import json
import random
from collections import defaultdict
from datetime import date
from pathlib import Path

import numpy as np

import over_brain
from companion import ratings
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


def costs(balls, today):
    """Runs an over against an average bowler, by phase, and the wicket effect."""
    fits, rows = {}, []
    for league in ("ipl", "bbl"):
        rows += over_brain.overs(league, balls, fits)
    x, y, z = (np.array([r[k] for r in rows], float) for k in ("x", "runs", "wicket"))
    fold = np.unique([r["id"] for r in rows], return_inverse=True)[1] % 5
    base, prob = np.zeros(len(y)), np.zeros(len(y))
    for f in range(5):
        a, b = over_brain.state_models(x[fold != f], y[fold != f], z[fold != f])
        base[fold == f], prob[fold == f] = a.predict(x[fold == f]), b.predict_proba(x[fold == f])[:, 1]
    runs = over_brain.linear(over_brain.by_phase(rows, "br", "wr"), y - base, np.ones(len(y)), 0.5)[3:]
    out = over_brain.logistic(over_brain.by_phase(rows, "bo", "wo"), over_brain.logit(prob), z, 0.02)[3:]
    r = ratings.fit(balls, today)
    usual = [float(np.average(r["bowl_runs"][:, h], weights=r["bowl_recent"])) for h in range(3)]
    falls = [float(np.average(r["bowl_out"][:, h], weights=r["bowl_recent"])) for h in range(3)]
    chance = [float(np.mean([q["wicket"] for q in rows if q["h"] == h and q["league"] == "bbl"])) for h in range(3)]

    def one(player):
        k = r["players"].get(player)
        if k is None or r["bowl_balls"][k] < 60:
            return None
        cost = [round(float(runs[h] * (r["bowl_runs"][k, h] - usual[h])), 2) for h in range(3)]
        lift = [round(float(out[h] * (r["bowl_out"][k, h] - falls[h])), 3) for h in range(3)]
        return cost + lift

    new = [round(float(runs[h] * (over_brain.NEW["bowl_runs"] - usual[h])), 2) for h in range(3)]
    return one, new, chance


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


def main():
    ids, today = espn(), date.today().isoformat()
    balls = ratings.Balls()
    one, new, chance = costs(balls, today)
    data, cases = dict(built=today, new=new, wicket=[round(c, 3) for c in chance], cost={}), []
    for league in ("ipl", "bbl"):
        matches = load(ROOT / f"{league}_json.zip")
        full, data[league] = picker(league, matches, ids)
        data["cost"].update({ids[p]: c for p in active(matches) if p in ids and (c := one(p))})
        cases += vectors(league, matches, full, ids)
    for path, name, value in (("website/data/captain-data.js", "CAPTAIN", data), ("website/test/captain-vectors.js", "CAPTAIN_VECTORS", cases)):
        text = json.dumps(value, separators=(",", ":"), allow_nan=False)
        (ROOT / path).write_text(f"var {name}={text};\n")
        print(path, len(text) // 1024, "KB")
    print(len(data["cost"]), "bowlers rated, unknown bowler", new, "wicket chance", data["wicket"])


if __name__ == "__main__":
    main()
