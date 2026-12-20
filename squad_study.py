import argparse
import hashlib
import json
from datetime import datetime
from pathlib import Path

from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from cricket import load
from metrics import evaluate
from squad_replay import replay


def _features(row, name):
    base, prior, diff = row["base"], row["prior"], row["diff"]
    return {
        "team": base,
        "previous": base + prior,
        "projected": base + diff[:6],
        "squad": base + diff,
    }[name]


def _fit(X, y):
    model = make_pipeline(
        StandardScaler(), LogisticRegression(C=0.002, fit_intercept=False)
    )
    return model.fit(X + [[-z for z in x] for x in X], y + [1 - z for z in y])


def predict(train, test):
    train_end = max(datetime.fromisoformat(r["date"]) for r in train)
    test_start = min(datetime.fromisoformat(r["date"]) for r in test)
    if train_end >= test_start:
        raise ValueError("max(train date) must be less than min(test date)")
    names = ("team", "previous", "projected", "squad")
    models = {
        name: _fit([_features(r, name) for r in train], [r["y"] for r in train])
        for name in names
    }
    output = []
    for row in test:
        probs = {"coin": 0.5}
        for name, model in models.items():
            probs[name] = float(model.predict_proba([_features(row, name)])[0, 1])
        output.append(probs)
    return output


def report(rows):
    if not rows:
        raise ValueError("rows must not be empty")
    output = evaluate(rows)
    denominator = 2 * len(rows)
    output["means_per_team"] = {
        key: sum(row[key] for row in rows) / denominator
        for key in ("hits", "previous_hits", "covered")
    }
    transfer_rows = [
        {**row, "probs": {**row["probs"], "transfer": row["probs"]["previous"]}}
        for row in rows
    ]
    paired = evaluate(transfer_rows)["models"]["squad"][
        "log_loss_difference_vs_transfer"
    ]
    output["models"]["squad"]["log_loss_difference_vs_previous"] = paired
    return output


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--fixture", type=Path)
    ap.add_argument("--out", type=Path, default=Path("squad-results"))
    a = ap.parse_args()
    fixture_dict_or_None = (
        json.loads(a.fixture.read_text(encoding="utf-8")) if a.fixture else None
    )
    rows, target = replay(load("ipl_json.zip"), fixture_dict_or_None)
    if target is not None:
        train = [r for r in rows if r["date"][:4] < target["date"][:4]]
        print(json.dumps({**target, "probs": predict(train, [target])[0]}, indent=2))
        return
    predicted = []
    frozen = Path("strength-results/predictions.json")
    by_id = {r["id"]: r for r in json.loads(frozen.read_text())}
    for year in range(2020, 2027):
        y = str(year)
        train = [r for r in rows if r["date"][:4] < y]
        test = [r for r in rows if r["date"][:4] == y]
        for r, p in zip(test, predict(train, test)):
            original = by_id[r["id"]]
            if any(r[k] != original[k] for k in ("teams", "date", "y")):
                raise ValueError(r["id"])
            r["probs"] = {**p, "trees": original["probs"]["trees"]}
            predicted.append(r)
    out = a.out
    out.mkdir(parents=True, exist_ok=False)
    (out / "predictions.json").write_text(
        json.dumps(predicted, indent=2), encoding="utf-8"
    )
    metrics = {
        "2020-25": report([r for r in predicted if r["date"][:4] < "2026"]),
        "exploratory_2026": report([r for r in predicted if r["date"][:4] == "2026"]),
    }
    (out / "metrics.json").write_text(json.dumps(metrics, indent=2), encoding="utf-8")
    files = sorted(Path(".").glob("*.py")) + [
        Path("ipl_json.zip"),
        Path("auction_players.csv"),
        Path("auction_player_seasons.csv"),
        frozen,
    ]
    manifest = {str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in files}
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2))
    for name, result in metrics.items():
        print(
            name,
            result["means_per_team"],
            {k: v["log_loss"] for k, v in result["models"].items()},
        )


if __name__ == "__main__":
    main()
