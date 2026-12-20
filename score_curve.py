"""Research-only standard T20 curve and empirical remaining-run forecasts."""

import argparse
import json
from collections import defaultdict
from datetime import date
from pathlib import Path

import numpy as np
from threadpoolctl import threadpool_limits

from cricket import load
from scoreboard import LEAGUES
from scoreboard_v2 import features, fit, history, states


def total(inn):
    return sum(inn.get("penalty_runs", {}).values()) + sum(
        b["runs"]["total"] for over in inn["overs"] for b in over["deliveries"]
    )


def standard(m):
    inns = m["innings"]
    if len(inns) < 2 or m["info"]["outcome"].get("method"):
        return False
    target = inns[1].get("target", {})
    return target.get("overs") == 20 and target.get("runs") == total(inns[0]) + 1


def samples(matches, day):
    """Finished, standard prior-year games only; no synthetic 20-over chase."""
    data = defaultdict(list)
    for _, m in matches:
        if m["info"]["dates"][-1][:4] >= day[:4] or not standard(m):
            continue
        outcome = m["info"]["outcome"]
        if not (outcome.get("winner") or outcome.get("eliminator")):
            continue
        totals = list(map(total, m["innings"][:2]))
        for i, n, score, lost, target in states(m):
            if lost == 10:
                continue
            data[i, n].append(
                (score, lost, 0 if not i else target - score, totals[i] - score)
            )
    return {k: np.asarray(v) for k, v in data.items()}


def remaining(state, data):
    """Empirical quantiles of additional runs, with chase success aligned to target."""
    i, n, score, lost, target = state
    if lost == 10:
        return dict(mean=0.0, p05=0, p50=0, p95=0, neighbors=0)
    pool = data[i, n]
    need = target - score if i else 0
    distance = ((pool[:, 0] - score) / 30) ** 2 + ((pool[:, 1] - lost) / 2) ** 2
    if i:
        distance += ((pool[:, 2] - need) / max(4, (120 - n) ** 0.5 * 2)) ** 2
    # Favor newer matches on ties (all break states have a zero chase score).
    chosen = pool[::-1][np.argsort(distance[::-1], kind="stable")[:100]]
    runs = chosen[:, 3]
    if i:
        excess = runs - chosen[:, 2]
        runs = np.where(excess >= 0, need + excess, np.minimum(runs, need - 1))
    lo, mid, hi = np.quantile(runs, [0.05, 0.5, 0.95], method="inverted_cdf")
    return dict(
        mean=float(runs.mean()),
        p05=int(lo),
        p50=int(mid),
        p95=int(hi),
        neighbors=len(runs),
    )


def forecast(matches, day, stream):
    date.fromisoformat(day)
    rows, table, par, through = history(matches, day)
    data = samples(matches, day)
    models = {}
    for state in stream:
        i, n, score, lost, target = state
        if (
            any(type(x) is not int for x in (i, n, score, lost))
            or i not in (0, 1)
            or not 0 <= n < 120
            or not 0 <= lost <= 10
            or score < 0
            or (not i and (target is not None or not n))
            or (i and (type(target) is not int or target <= score or lost == 10))
            or (not n and (score or lost))
        ):
            raise ValueError(
                "Expected an active standard legal-ball state or innings break"
            )
        key = i, n
        if key not in models:
            models[key] = fit(rows, key)
        p = models[key].predict_proba([features(state, par, table)])[0, 1]
        yield dict(
            innings=i + 1,
            legal=n,
            score=score,
            wickets=lost,
            target=target,
            first_win=float(p),
            remaining=remaining(state, data),
            through=through,
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--league", choices=LEAGUES, default="ipl")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--match", help="Historical match ID for curve replay")
    mode.add_argument("--snapshot", type=Path, help="Manual scoreboard JSON")
    args = parser.parse_args()
    matches = load(args.league + "_json.zip")
    if args.match:
        match = dict(matches)[args.match]
        if not standard(match):
            parser.error("Curve replay supports unadjusted standard matches only")
        day = match["info"]["dates"][0]
        stream = states(match)
    else:
        s = json.loads(args.snapshot.read_text())
        if (
            s["limit"] != 120
            or s["adjusted"] is not False
            or s["innings"] not in (1, 2)
        ):
            parser.error("Only unadjusted 120-ball innings supported")
        day = s["date"]
        stream = [(s["innings"] - 1, s["legal"], s["score"], s["wickets"], s["target"])]
    with threadpool_limits(1):
        for record in forecast(matches, day, stream):
            print(json.dumps(record, allow_nan=False))
