"""Check remaining runs at three fixed checkpoints on unseen seasons."""
import json
from pathlib import Path

import numpy as np

from cricket import load
from resource_value import transitions


def check(train, test, V, b):
    def remaining(innings):
        for i, row in enumerate(innings):
            if row[0] == b:
                return row[1], sum(x[4] for x in innings[i:])

    pairs = [x for innings in train if (x := remaining(innings)) is not None]
    r = sum(actual for _, actual in pairs) / len(pairs)
    w0 = sum(wickets for wickets, _ in pairs) / len(pairs)
    e = sum(actual - V[b, wickets] for wickets, actual in pairs) / len(pairs)

    results = []
    for innings in test:
        if (x := remaining(innings)) is not None:
            wickets, actual = x
            results.append(
                {
                    "actual": actual,
                    "pooled": r,
                    "five": r - 5 * (wickets - w0),
                    "dynamic": float(V[b, wickets] + e),
                }
            )
    return results


def interval(rows):
    g = {}
    for r in rows:
        g.setdefault(r["year"], []).append(r)
    if len(g) <= 1:
        return None
    a = np.array(
        [
            [
                len(v),
                sum((r["dynamic"] - r["actual"]) ** 2 for r in v),
                sum((r["five"] - r["actual"]) ** 2 for r in v),
            ]
            for y, v in sorted(g.items())
        ],
        dtype=float,
    )
    i = np.random.default_rng(42).integers(0, len(a), (5000, len(a)))
    s = a[i].sum(axis=1)
    d = np.sqrt(s[:, 1] / s[:, 0]) - np.sqrt(s[:, 2] / s[:, 0])
    return {
        "ci95": np.percentile(d, [2.5, 97.5]).tolist(),
        "n_seasons_dynamic_better": int((a[:, 1] < a[:, 2]).sum()),
    }


def main():
    tables = json.loads(Path("resource-results/tables.json").read_text())
    games = [
        (m["info"]["dates"], tr)
        for _, m in load("ipl_json.zip")
        if (tr := transitions(m))
    ]
    for years in (range(2018, 2026), [2026]):
        for b in (84, 60, 30):
            rows = []
            for year in map(str, years):
                train = [tr for dates, tr in games if dates[-1][:4] < year]
                test = [tr for dates, tr in games if dates[0][:4] == year]
                audit = tables[year]
                if audit["through"] >= year or audit["n"] != len(train):
                    raise ValueError("resource history mismatch")
                rows.extend(
                    dict(r, year=year)
                    for r in check(train, test, np.array(audit["V"]), b)
                )
            rmse = {
                key: float(
                    np.sqrt(np.mean([(x["actual"] - x[key]) ** 2 for x in rows]))
                )
                for key in ("pooled", "five", "dynamic")
            }
            print(years[0], years[-1], (120 - b) // 6, len(rows), rmse, interval(rows))


if __name__ == "__main__":
    main()
