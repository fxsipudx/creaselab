"""Fixed-center empirical distributions from strictly earlier IPL residuals."""

import argparse
import json
from collections import defaultdict
from pathlib import Path

import numpy as np
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from threadpoolctl import threadpool_limits

import cricket
from contribution_study import run
from study_io import sha256


LEVELS = (50, 80, 90)
MODELS = ("state", "player")


def atoms(residuals, center, scale):
    z = np.sort(residuals)
    if z.std() == 0:
        raise ValueError("No historical residual spread")
    samples = np.maximum(0, center + scale * (z - z.mean()) / z.std())
    if center == 0:
        return np.zeros_like(samples)
    return samples * (center / samples.mean())


def score(samples, actual):
    """Empirical CRPS using ordered atoms instead of an n by n distance matrix."""
    n = len(samples)
    half_distance = samples @ (2 * np.arange(n) + 1 - n) / n**2
    crps = np.abs(samples - actual).mean() - half_distance
    intervals = {}
    for level in LEVELS:
        # Integer ceiling of n*q for the empirical inverse CDF.
        lo, hi = [samples[(n * q + 199) // 200 - 1] for q in (100 - level, 100 + level)]
        intervals[str(level)] = [lo, hi]
    return dict(crps=crps, sd=samples.std(), intervals=intervals)


def predictors(r):
    return [
        r["par"],
        r["score"],
        r["lost"],
        *r["base"],
        sum(r["variance_excess"]),
        sum(v[1] for v in r["effects"]),
    ]


def replay(rows):
    for at in (0, 36, 60, 90):
        panel = [r for r in rows if r["at"] == at]
        if not panel:
            continue
        years = np.array([r["year"] for r in panel])
        residuals = np.array([r["actual"][0] - r["base"][0] for r in panel])
        x = np.array([predictors(r) for r in panel])
        for year in sorted(set(years.tolist()) - {2018}):
            past = years < year
            test = np.flatnonzero(years == year)
            errors = residuals[past]
            scales = {}
            for name, width in zip(MODELS, (5, 7), strict=True):
                model = make_pipeline(StandardScaler(), Ridge(alpha=1500.0))
                model.fit(x[past, :width], errors**2)
                scales[name] = np.sqrt(np.maximum(1.0, model.predict(x[test, :width])))
            for j, i in enumerate(test):
                r = panel[i]
                row = dict(
                    id=r["id"],
                    year=year,
                    at=at,
                    mean=r["base"][0],
                    actual=r["actual"][0],
                    variance_excess=x[i, 5],
                    wicket_shift=x[i, 6],
                    training_n=len(errors),
                )
                for name in MODELS:
                    samples = atoms(errors, row["mean"], scales[name][j])
                    if not np.isclose(samples.mean(), row["mean"], rtol=0, atol=1e-10):
                        raise ValueError("Forecast mean changed")
                    row[name] = score(samples, row["actual"])
                yield row


def summarize(rows):
    grouped = defaultdict(list)
    for r in rows:
        values = []
        for name in MODELS:
            v = r[name]
            stats = [v["crps"], v["sd"]]
            for level in LEVELS:
                lo, hi = v["intervals"][str(level)]
                stats.extend([r["actual"] < lo, r["actual"] > hi, hi - lo])
            values.append(stats)
        grouped[r["year"], r["id"]].append(values)
    keys = sorted(grouped)
    x = np.stack([np.mean(grouped[k], axis=0) for k in keys])
    years = np.array([k[0] for k in keys])
    delta = x[:, 1, 0] - x[:, 0, 0]
    draws = np.zeros(10000)
    rng = np.random.default_rng(42)
    annual = {}
    for yr in sorted(set(years.tolist())):
        group = delta[years == yr]
        annual[yr] = group.mean()
        draws += rng.choice(group, (len(draws), len(group))).sum(axis=1)
    ci = np.quantile(draws / len(x), [0.025, 0.975]).tolist()
    result = dict(
        matches=len(x),
        states=len(rows),
        delta=delta.mean(),
        ci95=ci,
        annual=annual,
        without_2026=delta[years < 2026].mean(),
        lower=int((delta < 0).sum()),
    )
    for name, v in zip(MODELS, x.mean(axis=0), strict=True):
        intervals = {}
        for level, (below, above, width) in zip(
            LEVELS, v[2:].reshape(-1, 3), strict=True
        ):
            intervals[level] = dict(
                coverage=1 - below - above, below=below, above=above, width=width
            )
        result[name] = dict(
            crps=v[0],
            sd=v[1],
            intervals=intervals,
            calibration_error=np.mean(
                [abs(t["coverage"] - k / 100) for k, t in intervals.items()]
            ),
        )
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, default=Path("dispersion-results"))
    args = parser.parse_args()
    if args.out.exists():
        raise FileExistsError(args.out)
    source = Path("contribution-results/predictions.json")
    with threadpool_limits(1):
        rows = run(cricket.load("ipl_json.zip"), dispersion=True)
        for r, original in zip(rows, json.loads(source.read_text()), strict=True):
            if {k: v for k, v in r.items() if k != "variance_excess"} != original:
                raise ValueError("Contribution replay changed")
        predictions = list(replay(rows))
    overall = summarize(predictions)
    report = {
        "all": overall,
        "passed": bool(
            overall["delta"] < 0
            and overall["ci95"][1] < 0
            and overall["without_2026"] < 0
            and overall["player"]["calibration_error"]
            < overall["state"]["calibration_error"]
        ),
    }
    for at in (0, 36, 60, 90):
        report[str(at)] = summarize([r for r in predictions if r["at"] == at])
    files = [
        *json.loads(source.with_name("manifest.json").read_text()),
        str(source),
        "dispersion_study.py",
    ]
    args.out.mkdir(parents=True, exist_ok=False)
    for name, obj in (
        ("predictions", predictions),
        ("metrics", report),
        ("manifest", {f: sha256(f) for f in files}),
    ):
        (args.out / (name + ".json")).write_text(
            json.dumps(obj, allow_nan=False) + "\n"
        )
    print(json.dumps(overall, indent=2))
    print("Passed:", report["passed"])


if __name__ == "__main__":
    main()
