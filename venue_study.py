import argparse
import hashlib
import json
from pathlib import Path

import simulate
from chase import Chase
from cricket import fixture, team
from eras import FILES, Pool, events
from metrics import evaluate
from venue import Venue


class VenuePool:
    def __init__(self, pool, venues):
        self.pool = pool
        self.venues = venues

    def __getattr__(self, name):
        return getattr(self.pool, name)

    def distributions(self, f, rules, cross):
        base, squads = self.pool.distributions(f, rules, cross)
        if cross:
            return self.venues.adjust(f, base), squads
        return base, squads


def paired_forecast(pool, chase, venues, f, draws):
    rates = chase.rates(f["date"])
    ordinary = simulate.forecast(pool, f, draws, rates)
    adjusted = simulate.forecast(VenuePool(pool, venues), f, draws, rates)
    return {
        "date": f["date"],
        "teams": ordinary["teams"],
        "through": ordinary["through"],
        "venue": str(f["venue"]),
        "probs": {
            "coin": ordinary["probs"]["coin"],
            "transfer": ordinary["probs"]["chase"],
            "venue": adjusted["probs"]["chase"],
        },
        "innings": {
            "transfer": {"mean": ordinary["innings"]["transfer"]["mean"]},
            "venue": {"mean": adjusted["innings"]["transfer"]["mean"]},
        },
    }


def run(draws, target=None):
    state = Pool()
    chase = Chase()
    venues = Venue()
    rows = []
    for action, (day, mid, league, match) in events():
        if target and day >= target["date"]:
            break
        if action == "update":
            state.update(day, league, match)
            if league == "ipl":
                chase.update(match)
                venues.update(match)
        elif not target and "2018" <= day < "2027":
            info = match["info"]
            outcome = info["outcome"]
            winner = team(outcome.get("winner") or outcome.get("eliminator"))
            if not winner:
                continue
            row = paired_forecast(state, chase, venues, fixture(match), draws)
            if winner not in row["teams"]:
                raise ValueError(mid)
            row["id"] = mid
            row["y"] = int(winner == row["teams"][0])
            inn = match["innings"][0]
            if ("method" not in outcome and info["overs"] == 20 and len(match["innings"]) >= 2
                    and match["innings"][1].get("target", {}).get("overs") == 20):
                row["runs"] = sum(d["runs"]["total"] for o in inn["overs"] for d in o["deliveries"])
            rows.append(row)
    if target:
        return paired_forecast(state, chase, venues, target, draws)
    return rows


def summarize(rows):
    result = evaluate(rows)
    scored = [r for r in rows if "runs" in r]
    paired = {"n": len(scored)}
    for name in ("transfer", "venue"):
        paired[name] = (float(sum(abs(r["innings"][name]["mean"] - r["runs"])
                                  for r in scored) / len(scored)) if scored else None)
    result["paired_first_innings_mae"] = paired
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--fixture", type=Path)
    parser.add_argument("--draws", type=int, default=4096)
    parser.add_argument("--out", type=Path, default=Path("venue-results"))
    args = parser.parse_args()
    if args.fixture:
        result = run(args.draws, json.loads(args.fixture.read_text()))
        print(json.dumps(result, indent=2, allow_nan=False))
    else:
        args.out.mkdir(exist_ok=False)
        rows = run(args.draws)
        groups = {"2018-25": [r for r in rows if r["date"] < "2026"],
                  "exploratory_2026": [r for r in rows if r["date"] >= "2026"]}
        reports = {name: summarize(group) for name, group in groups.items()}
        manifest = {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                    for p in [*FILES.values(), *Path(".").glob("*.py")]}
        for name, obj in (("predictions", rows), ("metrics", reports), ("manifest", manifest)):
            (args.out / f"{name}.json").write_text(json.dumps(obj, indent=2, allow_nan=False))
        for name, report in reports.items():
            print(name, report["n_matches"], {k: round(v["log_loss"], 5)
                                              for k, v in report["models"].items()})
