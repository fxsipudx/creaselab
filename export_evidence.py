"""Export the retrospective benchmark after replaying the core and two studies."""
import csv
import hashlib
import json
from pathlib import Path

import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

import verify_evidence
from cricket import load
from innings_data import replay
from resource_check import check
from resource_value import transitions


def get(path):
    rows = json.loads(Path(path).read_text())
    index = {row["id"]: row for row in rows}
    if len(index) != len(rows) or any(r["through"] >= r["date"] for r in rows):
        raise ValueError(f"duplicate or invalid cutoff in {path}")
    return index


def break_probs():
    rows, _ = replay(load("ipl_json.zip"))
    rows = [r for r in rows if r.get("eligible")]
    out = {}
    for year in map(str, range(2018, 2027)):
        train = [r for r in rows if r["date"][:4] < year]
        test = [r for r in rows if r["date"][:4] == year]
        model = make_pipeline(StandardScaler(), LogisticRegression(C=0.05))
        model.fit(
            [[r["score"] - r["par"]] for r in train],
            [bool(r["y"]) != (r["first"] == r["teams"][0]) for r in train],
        )
        X = [[r["score"] - r["par"]] for r in test]
        for r, probs in zip(test, model.predict_proba(X)):
            col = 0 if r["first"] == r["teams"][0] else 1
            out[r["id"]] = float(probs[col])
    return out


def winners(root):
    pre = {
        **get("backtest/pre_predictions.json"),
        **get("holdout/pre_predictions.json"),
    }
    line = get("lineup-results/predictions.json")
    res = get("resource-results/predictions.json")
    if set(pre) != set(line) or set(line) != set(res):
        raise ValueError("id mismatch")
    for i in pre:
        for k in ("teams", "date", "y"):
            if line[i][k] != pre[i][k] or res[i][k] != pre[i][k]:
                raise ValueError(f"{k} mismatch for {i}")
    br = break_probs()
    with open(root / "winners.csv", "x", newline="") as f:
        w = csv.DictWriter(f, verify_evidence.WHEADER, lineterminator="\n")
        w.writeheader()
        for i in pre:
            pp, lp, rp = pre[i]["probs"], line[i]["probs"], res[i]["probs"]
            w.writerow(
                {
                    "id": i,
                    "date": pre[i]["date"],
                    "y": pre[i]["y"],
                    "team_a": pre[i]["teams"][0],
                    "team_b": pre[i]["teams"][1],
                    "pre_trees": pp["trees"],
                    "post_fixed": rp["fixed"],
                    "post_trees": rp["trees"],
                    "constant": rp["constant"],
                    "dynamic": rp["dynamic"],
                    "linked": lp["linked"],
                    "domestic": lp["domestic"],
                    "shuffled": lp["shuffled"],
                    "franchise": lp["franchise"],
                    "break_simple": br.get(i),
                }
            )


def remaining(root):
    games = []
    for mid, m in load("ipl_json.zip"):
        dates = m["info"]["dates"]
        tr = transitions(m)
        if tr:
            games.append((mid, dates, tr))
    tables = json.loads(Path("resource-results/tables.json").read_text())
    path = root / "remaining.csv"
    with open(path, "x", newline="") as f:
        writer = csv.DictWriter(
            f, fieldnames=verify_evidence.RHEADER, lineterminator="\n"
        )
        writer.writeheader()
        for year in map(str, range(2018, 2027)):
            train = [tr for _, dates, tr in games if dates[-1][:4] < year]
            if tables[year]["through"] >= year or tables[year]["n"] != len(train):
                raise ValueError("resource history mismatch")
            for over in (6, 10, 15):
                b = 120 - 6 * over
                test = [
                    (mid, tr)
                    for mid, dates, tr in games
                    if dates[0][:4] == year and any(x[0] == b for x in tr)
                ]
                results = check(
                    train, [tr for _, tr in test], np.array(tables[year]["V"]), b
                )
                for (mid, _), result in zip(test, results, strict=True):
                    row = {"id": mid, "year": year, "over": over, **result}
                    writer.writerow(row)


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def finish(root):
    metrics = verify_evidence.summarize(root)
    (root / "metrics.json").write_text(
        json.dumps(metrics, indent=2, sort_keys=True) + "\n"
    )
    files = {n: sha(root / n) for n in ("winners.csv", "remaining.csv", "metrics.json")}
    inputs = {}
    for folder in ("backtest", "holdout", "lineup-results", "resource-results"):
        manifest = json.loads((Path(folder) / "manifest.json").read_text())
        for name, digest in manifest.get("sha256", manifest).items():
            if sha(name) != digest:
                raise ValueError(f"stale input: {name} in {folder}")
            inputs[name] = digest
    for name in (
        "export_evidence.py",
        "verify_evidence.py",
        "requirements.txt",
        "innings_data.py",
        "resource-results/tables.json",
    ):
        inputs[name] = sha(name)
    manifest = {"files": files, "inputs": inputs}
    (root / "manifest.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n"
    )


if __name__ == "__main__":
    root = Path("evidence")
    root.mkdir(exist_ok=False)
    winners(root)
    remaining(root)
    finish(root)
