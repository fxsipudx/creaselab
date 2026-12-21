"""Matched A/B/C delivery evaluation; no match winner predictions."""

import argparse
import json
from pathlib import Path

import numpy as np
from threadpoolctl import threadpool_limits

from component_ability import panel
from cricket import load
from delivery_study import losses
from era_ratings import summary
from study_io import sha256


def evaluate(keys, data):
    counts = np.array([r["n"] for r in keys])
    years = np.repeat([r["year"] for r in keys], counts)
    context = np.column_stack(
        (
            np.eye(6)[data[:, 0].astype(int)],
            np.eye(4)[data[:, 1].astype(int)],
            data[:, 2:6],
        )
    )
    y = data[:, -1].astype(int)
    rows = []
    for year in range(2018, 2027):
        train = np.flatnonzero((years >= year - 6) & (years < year))
        test = np.flatnonzero(years == year)
        batch = [r.copy() for r in keys if r["year"] == year]
        sizes = np.array([r["n"] for r in batch])
        for name, block in (
            ("A", slice(6, 8)),
            ("B", slice(8, 26)),
            ("C", slice(26, 44)),
        ):
            x = np.column_stack((context, data[:, block]))
            loss = losses(x, train, test, y)
            means = np.add.reduceat(loss, sizes.cumsum() - sizes) / sizes
            for row, value in zip(batch, means, strict=True):
                row[name] = value
        rows.extend(batch)
    return rows


def report(rows):
    result = {}
    for a, b in ("BC", "AB", "AC"):
        result[b + "-" + a] = summary([dict(r, base=r[a], recent=r[b]) for r in rows])
        result[b + "-" + a].pop("advance")
    primary = result["C-B"]
    result["advance"] = bool(
        primary["ci95"][1] < 0
        and primary["delta"] < 0
        and max(primary["omit"].values()) < 0
        and result["C-A"]["delta"] < 0
    )
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, default=Path("component-results"))
    out = parser.parse_args().out
    if out.exists():
        raise FileExistsError(out)
    with threadpool_limits(1):
        keys, data, k = panel(load("ipl_json.zip"))
        rows = evaluate(keys, data)
        metrics = report(rows)
    files = (
        "ipl_json.zip",
        "component_ability.py",
        "component_study.py",
        "era_ratings.py",
        "resource_level.py",
        "delivery_study.py",
        "cricket.py",
        "delivery_data.py",
        "over_data.py",
        "venue.py",
        "eras.py",
        "study_io.py",
    )
    out.mkdir(parents=True, exist_ok=False)
    for name, obj in (
        ("matches", rows),
        ("metrics", metrics),
        (
            "strengths",
            {year: [v[0, :4].tolist(), v[1].tolist()] for year, v in k.items()},
        ),
        ("manifest", {p: sha256(p) for p in files}),
    ):
        (out / (name + ".json")).write_text(
            json.dumps(obj, allow_nan=False, indent=2) + "\n"
        )
    print(json.dumps(metrics, indent=2))


if __name__ == "__main__":
    main()
