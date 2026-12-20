import json, zipfile
from datetime import date
from pathlib import Path

EXCLUDED = {"retired hurt", "retired not out"}


def year_of(info):
    try:
        first = date.fromisoformat(str(info["dates"][0])).year
        last = date.fromisoformat(str(info["dates"][-1])).year
    except (KeyError, IndexError, TypeError, ValueError):
        return None
    return first if first == last and 2016 <= first <= 2026 else None


def stream(path):
    seen = set()
    with zipfile.ZipFile(path) as z:
        for name in sorted(n for n in z.namelist() if n.lower().endswith(".json")):
            mid = Path(name).stem
            if mid in seen:
                raise ValueError(f"Duplicate match id {mid}")
            seen.add(mid)
            m = json.loads(z.read(name))
            info = m.get("info", {})
            if year_of(info) is None:
                continue
            if info.get("overs") != 20 or info.get("balls_per_over", 6) != 6:
                continue
            yield from events(mid, m)


def innings_total(inn):
    return sum(
        d.get("runs", {}).get("total", 0)
        for ov in inn.get("overs", [])
        for d in ov.get("deliveries", [])
    )


def events(mid, m):
    info = m["info"]
    year = year_of(info)
    people = info.get("registry", {}).get("people", {})
    venue = str(info.get("venue", ""))
    innings = [x for x in m.get("innings", []) if not x.get("super_over")]
    if not innings:
        return
    use = [innings[0]]
    if len(innings) > 1:
        target = innings[1].get("target", {})
        valid = (
            not info.get("outcome", {}).get("method")
            and target.get("overs") == 20
            and target.get("runs") == innings_total(innings[0]) + 1
        )
        if valid:
            use.append(innings[1])
    for inum, inn in enumerate(use, 1):
        score = wickets = legal_balls = 0
        freehit = prev_wicket = False
        last3, stats, entry_wickets, entry_phase = [], {}, {}, {}
        target = inn.get("target", {})
        for ov in inn.get("overs", []):
            over = ov.get("over", 0)
            ball = 0
            for ordinal, d in enumerate(ov.get("deliveries", []), 1):
                batter = d["batter"]
                nonstriker = d["non_striker"]
                bowler = d["bowler"]
                for p in (batter, nonstriker):
                    if p not in stats:
                        stats[p] = [0, 0, 0]
                        entry_wickets[p] = wickets
                        entry_phase[p] = 0 if over < 6 else 1 if over < 15 else 2
                batid = people[batter]
                ex = d.get("extras", {})
                runs = d.get("runs", {})
                wide = bool(ex.get("wides") or ex.get("wide"))
                noball = bool(ex.get("noballs") or ex.get("noball"))
                legal = not (wide or noball)
                bruns = runs.get("batter", 0)
                totalruns = runs.get("total", 0)
                dismissals = [
                    w
                    for w in d.get("wickets", [])
                    if str(w.get("kind", "")).lower() not in EXCLUDED
                ]
                chase = (
                    min(
                        4.0,
                        max(
                            0.0,
                            (target.get("runs", 0) - score) / max(1, 120 - legal_balls),
                        ),
                    )
                    if inum == 2
                    else 0.0
                )
                # Use the active restriction, never when a future surge will start.
                # Cricsheet indexes attempts, including wides, not legal balls.
                at = over + min(ordinal, 9) / 10
                pp = inn.get("powerplays", [])
                restricted = any(p["from"] <= at <= p["to"] for p in pp)
                base = {
                    f"innings_over_{inum}_{over}": 1.0,
                    f"ball_{ball}": 1.0,
                    f"wickets_{wickets}": 1.0,
                    f"entry_wickets_{entry_wickets[batter]}": 1.0,
                    f"entry_phase_{entry_phase[batter]}": 1.0,
                    "freehit": float(freehit),
                    "restricted": float(restricted),
                    "score": score / 200.0,
                    "chase_required_runs_per_ball": chase,
                    "last3": sum(last3) / 12.0,
                    "prior_ball_wicket": float(prev_wicket),
                    "venue_" + venue: 1.0,
                    "bowler_" + people[bowler]: 1.0,
                    "batter_" + batid: 1.0,
                }
                if any(
                    w.get("player_out") == batter and w["kind"] != "retired out"
                    for w in dismissals
                ):
                    y = 3
                elif wide or noball:
                    y = 4
                elif bruns in (4, 6) and not runs.get("non_boundary"):
                    y = 2
                elif bruns > 0:
                    y = 1
                else:
                    y = 0
                faced, watched, priorruns = stats[batter]
                yield (mid, year, base, batid, faced, watched, priorruns, y)
                stats[batter][0] += int(not wide)
                stats[batter][2] += bruns
                if legal:
                    stats[nonstriker][1] += 1
                    legal_balls += 1
                    ball += 1
                score += totalruns
                wickets += len(dismissals)
                last3 = (last3 + [totalruns])[-3:]
                prev_wicket = bool(dismissals)
                if noball:
                    freehit = True
                elif not wide:
                    freehit = False
