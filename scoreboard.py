"""Scoreboard-only win forecasts; probabilities refer to the first batting side."""

import argparse
import json
import math
from itertools import groupby
from pathlib import Path

import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from threadpoolctl import threadpool_limits

from cricket import load
from resource_value import Resource, transitions


POINTS = ("first6", "first10", "first15", "break", "chase6", "chase10", "chase15")
LEAGUES = ("ipl", "bbl", "cpl", "psl", "sma")


def checkpoints(match):
    innings = [i for i in match["innings"] if not i.get("super_over")]
    target = None
    for index, inn in enumerate(innings[:2]):
        score = inn.get("penalty_runs", {}).get("pre", 0)
        wickets = legal = 0
        for over in inn.get("overs", []):
            for ball in over["deliveries"]:
                score += ball["runs"]["total"]
                wickets += sum(
                    w["kind"] not in ("retired hurt", "retired not out")
                    for w in ball.get("wickets", [])
                )
                if {"wides", "noballs"}.intersection(ball.get("extras", {})):
                    continue
                legal += 1
                if legal not in (36, 60, 90):
                    continue
                if index and (score >= target or wickets >= 10):
                    continue
                yield dict(
                    point=("chase" if index else "first") + str(legal // 6),
                    score=score,
                    wickets=wickets,
                    target=target,
                    limit=120,
                )
        if not index:
            target = score + inn.get("penalty_runs", {}).get("post", 0) + 1
            # A completed first innings need not be followed by a chase.
            if legal >= 120 or wickets >= 10 or len(innings) > 1:
                yield dict(point="break", score=0, wickets=0, target=target, limit=120)


def design(state, table):
    point, score, w, target, limit = (
        state[k] for k in ("point", "score", "wickets", "target", "limit")
    )
    if point not in POINTS or any(type(x) is not int for x in (score, w, limit)):
        raise ValueError("Invalid checkpoint or noninteger state")
    first = point.startswith("first")
    elapsed = 0 if point == "break" else 6 * int(point[5:])
    if score < 0 or not 0 <= w <= 10 or not elapsed < limit <= 120:
        raise ValueError("Invalid score, wickets or innings length")
    if first and target is not None:
        raise ValueError("First innings cannot know the target")
    if not first and (type(target) is not int or target <= score or w == 10):
        raise ValueError("Need an active chase or innings-break target")
    if point == "break" and (score or w):
        raise ValueError("At break supply target and a zero chase score")
    left = limit - elapsed
    remaining = table[left, w]
    margin = (
        score + remaining - table[limit, 0] if first else target - 1 - score - remaining
    )
    rate = 0 if first else (target - score) / left
    values = np.array(
        [
            1,
            margin,
            margin / np.sqrt(left),
            remaining,
            w,
            w * w,
            rate,
            rate * w,
            score,
            0 if first else target - 1 - table[limit, 0],
        ]
    )
    block = np.zeros((len(POINTS), len(values)))
    block[POINTS.index(point)] = values
    return np.r_[values, block.ravel()]


def model(history):
    labeled = [r for r in history if r["y"] is not None]
    if len({r["y"] for r in labeled}) != 2:
        raise ValueError("Insufficient prior outcomes")
    return make_pipeline(
        StandardScaler(), LogisticRegression(C=0.1, max_iter=2000)
    ).fit(np.array([r["x"] for r in labeled]), [r["y"] for r in labeled])


def replay(matches, start=2018, until=2027):
    resource = Resource()
    history = []
    predictions = []
    through = None
    for year, group in groupby(
        matches, lambda pair: int(pair[1]["info"]["dates"][0][:4])
    ):
        if year >= until:
            break
        if through and int(through[:4]) >= year:
            raise ValueError("History crosses year cutoff")
        table = resource.table()
        batch = []
        through_next = through
        for mid, m in group:
            info = m["info"]
            if int(info["dates"][-1][:4]) != year:
                raise ValueError("Multi-year match requires delayed release")
            through_next = max(through_next or "", info["dates"][-1])
            if not m["innings"]:
                continue
            first = m["innings"][0]["team"]
            outcome = info["outcome"]
            winner = (
                outcome.get("winner")
                or outcome.get("eliminator")
                or outcome.get("bowl_out")
            )
            y = None if not winner else int(winner == first)
            for state in checkpoints(m):
                batch.append(
                    dict(
                        id=mid,
                        year=year,
                        first=first,
                        state=state,
                        y=y,
                        adjusted=bool(outcome.get("method")),
                        through=through,
                        x=design(state, table),
                    )
                )
            resource.update(transitions(m))
        if year >= start and batch:
            fit = model(history)
            p = fit.predict_proba(np.stack([r["x"] for r in batch]))[:, 1]
            for row, prob in zip(batch, p):
                predictions.append(
                    {**{k: v for k, v in row.items() if k != "x"}, "p": float(prob)}
                )
        history.extend(batch)
        through = through_next
    return predictions, history, resource.table(), through


def panel(rows):
    grouped = {}
    for r in rows:
        key = (r["year"], r["id"])
        points = grouped.setdefault(key, {})
        point = r["state"]["point"]
        if point in points or point not in POINTS or not 0 <= r["p"] <= 1:
            raise ValueError("Invalid or duplicate checkpoint")
        points[point] = r
    return grouped


def match_loss(points):
    losses = [
        -math.log(max(1e-15, r["p"] if r["y"] else 1 - r["p"]))
        for r in points.values()
        if r["y"] is not None
    ]
    return sum(losses) / len(losses) if losses else None


def compare(a, b):
    left, right = panel(a), panel(b)
    if not left or left.keys() != right.keys():
        raise ValueError("Unpaired matches")
    seasons = {}
    for key in sorted(left):
        x, y = left[key], right[key]
        if x.keys() != y.keys() or any(
            (x[p]["state"], x[p]["y"], x[p]["first"])
            != (y[p]["state"], y[p]["y"], y[p]["first"])
            for p in x
        ):
            raise ValueError("Unpaired checkpoint or label")
        loss = match_loss(x)
        if loss is not None:
            seasons.setdefault(key[0], []).append(match_loss(y) - loss)
    if not seasons:
        raise ValueError("No decided matches")
    rng = np.random.default_rng(42)
    draws = np.zeros(10000)
    n = sum(map(len, seasons.values()))
    for values in seasons.values():
        draws += rng.choice(values, (len(draws), len(values))).sum(axis=1) / n
    delta = sum(map(sum, seasons.values())) / n
    lo, hi = np.quantile(draws, [0.025, 0.975])
    return dict(
        n=n,
        delta=delta,
        ci95=[float(lo), float(hi)],
        meets_margin=bool(delta <= -0.005 and hi < 0),
    )


def scores(rows):
    grouped = {k: p for k, p in panel(rows).items() if match_loss(p) is not None}
    means = [match_loss(p) for p in grouped.values()]
    return dict(
        matches=len(means),
        log_loss=sum(means) / len(means) if means else None,
        unscored=sum(r["y"] is None for r in rows),
        adjusted_matches=len({r["id"] for r in rows if r["adjusted"]}),
        checkpoints={k: len([p for p in grouped.values() if k in p]) for k in POINTS},
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--league", choices=LEAGUES, default="ipl")
    parser.add_argument("--out", type=Path, default=Path("scoreboard-results"))
    args = parser.parse_args()
    with threadpool_limits(1):
        rows, *_ = replay(load(args.league + "_json.zip"))
    out = args.out / args.league
    out.mkdir(parents=True, exist_ok=False)
    (out / "predictions.json").write_text(json.dumps(rows, allow_nan=False))
    print(json.dumps(scores(rows)))
