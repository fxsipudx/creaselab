import argparse, glob, hashlib, json, os
from itertools import groupby
from lineup_data import read_games
from lineup_model import predict
from metrics import evaluate

CONTROLS = ("backtest/post_predictions.json", "holdout/post_predictions.json")
BASES = ("domestic", "shuffled", "franchise", "trees", "coin")


def load_json(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def write_json(path, value):
    with open(path, "x", encoding="utf-8") as f:
        json.dump(value, f, indent=2, sort_keys=True)
        f.write("\n")


def sha256(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def control_rows(path):
    data = load_json(path)
    if isinstance(data, dict):
        if "id" in data and "probs" in data:
            return [data]
        for key in ("predictions", "rows", "games"):
            if isinstance(data.get(key), list):
                return data[key]
        data = [v for v in data.values() if isinstance(v, dict) and "id" in v]
    return data


def load_controls():
    rows = {}
    for path in CONTROLS:
        for row in control_rows(path):
            old = rows.setdefault(row["id"], row)
            if old != row:
                raise ValueError(f"conflicting control predictions for {row['id']}")
    return rows


def verify_control(game, control):
    if control["through"] >= game["date"] or any(
        control.get(k) != game.get(k) for k in ("date", "teams", "y")
    ):
        raise ValueError(f"control mismatch for {game['id']}")


def player_counts(history, game):
    non_ipl, last_ipl = set(), {}
    for h in history:
        for team, players in zip(h["teams"], h["players"]):
            for p in players:
                if h["league"] == "ipl":
                    last_ipl[p] = team
                else:
                    non_ipl.add(p)
    current = {p: t for t, ps in zip(game["teams"], game["players"]) for p in ps}
    starters = set(current)
    return sum(p in non_ipl for p in starters), sum(
        p in last_ipl and last_ipl[p] != current[p] for p in starters
    )


def paired(rows):
    if not rows:
        return {}
    out = {}
    for base in BASES:
        transfer_rows = []
        for row in rows:
            probs = dict(row["probs"])
            probs["transfer"] = probs[base]
            transfer_rows.append({**row, "probs": probs})
        out[base] = evaluate(transfer_rows)["models"]["linked"][
            "log_loss_difference_vs_transfer"
        ]
    return out


def decided_ipl(games):
    rows = [
        g
        for g in games
        if g["league"] == "ipl"
        and g.get("y") in (0, 1)
        and 2018 <= int(g["date"][:4]) <= 2026
    ]
    return sorted(rows, key=lambda g: (g["date"], str(g["id"])))


def manifest(skipped):
    patterns = ("lineup*.py", "cricket.py", "eras.py", "metrics.py", "*_json.zip")
    names = [p for pattern in patterns for p in glob.glob(pattern)] + list(CONTROLS)
    paths = sorted({p for p in names if os.path.isfile(p)})
    return {"skipped": skipped, "sha256": {p: sha256(p) for p in paths}}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--fixture")
    parser.add_argument("--out", default="lineup-results")
    args = parser.parse_args()
    fixture = load_json(args.fixture) if args.fixture else None
    games, skipped, q = read_games(fixture)
    games = sorted(games, key=lambda g: g["end"])
    if q is not None:
        result = {
            "prediction": predict(games, [q])[0],
            "teams": q.get("teams"),
            "latest_end": max((g["end"] for g in games), default=None),
        }
        print(json.dumps(result, sort_keys=True))
        return
    controls, rows = load_controls(), []
    for day, day_group in groupby(decided_ipl(games), key=lambda g: g["date"][:10]):
        test_games = list(day_group)
        cutoff = min(g["date"] for g in test_games)
        history = [g for g in games if g["end"] < cutoff]
        test = [
            {k: v for k, v in g.items() if k not in ("y", "end")} for g in test_games
        ]
        through = max((g["end"] for g in history), default=None)
        predictions = predict(history, test)
        if len(predictions) != len(test_games):
            raise ValueError("predict returned wrong row count")
        for game, prediction in zip(test_games, predictions):
            control = controls[game["id"]]
            verify_control(game, control)
            saved = control.get("probs", control.get("probabilities", control))
            probs = dict(prediction)
            probs.update(coin=0.5, trees=saved["trees"], adjusted=saved["adjusted"])
            external_count, movers = player_counts(history, game)
            rows.append(
                {
                    "id": game["id"],
                    "date": game["date"],
                    "teams": game["teams"],
                    "y": game["y"],
                    "through": through,
                    "probs": probs,
                    "external_count": external_count,
                    "movers": movers,
                }
            )
    if {row["id"] for row in rows} != set(controls) or len(rows) != len(controls):
        raise ValueError("incomplete matched comparison")
    os.makedirs(args.out, exist_ok=False)
    periods = {
        "2018-25": [r for r in rows if int(r["date"][:4]) <= 2025],
        "exploratory_2026": [r for r in rows if int(r["date"][:4]) == 2026],
    }
    metrics = {name: evaluate(rs) if rs else {} for name, rs in periods.items()}
    metrics["paired_linked_differences"] = {
        name: paired(rs) for name, rs in periods.items()
    }
    for name, value in (
        ("predictions.json", rows),
        ("metrics.json", metrics),
        ("manifest.json", manifest(skipped)),
    ):
        write_json(os.path.join(args.out, name), value)


if __name__ == "__main__":
    main()
