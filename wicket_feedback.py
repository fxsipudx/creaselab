"""One matched first-innings test of time-aware wicket feedback."""

import argparse
import json
from collections import defaultdict
from itertools import groupby
from pathlib import Path

import numpy as np
from threadpoolctl import threadpool_limits

import cricket
from contribution import ENDS
from contribution_study import run
from opportunity import LENGTHS
from over_data import phase
from resource_value import Resource, transitions
from study_io import sha256


def annual(matches):
    """Mirror the frozen Resource smoothing without changing the scoring engine."""
    resource = Resource()
    result = {}
    for year, group in groupby(
        matches, lambda item: int(item[1]["info"]["dates"][0][:4])
    ):
        if year >= 2018:
            counts = resource.counts
            pooled = counts.sum(axis=1, keepdims=True)
            n = pooled.sum(axis=(2, 3), keepdims=True)
            if (n == 0).any():
                raise ValueError("Missing prior over history")
            p = (counts + 150 * (pooled / n)) / (
                counts.sum(axis=(2, 3), keepdims=True) + 150
            )
            result[year] = resource.table(), p
        for _, m in group:
            if int(m["info"]["dates"][-1][:4]) != year:
                raise ValueError("Cross-year completion")
            resource.update(transitions(m))
    return result


def adjustments(table, probabilities, at, lost, changes):
    """Run-only and feedback deltas; b counts legal balls still available."""
    remaining = np.clip(ENDS - at, 0, LENGTHS)
    if np.any(changes[remaining == 0]):
        raise ValueError("Contribution from a completed phase")
    rates = changes / np.maximum(remaining[:, None], 1)
    control = np.zeros(11)
    feedback = np.zeros(11)
    clipped = 0
    for b in range(1, 121 - at):
        dr, dh = rates[phase((120 - b) // 6)]
        p = probabilities[(b - 1) // 6]
        # Descending wickets: w+1 holds the current b (illegal wicket),
        # while the legal wicket needs the previous b.
        next_c = next_f = 0.0
        for w in range(9, lost - 1, -1):
            p00, p01, p10, p11 = p[w].flat
            legal = p10 + p11
            shift = legal * dh
            t = min(p10, max(-p11, shift))
            clipped += int(t != shift)
            cost = table[b - 1, w] - table[b - 1, w + 1]
            old_c, old_f = control[w], feedback[w]
            control[w] = (
                legal * dr + p10 * old_c + p11 * next_c + p01 * control[w + 1]
            ) / (1 - p00)
            feedback[w] = (
                legal * dr
                - t * cost
                + (p10 - t) * old_f
                + (p11 + t) * next_f
                + p01 * feedback[w + 1]
            ) / (1 - p00)
            next_c, next_f = old_c, old_f
    return control[lost], feedback[lost], clipped


def replay(matches, saved):
    tables = annual(matches)
    rows = run(matches, by_phase=True)
    for row, old in zip(rows, saved, strict=True):
        changes = np.array(row.pop("phase_effects"))
        if row != old or not np.allclose(
            changes.sum(axis=0), np.sum(row["effects"], axis=0), rtol=0, atol=1e-10
        ):
            raise ValueError(f"Direct replay mismatch at {row['id']}/{row['at']}")
        value, p = tables[row["year"]]
        table = value * (row["par"] / value[120, 0])
        base = row["base"][0]
        if table[120 - row["at"], row["lost"]] != base:
            raise ValueError("Resource mismatch")
        c, f, clipped = adjustments(table, p, row["at"], row["lost"], changes)
        row.update(
            control=max(0.0, base + c),
            feedback=max(0.0, base + f),
            clipped=clipped,
            phase_effects=changes.tolist(),
        )
    return rows


MODELS = ("scoreboard", "direct", "control", "feedback")


def summary(rows):
    groups = defaultdict(list)
    for r in rows:
        pred = np.array([r["base"][0], r["bridge"][0], r["control"], r["feedback"]])
        delta = pred - pred[0]
        groups[r["year"], r["id"]].append(
            [(pred - r["actual"][0]) ** 2, delta, delta**2]
        )
    keys = sorted(groups)
    years = np.array([y for y, _ in keys])
    values = np.stack([np.mean(groups[k], axis=0) for k in keys])
    mse = values[:, 0]
    sd = np.sqrt(
        np.maximum(0, values[:, 2].mean(axis=0) - values[:, 1].mean(axis=0) ** 2)
    )
    diff = mse[:, 3, None] - mse[:, [0, 2]]
    draws = np.zeros((10000, 2))
    rng = np.random.default_rng(42)
    annual_delta = {}
    for year in np.unique(years):
        group = diff[years == year]
        annual_delta[int(year)] = group.mean(axis=0).tolist()
        draws += group[rng.integers(len(group), size=(len(draws), len(group)))].sum(
            axis=1
        )
    ci = np.quantile(draws / len(keys), [0.025, 0.975], axis=0).T
    return dict(
        matches=len(keys),
        states=len(rows),
        clipped_cells=sum(r["clipped"] for r in rows),
        rmse=dict(zip(MODELS, np.sqrt(mse.mean(axis=0)), strict=True)),
        adjustment_sd=dict(zip(MODELS, sd, strict=True)),
        annual_delta=annual_delta,
        delta_mse=diff.mean(axis=0).tolist(),
        ci95=ci.tolist(),
        without_2026=diff[years < 2026].mean(axis=0).tolist(),
    )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, default=Path("feedback-results"))
    out = parser.parse_args().out
    if out.exists():
        raise FileExistsError(out)
    saved = Path("contribution-results/predictions.json")
    with threadpool_limits(1):
        rows = replay(cricket.load("ipl_json.zip"), json.loads(saved.read_text()))
    all_scores = summary(rows)
    score, control = all_scores["delta_mse"]
    report = dict(
        all=all_scores,
        passed=score < 0
        and all_scores["ci95"][0][1] < 0
        and all_scores["without_2026"][0] < 0
        and control < 0,
    )
    for at in (0, 36, 60, 90):
        report[str(at)] = summary([r for r in rows if r["at"] == at])
    files = [
        *json.loads(saved.with_name("manifest.json").read_text()),
        str(saved),
        "wicket_feedback.py",
    ]
    out.mkdir(parents=True, exist_ok=False)
    for name, obj in (
        ("predictions", rows),
        ("metrics", report),
        ("manifest", {f: sha256(f) for f in files}),
    ):
        (out / (name + ".json")).write_text(json.dumps(obj, allow_nan=False) + "\n")
    print(json.dumps(all_scores, indent=2))
    print("Passed:", report["passed"])


if __name__ == "__main__":
    main()
