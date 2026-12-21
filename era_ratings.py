"""Matched IPL delivery replay: change the rating context clock only."""

import argparse
import json
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path

import numpy as np
from threadpoolctl import threadpool_limits

import cricket
from delivery_data import RECODE
from delivery_study import losses
from eras import outcome
from resource_value import transitions
from study_io import sha256


def decay_context(ratings, end):
    elapsed = (
        (date.fromisoformat(end) - date.fromisoformat(ratings.through)).days
        if ratings.through
        else 0
    )
    if elapsed < 0:
        raise ValueError("Out-of-order rating update")
    if elapsed:
        weight = 0.5 ** (elapsed / 730)
        for cell in ratings.context.values():
            cell *= weight


def first_errors(ratings, match, fixture):
    """Shadow the first-innings context only; never mutate the rating engine."""
    cells = defaultdict(
        lambda: np.zeros(2), {k: v.copy() for k, v in ratings.context.items()}
    )
    lost = 0
    for inn, over, ball in cricket.balls(match):
        if inn:
            break
        phase = 0 if over < 6 else 1 if over < 15 else 2
        base = cells[phase]
        mean = (base[0] + 100) / (base[1] + 100)
        group = [
            cells[phase, 0, lost // 3],
            cells[phase, fixture["venue"]],
            cells[phase, fixture["date"][:4]],
        ]
        expected = sum((s + 150 * mean) / (n + 150) for s, n in group) / 3
        outs = [
            w["kind"] for w in ball.get("wickets", []) if w["kind"] != "retired hurt"
        ]
        credit = any(
            k not in ("run out", "retired out", "obstructing the field") for k in outs
        )
        value = ball["runs"]["total"] - 5 * credit
        yield value - expected
        for cell in [base, *group]:
            cell += (value, 1)
        lost += len(outs)


def features(match, engines):
    info = match["info"]
    day = info["dates"][0]
    if any(r.through >= day for r in engines):
        raise ValueError("Forecast cutoff crossed")
    stamp = date.fromisoformat(day).toordinal()
    people = info["registry"]["people"]
    faced, lost = Counter(), Counter()
    cache = {}
    for inn, over, ball in cricket.balls(match):
        phase = 0 if over < 6 else 1 if over < 15 else 2
        bat, bowl = people[ball["batter"]], people[ball["bowler"]]
        for role, player in enumerate((bat, bowl)):
            key = role, player, phase
            if key not in cache:
                a, b = (r.stats(player, stamp)[role, phase] for r in engines)
                if a[0] != b[0]:
                    raise ValueError("Mismatched exposure")
                cache[key] = (np.log1p(a[0]), a[1] / (100 + a[0]), b[1] / (100 + b[0]))
        nb, ab, bb = cache[0, bat, phase]
        nw, aw, bw = cache[1, bowl, phase]
        yield (
            2 * phase + inn,
            min(3, lost[inn] // 3),
            np.log1p(faced[inn, bat]),
            nb,
            nw,
            ab,
            aw,
            bb,
            bw,
            RECODE[outcome(ball)],
        )
        faced[inn, bat] += int("wides" not in ball.get("extras", {}))
        lost[inn] += sum(
            w["kind"] not in ("retired hurt", "retired not out")
            for w in ball.get("wickets", [])
        )


def panel(matches):
    engines = cricket.Ratings(), cricket.Ratings()
    # Stable completion ordering reproduces cricket.replay, including ties.
    completed = iter(sorted(matches, key=lambda t: t[1]["info"]["dates"][-1]))
    pending = next(completed, None)
    totals = defaultdict(lambda: np.zeros(3))

    def update(old):
        fixture = cricket.fixture(old)
        year = int(fixture["date"][:4])
        decay_context(engines[1], old["info"]["dates"][-1])
        if year >= 2018 and transitions(old):
            a, b = (list(first_errors(r, old, fixture)) for r in engines)
            totals[year] += len(a), sum(a), sum(b)
        for r in engines:
            r.update(old, fixture, None)

    batches, keys = [], []
    for mid, match in matches:
        day, end = match["info"]["dates"][0], match["info"]["dates"][-1]
        if day[:4] != end[:4] or day > end:
            raise ValueError("Invalid annual cutoff")
        while pending and pending[1]["info"]["dates"][-1] < day:
            update(pending[1])
            pending = next(completed, None)
        year = int(day[:4])
        batch = list(features(match, engines))
        if batch:
            keys.append((year, mid, len(batch), engines[0].through))
            batches.append(np.asarray(batch))
    while pending:
        update(pending[1])
        pending = next(completed, None)
    errors = {
        year: dict(n=int(n), base=a / n, recent=b / n)
        for year, (n, a, b) in totals.items()
    }
    return keys, np.vstack(batches), errors


def evaluate(keys, data):
    counts = np.array([k[2] for k in keys])
    offsets = counts.cumsum() - counts
    years = np.repeat([k[0] for k in keys], counts)
    context = np.column_stack(
        (
            np.eye(6)[data[:, 0].astype(int)],
            np.eye(4)[data[:, 1].astype(int)],
            data[:, 2:5],
        )
    )
    y = data[:, -1].astype(int)
    records = []
    for year in range(2018, 2027):
        train = np.flatnonzero((years >= year - 6) & (years < year))
        test = np.flatnonzero(years == year)
        indexes = [i for i, k in enumerate(keys) if k[0] == year]
        starts = offsets[indexes] - test[0]
        values = {}
        for name, col in (("base", 5), ("recent", 7)):
            x = np.column_stack((context, data[:, col : col + 2]))
            loss = losses(x, train, test, y)
            values[name] = np.add.reduceat(loss, starts) / counts[indexes]
        for j, i in enumerate(indexes):
            _, mid, n, through = keys[i]
            records.append(
                dict(
                    id=mid,
                    year=year,
                    n=n,
                    through=through,
                    base=values["base"][j],
                    recent=values["recent"][j],
                )
            )
    return records


def summary(rows):
    diff = np.array([r["recent"] - r["base"] for r in rows])
    years = np.array([r["year"] for r in rows])
    rng = np.random.default_rng(42)
    draws = np.zeros(10000)
    annual, omitted = {}, {}
    for year in sorted(set(years.tolist())):
        group = diff[years == year]
        annual[year] = group.mean()
        omitted[year] = diff[years != year].mean()
        draws += rng.choice(group, (len(draws), len(group))).sum(axis=1)
    ci = np.quantile(draws / len(diff), [0.025, 0.975]).tolist()
    return dict(
        matches=len(rows),
        attempts=sum(r["n"] for r in rows),
        base=np.mean([r["base"] for r in rows]),
        recent=np.mean([r["recent"] for r in rows]),
        delta=diff.mean(),
        ci95=ci,
        annual=annual,
        omit=omitted,
        advance=bool(ci[1] < 0 and max(omitted.values()) < 0),
    )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, default=Path("era-ratings-results"))
    out = parser.parse_args().out
    if out.exists():
        raise FileExistsError(out)
    matches = cricket.load("ipl_json.zip")
    with threadpool_limits(1):
        keys, data, errors = panel(matches)
        rows = evaluate(keys, data)
        report = summary(rows)
        report["context_error"] = errors
    files = (
        "ipl_json.zip",
        "era_ratings.py",
        "cricket.py",
        "delivery_data.py",
        "delivery_study.py",
        "eras.py",
        "resource_value.py",
        "study_io.py",
    )
    out.mkdir(parents=True, exist_ok=False)
    for name, obj in (
        ("matches", rows),
        ("metrics", report),
        ("manifest", {p: sha256(p) for p in files}),
    ):
        (out / (name + ".json")).write_text(
            json.dumps(obj, allow_nan=False, indent=2) + "\n"
        )
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
