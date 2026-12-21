"""Project pre-play phase shares onto marginal T20 bowling limits."""

import argparse
import json
from collections import defaultdict
from itertools import groupby
from pathlib import Path

import numpy as np
from threadpoolctl import threadpool_limits

from cricket import load
from eras import FILES
from opportunity import LENGTHS, panel
from opportunity_study import replay
from study_io import sha256

CAP = np.array([18.0, 24.0, 18.0])[:, None]
MODELS = ("prior", "competitive", "projected")


def project(shares, budget):
    """KL dual coordinate ascent. Rows are phases; columns are starters."""
    p = np.asarray(shares, dtype=float)
    b = np.asarray(budget, dtype=float)
    if (
        p.shape != (3, 11)
        or not np.isfinite(p).all()
        or (p <= 0).any()
        or not np.allclose(p.sum(axis=1), 1)
        or b.shape != (3,)
        or not np.isfinite(b).all()
        or (b <= 0).any()
        or (b > LENGTHS).any()
    ):
        raise ValueError("Need positive starter shares and full-phase budgets")
    return bounded_counts(p * b[:, None], b, np.full(11, 24.0), CAP)


def bounded_counts(raw, b, limits, caps):
    """Project the positive-quota columns of the remaining phase matrix."""
    quota = np.ones(len(limits))
    phase_cap = np.ones_like(raw)
    # Recompute each multiplier without its own previous value. Simple
    # clipping would not let a previously binding constraint become slack.
    for _ in range(10000):
        scale = b / (raw * quota * phase_cap).sum(axis=1)
        scaled = raw * scale[:, None]
        quota = np.minimum(1.0, limits / (scaled * phase_cap).sum(axis=0))
        phase_cap = np.minimum(1.0, caps / (scaled * quota))
        counts = scaled * quota * phase_cap
        if (
            np.max(abs(counts.sum(axis=1) - b)) < 1e-10
            and np.max(abs((counts.sum(axis=0) - limits)[quota < 1]), initial=0.0)
            < 1e-10
            and (counts.sum(axis=0) <= limits + 1e-10).all()
        ):
            return counts
    raise RuntimeError("KL projection did not converge")


class ChaseBudget:
    def __init__(self):
        self.pending = []
        self.totals = defaultdict(lambda: np.zeros((2, 3)))

    def before(self, day):
        while self.pending and self.pending[0][0] < day:
            _, era, counts = self.pending.pop(0)
            self.totals[era] += counts
        starters, played = self.totals[day >= "2023"]
        fraction = np.divide(starters, played, out=np.ones(3), where=played > 0)
        return LENGTHS * fraction

    def queue(self, end, rows):
        counts = np.zeros((2, 3))
        for r in rows:
            if r["inn"] == 1 and r["role"] == 1:
                counts[:, r["stage"]] = sum(r["actual"]), r["n"]
        self.pending.append((end, end >= "2023", counts))
        self.pending.sort(key=lambda item: item[0])


def forecasts(saved):
    ends = {mid: m["info"]["dates"][-1] for mid, m in load("ipl_json.zip")}
    clock = ChaseBudget()

    def training_rows():
        for mid, group in groupby(panel(include_unreached=True), lambda r: r["id"]):
            rows = list(group)
            if rows[0]["date"] < "2018":
                clock.queue(ends[mid], rows)
            yield from rows

    records = []
    checked = 0
    for mid, group in groupby(replay(training_rows()), lambda r: r["id"]):
        rows = list(group)
        day = rows[0]["date"]
        if day[:4] != ends[mid][:4]:
            raise ValueError("Cross-year fixture")
        chase = clock.before(day)
        for r in rows:
            if r["n"]:
                if r != saved[checked]:
                    raise ValueError(f"Original B/C replay mismatch: {mid}")
                checked += 1
        for inn in (0, 1):
            bowling = [r for r in rows if r["role"] == 1 and r["inn"] == inn]
            if [r["stage"] for r in bowling] != [0, 1, 2]:
                raise ValueError("Missing pre-play phase")
            budget = chase if inn else np.array([r["budget"] for r in bowling])
            counts = project([r["competitive"] for r in bowling], budget)
            for r, n, allocation in zip(bowling, budget, counts, strict=True):
                records.append(
                    dict(r, budget=float(n), projected=(allocation / n).tolist())
                )
        clock.queue(ends[mid], rows)
    if checked != len(saved):
        raise ValueError("Missing B/C observations")
    return records


