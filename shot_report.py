from datetime import date
from itertools import product
import numpy as np

MODELS = ("A", "B", "C", "D", "E", "alternate")
DIFFS = (
    ("D", "C"),
    ("alternate", "C"),
    ("B", "A"),
    ("C", "B"),
    ("E", "D"),
    ("E", "A"),
    ("D", "A"),
)
PERIODS = {"main": tuple(range(2021, 2025)), "stale": tuple(range(2025, 2027))}
SUBSETS = ("all", "experienced")
YEAR_PERIOD = {y: p for p, ys in PERIODS.items() for y in ys}


def _cell():
    return {"n": 0, "ids": set(), "loss": {m: 0.0 for m in MODELS}}


def _means(loss, n):
    return {m: (loss[m] / n if n else None) for m in MODELS}


def _pooled(rows, indexes):
    n = sum(rows[i][0] for i in indexes)
    return (
        None
        if not n
        else sum(rows[i][1] for i in indexes) / n - sum(rows[i][2] for i in indexes) / n
    )


def _difference(rows):
    seasons = range(len(rows))
    boot = [
        x
        for x in (_pooled(rows, ix) for ix in product(seasons, repeat=len(rows)))
        if x is not None
    ]
    loo = [
        x
        for x in (_pooled(rows, [j for j in seasons if j != i]) for i in seasons)
        if x is not None
    ]
    return {
        "observed": _pooled(rows, seasons),
        "ci95": [float(x) for x in np.quantile(boot, (0.025, 0.975))]
        if boot
        else [None, None],
        "leave_one_season_out_range": [min(loo), max(loo)] if loo else [None, None],
    }


def _finish(cells):
    values = list(cells.values())
    n = sum(x["n"] for x in values)
    ids = set().union(*(x["ids"] for x in values))
    loss = {m: sum(x["loss"][m] for x in values) for m in MODELS}
    by_season = {
        str(y): {
            "n": x["n"],
            "matches": len(x["ids"]),
            "mean_log_loss": _means(x["loss"], x["n"]),
        }
        for y, x in cells.items()
    }
    differences = {}
    for a, b in DIFFS:
        rows = [(x["n"], x["loss"][a], x["loss"][b]) for x in values]
        differences[f"{a}-{b}"] = _difference(rows)
    return {
        "total_n": n,
        "matches": len(ids),
        "mean_log_loss": _means(loss, n),
        "by_season": by_season,
        "primary_difference": "D-C",
        "differences": differences,
    }


def summarize(records):
    data = {
        p: {s: {y: _cell() for y in ys} for s in SUBSETS} for p, ys in PERIODS.items()
    }
    for r in records:
        y = date.fromisoformat(str(r["date"])[:10]).year
        p, s = YEAR_PERIOD.get(y), r.get("subset")
        if p is None or s not in SUBSETS:
            continue
        c = data[p][s][y]
        c["n"] += int(r.get("n", r.get("n_deliveries", r.get("deliveries", 0))))
        c["ids"].add(r.get("id"))
        for m in MODELS:
            c["loss"][m] += float(r["loss"][m])
    return {p: {s: _finish(data[p][s]) for s in SUBSETS} for p in PERIODS}
