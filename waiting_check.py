import json, warnings
from collections import defaultdict
from statistics import median
from sklearn.exceptions import ConvergenceWarning
from threadpoolctl import threadpool_limits
from depth_replay import build
from cricket import load
from depth_features import MODELS
from depth_fit import matrices
from progression_fit import predict


def cell_key(f):
    return tuple(
        next(k for k in f if k.startswith(p)) for p in ("A:innings_over_", "A:wickets_")
    )


def rate(rows, target):
    return float(sum((r["y"] == target) - r["p"][target] for r in rows) / len(rows))


def summarize(rows, within_year=False):
    cells = defaultdict(lambda: defaultdict(list))
    for r in rows:
        key = (r["year"], r["cell"]) if within_year else r["cell"]
        cells[key][r["high"]].append(r)
    totals = {2: [0.0, 0.0], 3: [0.0, 0.0]}
    n_cells = n_attempts = 0
    for groups in cells.values():
        high, low = groups[True], groups[False]
        if not high or not low:
            continue
        weight = len(high) * len(low) / (len(high) + len(low))
        n_cells += 1
        n_attempts += len(high) + len(low)
        for target in totals:
            diff = rate(high, target) - rate(low, target)
            totals[target][0] += weight * diff
            totals[target][1] += weight
    differences = {
        label: totals[target][0] / totals[target][1] if totals[target][1] else None
        for target, label in ((2, "boundary"), (3, "dismissal"))
    }
    return {
        "n_cells": n_cells,
        "n_attempts": n_attempts,
        "differences": differences,
        "high_share_before_matching": sum(r["high"] for r in rows) / len(rows),
    }


def main():
    warnings.simplefilter("error", ConvergenceWarning)
    rows, _ = build(load("ipl_json.zip"))
    X, names, y, years = matrices(rows)
    p = predict(X, names, y, years, MODELS["role"])
    train, test, pos = defaultdict(list), [], 0
    for _, year, f, outcome, _ in rows:
        if year >= 2023:
            prob, pos = p[pos], pos + 1
        if f["G:waiting_count"] <= 0:
            continue
        cell = cell_key(f)
        if year < 2023:
            train[cell].append(f["D:role_pace_sum"])
        else:
            test.append(
                {
                    "year": year,
                    "cell": cell,
                    "depth": f["D:role_pace_sum"],
                    "y": outcome,
                    "p": prob,
                }
            )
    thresholds = {c: median(v) for c, v in train.items() if len(v) >= 30}
    valid = [
        {**r, "high": r["depth"] > thresholds[r["cell"]]}
        for r in test
        if r["cell"] in thresholds
    ]
    annual = {
        str(y): summarize([r for r in valid if r["year"] == y])
        for y in sorted({r["year"] for r in valid})
    }
    print(
        json.dumps(
            {
                "pooled": summarize(valid),
                "within_year": summarize(valid, True),
                "annual": annual,
            },
            indent=2,
            sort_keys=True,
            allow_nan=False,
        )
    )


if __name__ == "__main__":
    with threadpool_limits(1):
        main()