def summarize(group, rmse=False):
    x = np.array([np.mean(group[k], axis=0) for k in sorted(group)])
    years = np.array([int(k[0]) for k in sorted(group)])
    rng = np.random.default_rng(42)
    draws = np.zeros(10000)
    annual = {}
    for year in sorted(set(years.tolist())):
        fold = x[years == year]
        diff = fold[:, 2] - fold[:, 1]
        draws += rng.choice(diff, (len(draws), len(fold))).sum(axis=1)
        annual[year] = float(diff.mean())

    def scores(values):
        v = values.mean(axis=0)
        return dict(zip(MODELS, np.sqrt(v) if rmse else v, strict=True))

    return dict(
        matches=len(x),
        all=scores(x),
        without_2026=scores(x[years != 2026]),
        delta_metric="MSE" if rmse else "log loss",
        annual_D_C=annual,
        delta_D_C=float((x[:, 2] - x[:, 1]).mean()),
        ci95=np.quantile(draws / len(x), [0.025, 0.975]).tolist(),
    )


def evaluate(records):
    loss, errors = defaultdict(list), defaultdict(list)
    by_innings = defaultdict(lambda: defaultdict(list))
    innings = 0
    changed = 0
    for _, group in groupby(records, lambda r: (r["id"], r["inn"])):
        rows = list(group)
        d = np.array([np.array(r["projected"]) * r["budget"] for r in rows])
        if (
            not np.isfinite(d).all()
            or d.min() <= 0
            or (d > CAP + 1e-7).any()
            or d.sum(axis=0).max() > 24 + 1e-7
            or not np.allclose(
                d.sum(axis=1), [r["budget"] for r in rows], atol=1e-7, rtol=0
            )
        ):
            raise ValueError("Invalid projected allocation")
        innings += 1
        changed += int(
            any(
                np.max(abs(np.subtract(r["competitive"], r["projected"]))) > 1e-8
                for r in rows
            )
        )
        for r in rows:
            key = (r["date"][:4], r["id"])
            p = np.array([r[k] for k in MODELS])
            actual = np.array(r["actual"])
            if actual.sum():
                ce = -np.log(p) @ actual / actual.sum()
                loss[key].append(ce)
                by_innings[r["inn"]][key].append(ce)
            if r["full"]:
                errors[key].append(np.mean((r["budget"] * p - actual) ** 2, axis=1))
    share = summarize(loss)
    counts = summarize(errors, True)

    def beats(result, subset, strict):
        b, c, d = result[subset].values()
        return bool(d < min(b, c) if strict else d <= min(b, c))

    gates = dict(
        caps=True,
        rmse=beats(counts, "all", True),
        share=beats(share, "all", False),
        without_2026=beats(counts, "without_2026", True)
        and beats(share, "without_2026", False),
    )
    return dict(
        innings=innings,
        changed=changed,
        gates=gates,
        share=share,
        counts=counts,
        innings_loss=[summarize(by_innings[i])["all"] for i in (0, 1)],
    )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, default=Path("projection-results"))
    parser.add_argument(
        "--saved", type=Path, default=Path("opportunity-results/predictions.json")
    )
    args = parser.parse_args()
    if args.out.exists():
        raise FileExistsError(args.out)
    with threadpool_limits(1):
        records = forecasts(json.loads(args.saved.read_text()))
        report = evaluate(records)
    files = [
        *FILES.values(),
        args.saved,
        "bowling_projection.py",
        "opportunity.py",
        "opportunity_study.py",
        "eras.py",
        "cricket.py",
        "resource_value.py",
        "over_data.py",
        "study_io.py",
    ]
    manifest = {str(p): sha256(p) for p in files}
    args.out.mkdir(parents=True, exist_ok=False)
    for name, obj in (
        ("predictions", records),
        ("metrics", report),
        ("manifest", manifest),
    ):
        (args.out / (name + ".json")).write_text(
            json.dumps(obj, allow_nan=False) + "\n"
        )
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
