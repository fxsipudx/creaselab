"""One regularized scoreboard fit per legal-ball count, separate break anchor."""

import csv
import json
from collections import defaultdict, deque
from itertools import groupby
from pathlib import Path

import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import log_loss
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from threadpoolctl import threadpool_limits

import scoreboard
from cricket import load
from metrics import _calibration
from resource_value import Resource, transitions


def states(match):
    """State immediately after each legal ball, independent of revised targets."""
    target = None
    for i, inn in enumerate(match["innings"]):
        if i > 1 or inn.get("super_over"):
            break
        legal = lost = 0
        score = inn.get("penalty_runs", {}).get("pre", 0)
        for over in inn["overs"]:
            for ball in over["deliveries"]:
                score += ball["runs"]["total"]
                lost += sum(
                    w["kind"] not in ("retired hurt", "retired not out")
                    for w in ball.get("wickets", [])
                )
                if {"wides", "noballs"}.intersection(ball.get("extras", {})):
                    continue
                legal += 1
                if legal >= 120 or i and (score >= target or lost >= 10):
                    continue
                yield i, legal, score, lost, target
        if not i:
            target = score + inn.get("penalty_runs", {}).get("post", 0) + 1
            if legal >= 120 or lost >= 10 or len(match["innings"]) > 1:
                yield 1, 0, 0, 0, target


def features(state, par, table):
    i, n, score, lost, target = state
    if i == 1 and n == 0:
        return [target - 1 - par]
    remaining = table[120 - n, lost]
    if i == 0:
        return [score - par * n / 120, lost, remaining]
    return [target - score, lost, remaining, target - 1 - par]


def history(matches, cutoff, checkpoints_only=False):
    """Annual fits use only earlier years. Par may update after a completed day."""
    resource = Resource()
    rows = defaultdict(list)
    recent = deque(maxlen=100)
    pending = []
    through = None
    table = resource.table()
    last_year = None
    for mid, m in matches:
        info = m["info"]
        day, end = info["dates"][0], info["dates"][-1]
        if day >= cutoff:
            break
        if end >= cutoff:
            continue
        if day[:4] != end[:4]:
            raise ValueError("Cross-year match requires delayed release")
        if day[:4] != last_year:
            table = resource.table()
            last_year = day[:4]
        for finished, total in sorted(pending, key=lambda x: x[0]):
            if finished < day:
                recent.append(total)
        pending = [p for p in pending if p[0] >= day]
        through = max(through or "", end)
        o = info["outcome"]
        winner = o.get("winner") or o.get("eliminator") or o.get("bowl_out")
        if not winner or len(m["innings"]) < 1:
            continue
        y = int(winner == m["innings"][0]["team"])
        target = m["innings"][1].get("target", {}) if len(m["innings"]) > 1 else {}
        standard = not o.get("method") and target.get("overs") == 20
        par = sum(recent) / len(recent) if recent else 160.0
        if day[:4] < cutoff[:4]:
            for state in states(m):
                i, n = state[:2]
                if checkpoints_only and n not in (0, 36, 60, 90):
                    continue
                if not n and not standard:
                    continue
                rows[i, n].append((features(state, par, table), y))
            resource.update(transitions(m))
        if standard:
            pending.append((end, target["runs"] - 1))
    for _, total in sorted(pending, key=lambda x: x[0]):
        recent.append(total)
    return (
        rows,
        resource.table(),
        sum(recent) / len(recent) if recent else 160.0,
        through,
    )


def fit(rows, key):
    x, y = zip(*rows[key])
    if len(set(y)) < 2:
        raise ValueError(f"Insufficient training outcomes at {key}")
    c = 0.05 if key == (1, 0) else 0.025
    return make_pipeline(StandardScaler(), LogisticRegression(C=c, max_iter=2000)).fit(
        x, y
    )


def as_state(s):
    point = s["point"]
    return (
        int(not point.startswith("first")),
        0 if point == "break" else int(point[5:]) * 6,
        s["score"],
        s["wickets"],
        s["target"],
    )


def evaluate(matches, a):
    b = []
    # Daily par has a strict end-date cutoff even for double headers.
    totals = []
    dates = {}
    for mid, m in matches:
        info = m["info"]
        dates[mid] = info["dates"][0]
        o = info["outcome"]
        if (
            len(m["innings"]) > 1
            and not o.get("method")
            and (o.get("winner") or o.get("eliminator"))
        ):
            target = m["innings"][1].get("target", {})
            if target.get("overs") == 20:
                totals.append((info["dates"][-1], target["runs"] - 1))
    totals.sort(key=lambda x: x[0])
    for year, batch in groupby(a, key=lambda r: r["year"]):
        rows, table, _, _ = history(matches, f"{year}-01-01", True)
        models = {k: fit(rows, k) for k in rows}
        for r in batch:
            previous = [v for end, v in totals if end < dates[r["id"]]][-100:]
            par = sum(previous) / len(previous) if previous else 160.0
            state = as_state(r["state"])
            p = models[state[:2]].predict_proba([features(state, par, table)])[0, 1]
            b.append(dict(r, p=float(p)))
    return b


def diagnostics(rows, eligible):
    def data(point):
        return np.array(
            [
                (r["y"], r["p"])
                for r in rows
                if r["state"]["point"] == point
                and r["y"] is not None
                and (point != "break" or r["id"] in eligible)
            ]
        ).T

    y, p = data("first6")
    slope = _calibration(y, p)["slope"]
    y, p = data("break")
    return dict(
        loss=scoreboard.scores(rows)["log_loss"],
        early_slope=slope,
        break_loss=log_loss(y, p),
        break_n=len(y),
    )


if __name__ == "__main__":
    with open("evidence/winners.csv") as f:
        eligible = {
            r["id"]
            for r in csv.DictReader(f)
            if r["date"] < "2026" and r["break_simple"]
        }
    matches = load("ipl_json.zip")
    with threadpool_limits(1):
        a = scoreboard.replay(matches)[0]
        b = evaluate(matches, a)
    report = dict(
        v1=diagnostics(a, eligible),
        v2=diagnostics(b, eligible),
        paired=scoreboard.compare(a, b),
    )
    print(json.dumps(report, indent=2))
    out = Path("scoreboard-v2-results")
    out.mkdir(exist_ok=False)
    for name, obj in (("metrics", report), ("predictions", b)):
        (out / (name + ".json")).write_text(json.dumps(obj, allow_nan=False) + "\n")
