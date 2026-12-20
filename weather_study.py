"""Retrospective IPL airport-weather proxies, not measured on-field dew."""
import argparse
import csv
import hashlib
import json
import warnings
from pathlib import Path

import numpy as np
from sklearn.exceptions import ConvergenceWarning
from sklearn.feature_extraction import DictVectorizer
from threadpoolctl import threadpool_limits

from architecture_study import losses, probabilities
from progression_data import stream
from progression_fit import _features, MODELS
from sequence_report import summarize
from weather_data import joined
from weather_fetch import ROOT


def styles():
    lookup = {}
    with open("player_meta.csv") as f:
        for r in csv.DictReader(f):
            s = r["bowling_style"].lower()
            spin = any(k in s for k in ("break", "spin", "orthodox", "googly"))
            pace = any(k in s for k in ("fast", "medium"))
            if spin != pace:
                lookup[r["cricsheet_id"]] = "spin" if spin else "pace"
    return lookup


def weather(obs, evening, chase, spin):
    # Center using fixed reference values, not full-sample statistics.
    gap = (10 - obs["spread"]) / 8
    calm = (8 - obs["wind"]) / 6
    return [
        (obs["temp"] - 30) / 6,
        gap,
        calm,
        gap * calm,
        gap * evening,
        gap * chase,
        gap * evening * chase,
        gap * spin,
        gap * spin * chase,
    ]


def features(row, match, lookup):
    f = {k: v for k, v in _features(row).items() if k[0] in MODELS["full"]}
    bowler = next(k.removeprefix("bowler_") for k in row[2] if k.startswith("bowler_"))
    style = lookup.get(bowler, "unknown")
    chase = any(k.startswith("innings_over_2_") for k in row[2])
    evening = match["sunset"] >= -1
    f["T:evening"] = float(evening)
    f["T:offset"] = match["sunset"] / 3
    f["T:late"] = float(evening and chase)
    f["style:" + style] = 1.0
    f["style:chase_spin"] = float(style == "spin" and chase)
    for key in ("obs", "fake"):
        for j, v in enumerate(weather(match[key], evening, chase, style == "spin")):
            group = "fake" if key == "fake" else ("thermal" if j < 2 else "wind")
            f[f"{group}:{j}"] = v
    return f, chase, style


BASE = set(MODELS["full"])
TIME = BASE | {"style", "T"}
DESIGNS = {
    "base": BASE,
    "style": BASE | {"style"},
    "time": TIME,
    "thermal": TIME | {"thermal"},
    "weather": TIME | {"thermal", "wind"},
    "control": TIME | {"fake"},
}


def fit(rows):
    years = np.array([r[1] for r in rows])
    y = np.array([r[5] for r in rows])
    for year in range(2023, 2027):
        tr = np.flatnonzero(years < year)
        te = np.flatnonzero(years == year)
        if not len(te):
            raise ValueError(f"Missing evaluation year {year}")
        vec = DictVectorizer()
        x = vec.fit_transform(rows[i][2] for i in tr)
        xt = vec.transform(rows[i][2] for i in te)
        cols = np.array([k.partition(":")[0] for k in vec.feature_names_])
        preds = {}
        for name, groups in DESIGNS.items():
            mask = np.isin(cols, list(groups))
            a, b = x[:, mask], xt[:, mask]
            p = probabilities("logit", 0.01, a, y[tr], b)
            preds[name] = p
            if name in ("time", "weather", "control"):
                tree = probabilities("trees", 300, a, y[tr], b)
                preds["trees_" + name] = tree
                preds["blend_" + name] = (p + tree) / 2
        yield te, y[te], preds


def evaluate(rows, out):
    records = []
    pairs = [
        "time-base",
        "style-base",
        "time-style",
        "blend_time-trees_time",
        "thermal-time",
        "weather-time",
        "weather-control",
        "blend_time-time",
        "blend_weather-blend_time",
        "blend_weather-blend_control",
        "blend_weather-time",
    ]
    for te, y, preds in fit(rows):
        ids = np.array([rows[i][0] for i in te])
        chase = np.array([rows[i][3] for i in te])
        spin = np.array([rows[i][4] == "spin" for i in te])
        early = np.array(
            [
                any(
                    k.startswith("A:innings_over_2_") and int(k.split("_")[-1]) < 10
                    for k in rows[i][2]
                )
                for i in te
            ]
        )
        year = rows[te[0]][1]
        np.savez_compressed(
            out / f"{year}.npz",
            ids=ids,
            chase=chase,
            spin=spin,
            early=early,
            y=y,
            **preds,
        )
        for scope, mask in (
            ("first", ~chase),
            ("chase", chase),
            ("spin_chase", chase & spin),
            ("early_chase", early),
            ("late_chase", chase & ~early),
        ):
            keys, inv, ns = np.unique(
                ids[mask], return_inverse=True, return_counts=True
            )
            for label, j in (
                ("loss", None),
                ("boundary", 2),
                ("dismissal", 3),
                ("illegal", 4),
            ):
                sums = {}
                for name, p in preds.items():
                    value = (
                        losses(p, y)
                        if j is None
                        else -np.log(
                            np.clip(np.where(y == j, p[:, j], 1 - p[:, j]), 1e-15, 1)
                        )
                    )
                    sums[name] = np.bincount(inv, weights=value[mask])
                for i, mid in enumerate(keys):
                    records.append(
                        dict(
                            id=str(mid),
                            year=year,
                            target=scope + "_" + label,
                            n=int(ns[i]),
                            loss={k: float(v[i]) for k, v in sums.items()},
                        )
                    )
        print(year, len(te), flush=True)
    return records, summarize(records, list(preds), pairs)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, default=ROOT / "benchmark")
    out = parser.parse_args().out
    matches, missing = joined()
    lookup = styles()
    rows = [
        (r[0], r[1], *features(r, matches[r[0]], lookup), r[7])
        for r in stream("ipl_json.zip")
        if r[0] in matches
    ]
    out.mkdir(exist_ok=False)
    with threadpool_limits(1):
        warnings.simplefilter("error", ConvergenceWarning)
        records, metrics = evaluate(rows, out)
    files = [
        Path(x)
        for x in (
            "ipl_json.zip",
            "player_meta.csv",
            "cricket.py",
            "progression_data.py",
            "progression_fit.py",
            "sequence_report.py",
            "architecture_study.py",
            "weather_fetch.py",
            "weather_data.py",
            "weather_study.py",
        )
    ]
    files += sorted(
        p for p in ROOT.iterdir() if p.is_file() and p.suffix in (".csv", ".json")
    )
    hashes = {str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in files}
    for name, obj in (
        ("joined", matches),
        ("missing", missing),
        ("metrics", metrics),
        ("matches", records),
        ("manifest", hashes),
    ):
        (out / (name + ".json")).write_text(
            json.dumps(obj, allow_nan=False, indent=2) + "\n"
        )


if __name__ == "__main__":
    main()
