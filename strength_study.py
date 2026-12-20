import argparse, glob, hashlib, heapq, json
from pathlib import Path
from cricket import team, load
from metrics import evaluate
from strength import Strength

EXTRA = ("elo", "team", "trees")


def replay(matches, target=None):
    ids = [mid for mid, _ in matches]
    if len(ids) != len(set(ids)):
        raise ValueError("duplicate match IDs")
    models = {
        "dynamic": Strength(),
        "no_reset": Strength(reset=1.0),
        "static": Strength(reset=1.0, half_life=float("inf")),
    }
    heap = []

    def release(day):
        while heap and heap[0][0] < day:
            end, _, winner, loser = heapq.heappop(heap)
            for model in models.values():
                model.update(end, winner, loser)

    def through():
        return max(model.through or "" for model in models.values())

    def probabilities(day, a, b):
        return {"coin": 0.5, **{k: m.predict(day, a, b) for k, m in models.items()}}

    def parsed(match):
        info = match["info"]
        outcome = info.get("outcome", {})
        raw = outcome.get("winner") or outcome.get("eliminator")
        if not raw:
            return None
        sides = sorted(team(t) for t in info["teams"])
        winner = team(raw)
        if winner not in sides or len(sides) != 2 or len(set(sides)) != 2:
            raise ValueError("invalid winner or teams")
        return info, sides, winner, sides[0] if winner == sides[1] else sides[1]

    if target is not None:
        day = target["date"]
        for seq, (_, match) in enumerate(matches):
            if match["info"]["dates"][0] >= day:
                break
            item = parsed(match)
            if item:
                heapq.heappush(heap, (item[0]["dates"][-1], seq, item[2], item[3]))
        release(day)
        sides = [team(t) for t in target["teams"]]
        if len(sides) != 2 or len(set(sides)) != 2:
            raise ValueError("target sides must be two distinct teams")
        return {
            "date": day,
            "teams": sides,
            "through": through(),
            "probs": probabilities(day, sides[0], sides[1]),
        }

    rows = []
    for seq, (mid, match) in enumerate(matches):
        item = parsed(match)
        if not item:
            continue
        info, sides, winner, loser = item
        start, end = info["dates"][0], info["dates"][-1]
        release(start)
        rows.append(
            {
                "date": start,
                "id": mid,
                "teams": sides,
                "y": int(sides[0] == winner),
                "through": through(),
                "probs": probabilities(start, sides[0], sides[1]),
            }
        )
        heapq.heappush(heap, (end, seq, winner, loser))
    return rows


def external_y(x):
    if "y" in x:
        return int(x["y"])
    outcome = x.get("outcome", x.get("winner"))
    if isinstance(outcome, (bool, int, float)) or str(outcome) in ("0", "1"):
        return int(outcome)
    return int(team(outcome) == team(x["teams"][0]))


def merge(rows, path):
    data = json.loads(Path(path).read_text())
    by_id = {str(x.get("id", x.get("match_id", x.get("mid")))): x for x in data}
    assert len(rows) == len(data) == len(by_id)
    for row in rows:
        key = str(row["id"])
        assert key in by_id
        x = by_id[key]
        assert row["date"] == x["date"] and row["teams"] == [
            team(t) for t in x["teams"]
        ]
        assert row["y"] == external_y(x)
        row["probs"].update(
            (k, x.get("probs", x.get("probabilities", x))[k]) for k in EXTRA
        )


def write_json(path, obj):
    path.write_text(json.dumps(obj, indent=2, default=float) + "\n")


def study(matches, outdir):
    rows = [r for r in replay(matches) if 2018 <= int(r["date"][:4]) <= 2026]
    back = [r for r in rows if int(r["date"][:4]) <= 2025]
    hold = [r for r in rows if int(r["date"][:4]) == 2026]
    merge(back, "backtest/pre_predictions.json")
    merge(hold, "holdout/pre_predictions.json")
    reports = {"2018-25": evaluate(back), "exploratory_2026": evaluate(hold)}
    out = Path(outdir)
    out.mkdir(parents=True)
    write_json(out / "predictions.json", rows)
    write_json(out / "metrics.json", reports)
    deps = sorted(glob.glob("*.py")) + [
        "ipl_json.zip",
        "backtest/pre_predictions.json",
        "holdout/pre_predictions.json",
    ]
    manifest = {
        "rows": len(rows),
        "hash": "sha256",
        "dependencies": {
            p: hashlib.sha256(Path(p).read_bytes()).hexdigest() for p in deps
        },
    }
    write_json(out / "manifest.json", manifest)
    for name, report in reports.items():
        print(name, {k: v["log_loss"] for k, v in report["models"].items()})


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--fixture")
    parser.add_argument("--out", default="strength-results")
    args = parser.parse_args()
    matches = load("ipl_json.zip")
    if args.fixture:
        text = (
            args.fixture
            if args.fixture.lstrip().startswith("{")
            else Path(args.fixture).read_text()
        )
        print(json.dumps(replay(matches, json.loads(text)), default=float))
    else:
        study(matches, args.out)


if __name__ == "__main__":
    main()
