import argparse
import copy
import hashlib
import json
from pathlib import Path

from matchup_engine import matchup_probs
from matchup import Matchups
from chase import Chase
from cricket import fixture, team
from eras import events, Pool, FILES
from metrics import evaluate


def run(draws, target=None):
    pool, chase, mx, rows = Pool(), Chase(), Matchups(), []
    for action, (day, mid, league, match) in events():
        if target and day >= target["date"]:
            break
        if action == "update":
            pool.update(day, league, match)
            if league == "ipl":
                chase.update(match)
                mx.update(match)
        elif not target and "2018" <= day < "2027":
            outcome = match["info"]["outcome"]
            winner = team(outcome.get("winner") or outcome.get("eliminator"))
            if not winner:
                continue
            f = fixture(match)
            if winner not in f["teams"]:
                raise ValueError(mid)
            probs = matchup_probs(pool, f, draws, chase.rates(day), mx)
            rows.append(dict(id=mid, date=day, teams=f["teams"], through=pool.through,
                             y=int(winner == f["teams"][0]), probs=probs))
    if target:
        probs = matchup_probs(pool, target, draws, chase.rates(target["date"]), mx)
        return dict(teams=target["teams"], through=pool.through, probs=probs)
    return rows


def report(rows):
    result = evaluate(rows)
    styled = copy.deepcopy(rows)
    for row in styled:
        row["probs"]["transfer"] = row["probs"]["style"]
    paired = evaluate(styled)
    result["pair_vs_style"] = paired["models"]["pair"]["log_loss_difference_vs_transfer"]
    return result


def backtest(draws, out):
    out.mkdir(exist_ok=False)
    rows = run(draws)
    groups = {"2018-25": [r for r in rows if r["date"] < "2026"],
              "exploratory_2026": [r for r in rows if r["date"] >= "2026"]}
    metrics = {name: report(group) for name, group in groups.items()}
    files = sorted(Path(".").glob("*.py")) + [Path("player_meta.csv"), *FILES.values()]
    manifest = {str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in files}
    for name, obj in (("predictions", rows), ("metrics", metrics), ("manifest", manifest)):
        (out / f"{name}.json").write_text(json.dumps(obj, indent=2, allow_nan=False))
    for name, metrics_group in metrics.items():
        print(name, metrics_group["n_matches"],
              {k: round(v["log_loss"], 5) for k, v in metrics_group["models"].items()})


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--draws", type=int, default=4096)
    parser.add_argument("--fixture", type=Path)
    parser.add_argument("--out", type=Path, default=Path("matchup-results"))
    args = parser.parse_args()
    if args.fixture:
        target = json.loads(args.fixture.read_text())
        print(json.dumps(run(args.draws, target), indent=2, allow_nan=False))
    else:
        backtest(args.draws, args.out)