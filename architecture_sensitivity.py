"""Exploratory wider-grid validation, leaving the primary run untouched."""
import argparse
import json
from pathlib import Path

import numpy as np
from threadpoolctl import threadpool_limits

from architecture_study import GRID, design, losses, probabilities, report
from progression_data import stream


def rolling(rows, y, settings):
    indices = []
    predictions = {k: [] for k in settings}
    for year in range(2023, 2027):
        xt, xv, tr, te = design(rows, year, year + 1)
        indices.extend(te)
        for m, v in settings.items():
            predictions[m].append(probabilities(m, v, xt, y[tr], xv))
    preds = {m: np.vstack(p) for m, p in predictions.items()}
    _, metrics = report(rows, np.array(indices), preds, y[indices])
    return dict(
        loss=metrics["scores"]["loss"],
        boundary_rate={m: float(p[:, 2].mean()) for m, p in preds.items()},
    )


def check(root, league):
    work = root / league
    meta = json.loads((work / "manifest.json").read_text())
    rows = list(stream(league + "_json.zip"))
    y = np.array([r[7] for r in rows])
    xt, xv, tr, va = design(rows, 2021, 2023)
    best = {}
    for m, extra in (("logit", (0.001, 0.003)), ("trees", (600,))):
        scores = {v: meta["validation"][m][str(v)] for v in GRID[m]}
        for v in extra:
            scores[v] = float(losses(probabilities(m, v, xt, y[tr], xv), y[va]).mean())
        best[m] = min(scores, key=scores.get)
    xt, xv, tr, te = design(rows, 2023, 2027)
    result = {}
    for m, v in best.items():
        if v == meta["settings"][m]:
            p = np.load(work / "probabilities.npz")[m]
        else:
            p = probabilities(m, v, xt, y[tr], xv)
        result[m] = float(losses(p, y[te]).mean())
    summary = dict(settings=best, loss=result)
    if league == "ipl":
        summary["annual_refit"] = rolling(rows, y, meta["settings"])
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=Path("architecture-results"))
    root = parser.parse_args().root
    with threadpool_limits(1):
        for league in ("ipl", "bbl", "cpl", "psl", "sma"):
            print(league, json.dumps(check(root, league)), flush=True)
