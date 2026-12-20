import json
from pathlib import Path

import metrics
from cricket import load
from innings_data import replay
from scipy.special import expit
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

RESULTS = Path("innings-results")


def year(row):
    return int(str(row["date"])[:4])


def second_won(row):
    return bool(row["y"]) != (row["first"] == row["teams"][0])


def main():
    rows, _ = replay(load("ipl_json.zip"))
    rows = [r for r in rows if r.get("eligible")]
    with open(RESULTS / "predictions.json", encoding="utf-8") as fh:
        predictions = {p["id"]: p for p in json.load(fh)}
    primary, exploratory = [], []
    for target_year in range(2018, 2027):
        train = [r for r in rows if year(r) < target_year]
        test = [r for r in rows if year(r) == target_year]
        model = make_pipeline(StandardScaler(), LogisticRegression(C=0.05))
        model.fit(
            [[r["score"] - r["par"]] for r in train], [second_won(r) for r in train]
        )
        scored = []
        for r in test:
            diff = r["score"] - r["par"]
            transfer = float(model.predict_proba([[diff]])[0, 1])
            f = predictions[r["id"]]["forecast"]
            full = float(expit(f["logit_at_par"] + f["slope"] * diff))
            if r["first"] == r["teams"][0]:
                transfer, full = 1.0 - transfer, 1.0 - full
            probs = {"transfer": transfer, "full": full, "coin": 0.5}
            scored.append({"date": r["date"], "y": int(r["y"]), "probs": probs})
        (primary if target_year < 2026 else exploratory).extend(scored)
    evaluations = {
        "2018-25": metrics.evaluate(primary),
        "exploratory_2026": metrics.evaluate(exploratory),
    }
    with open(RESULTS / "target-check.json", "x", encoding="utf-8") as fh:
        json.dump(evaluations, fh, indent=2, default=float)


if __name__ == "__main__":
    main()
