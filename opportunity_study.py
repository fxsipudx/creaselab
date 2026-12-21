"""Annual evaluation of pre-play starter opportunity shares."""

import argparse
import json
from collections import defaultdict
from itertools import groupby
from pathlib import Path

import numpy as np
from scipy.special import softmax
from threadpoolctl import threadpool_limits

from eras import FILES
from opportunity import LENGTHS, fit, panel
from study_io import sha256


MODELS = ("uniform", "prior", "competitive")


def replay(rows):
    past = defaultdict(list)
    fractions = defaultdict(list)
    for year, group in groupby(rows, lambda r: int(r["date"][:4])):
        batch = list(group)
        if 2018 <= year <= 2026:
            params = {key: fit(v) for key, v in past.items()}
            for r in batch:
                key = r["role"], r["stage"]
                hist = fractions[year >= 2023, key]
                budget = LENGTHS[r["stage"]] * (np.mean(hist) if hist else 1.0)
                c = softmax(np.log(r["prior"]) + r["x"] @ params[key])
                record = {
                    k: v
                    for k, v in r.items()
                    if k not in ("x", "actual", "prior", "weight")
                }
                yield dict(
                    record,
                    actual=r["actual"].astype(int).tolist(),
                    prior=r["prior"].tolist(),
                    competitive=c.tolist(),
                    budget=float(budget),
                )
        for r in batch:
            key = r["role"], r["stage"]
            past[key].append(r)
            if r["full"]:
                fractions[year >= 2023, key].append(r["actual"].sum() / r["n"])


def means(values):
    return dict(zip(MODELS, np.mean(values, axis=0), strict=True))


def report(records):
    matches = defaultdict(list)
    roles = defaultdict(lambda: defaultdict(list))
    counts = defaultdict(list)
    for r in records:
        key = int(r["date"][:4]), r["id"]
        actual = np.array(r["actual"])
        probs = np.array([[1 / 11] * 11, r["prior"], r["competitive"]])
        if r["full"]:
            counts[key].append(np.mean((r["budget"] * probs - actual) ** 2, axis=1))
        if actual.sum():
            loss = -np.log(probs) @ actual / actual.sum()
            matches[key].append(loss)
            roles[r["role"]][key].append(loss)
    values = np.stack([np.mean(matches[k], axis=0) for k in sorted(matches)])
    years = np.array([k[0] for k in sorted(matches)])
    rng = np.random.default_rng(42)
    draws = np.zeros((10000, 2))
    annual = {}
    for year in np.unique(years):
        season = values[years == year]
        annual[int(year)] = means(season)
        indices = rng.integers(len(season), size=(len(draws), len(season)))
        draws += np.diff(season, axis=1)[indices].sum(axis=1)
    intervals = np.quantile(draws / len(matches), [0.025, 0.975], axis=0).T
    delta = np.diff(values, axis=1).mean(axis=0)
    mse = np.mean([np.mean(v, axis=0) for v in counts.values()], axis=0)
    return dict(
        matches=len(matches),
        loss=means(values),
        annual=annual,
        roles={
            label: means([np.mean(v, axis=0) for v in roles[i].values()])
            for i, label in enumerate(("bat", "bowl"))
        },
        era={
            label: means(values[mask])
            for label, mask in (
                ("before2023", years < 2023),
                ("since2023", years >= 2023),
            )
        },
        full_matches=len(counts),
        rmse=dict(zip(MODELS, np.sqrt(mse), strict=True)),
        prior_minus_uniform=dict(delta=delta[0], ci95=intervals[0].tolist()),
        competitive_minus_prior=dict(delta=delta[1], ci95=intervals[1].tolist()),
        passed=bool(delta[1] <= -0.005 and intervals[1, 1] < 0),
    )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, default=Path("opportunity-results"))
    out = parser.parse_args().out
    if out.exists():
        raise FileExistsError(out)
    with threadpool_limits(1):
        records = list(replay(panel()))
        summary = report(records)
    files = [
        *FILES.values(),
        "opportunity.py",
        "opportunity_study.py",
        "cricket.py",
        "eras.py",
        "resource_value.py",
        "over_data.py",
        "study_io.py",
    ]
    manifest = {str(p): sha256(p) for p in files}
    out.mkdir(parents=True, exist_ok=False)
    for name, data in (
        ("predictions", records),
        ("metrics", summary),
        ("manifest", manifest),
    ):
        (out / (name + ".json")).write_text(json.dumps(data, allow_nan=False) + "\n")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
