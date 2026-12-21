"""One development replay: rescale v1 resources to pre-day rolling par."""

import argparse
import json
from collections import defaultdict, deque
from itertools import groupby
from pathlib import Path

import numpy as np
from threadpoolctl import threadpool_limits

import scoreboard
from cricket import load
from resource_value import Resource, transitions
from score_curve import total
from study_io import sha256


def levels(matches):
    recent = deque(maxlen=100)
    pending = []
    through = None
    for day, group in groupby(matches, lambda item: item[1]["info"]["dates"][0]):
        # Stable sort preserves archive order for matches finishing together.
        pending.sort(key=lambda row: row[0])
        while pending and pending[0][0] < day:
            through, score = pending.pop(0)
            recent.append(score)
        par = sum(recent) / len(recent) if recent else 160.0
        for mid, m in group:
            yield mid, (par, through)
            outcome = m["info"]["outcome"]
            decided = any(outcome.get(k) for k in ("winner", "eliminator", "bowl_out"))
            if not decided or outcome.get("method") or len(m["innings"]) < 2:
                continue
            target = m["innings"][1].get("target", {})
            if target.get("overs") == 20:
                pending.append((m["info"]["dates"][-1], target["runs"] - 1))


def resources(matches):
    resource = Resource()
    tables, totals = {}, {}
    for mid, m in matches:
        year = int(m["info"]["dates"][0][:4])
        if year not in tables:
            tables[year] = resource.table()
        rows = transitions(m)
        if rows:
            resource.update(rows)
            totals[mid] = total(m["innings"][0])
    return tables, totals


def rmse(records):
    errors = defaultdict(list)
    for row in records:
        errors[row["id"]].append(
            [(row[k] - row["actual"]) ** 2 for k in ("base", "scaled")]
        )
    a, b = np.sqrt(np.mean([np.mean(v, axis=0) for v in errors.values()], axis=0))
    return dict(matches=len(errors), states=len(records), base=a, scaled=b)


def run(matches, saved):
    base, history, _, _ = scoreboard.replay(matches)
    if base != saved:
        raise ValueError("Frozen replay mismatch")
    pars = dict(levels(matches))
    tables, totals = resources(matches)
    train, predictions, remaining = [], [], []
    for year, group in groupby(history, lambda r: r["year"]):
        table = tables[year]
        batch = []
        for row in group:
            mid, state = row["id"], row["state"]
            par, par_through = pars[mid]
            if not np.array_equal(row["x"], scoreboard.design(state, table)):
                raise ValueError("Resource table does not reproduce v1")
            scaled = table * (par / table[120, 0])
            x = scoreboard.design(state, scaled)
            batch.append(dict(row, x=x, par=par, par_through=par_through))
            if year >= 2018 and mid in totals and state["point"].startswith("first"):
                remaining.append(
                    dict(
                        id=mid,
                        year=year,
                        point=state["point"],
                        actual=totals[mid] - state["score"],
                        base=row["x"][3],
                        scaled=x[3],
                    )
                )
        if year >= 2018:
            fit = scoreboard.model(train)
            probs = fit.predict_proba(np.stack([r["x"] for r in batch]))[:, 1]
            for r, p in zip(batch, probs, strict=True):
                record = {k: v for k, v in r.items() if k != "x"}
                predictions.append(dict(record, p=float(p)))
        train.extend(batch)
    report = dict(
        base=scoreboard.scores(base),
        scaled=scoreboard.scores(predictions),
        paired=scoreboard.compare(base, predictions),
        remaining=rmse(remaining),
    )
    return predictions, remaining, report


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, default=Path("resource-level-results"))
    out = parser.parse_args().out
    archive = Path("ipl_json.zip")
    saved = Path("scoreboard-results/ipl/predictions.json")
    if out.exists():
        raise FileExistsError(out)
    with threadpool_limits(1):
        pred, runs, report = run(load(archive), json.loads(saved.read_text()))
    files = [
        archive,
        saved,
        "resource_level.py",
        "scoreboard.py",
        "resource_value.py",
        "cricket.py",
        "score_curve.py",
        "study_io.py",
    ]
    manifest = {str(f): sha256(f) for f in files}
    out.mkdir(parents=True, exist_ok=False)
    for name, data in (
        ("predictions", pred),
        ("remaining", runs),
        ("metrics", report),
        ("manifest", manifest),
    ):
        (out / (name + ".json")).write_text(json.dumps(data, allow_nan=False) + "\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
