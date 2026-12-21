"""Matched replay of nominal overs left among bowlers observed so far."""

import argparse
import json
from collections import defaultdict
from datetime import date
from itertools import groupby
from pathlib import Path

import numpy as np
from catboost import CatBoostClassifier
from threadpoolctl import threadpool_limits

import cricket
import scoreboard
from replay_clock import chronological


def allocate(capacity, weight, length):
    """Distribute a phase proportionally, redistributing any excess over caps."""
    assigned = np.zeros_like(capacity, dtype=float)
    while length - assigned.sum() > 1e-9:
        room = capacity - assigned
        active = weight * (room > 1e-9)
        if not active.sum():
            break
        assigned += np.minimum(
            room, active * ((length - assigned.sum()) / active.sum())
        )
    return assigned


def reserve(spells, ratings, day, over, equal):
    players = sorted(spells)
    capacity = np.array(
        [4 if equal else max(0, 4 - len(spells[p])) for p in players], float
    )
    stats = np.array([ratings.stats(p, day)[1] for p in players])
    values = []
    # Reserve death specialists first. Do not spend the same over twice.
    for phase, length in ((2, 5), (1, 15 - over)):
        if length == 0:
            values.extend([0.0, 0.0])
            continue
        count = stats[:, phase, 0]
        skill = stats[:, phase, 1] / (100 + count)
        used = allocate(capacity, count + 30, length)
        capacity -= used
        values.extend([used @ skill / length, used @ (count / (count + 100)) / length])
    return np.array(values)


def snapshots(match, ratings):
    info = match["info"]
    day = date.fromisoformat(info["dates"][0]).toordinal()
    people = info["registry"]["people"]
    yield "break", np.zeros(4), np.zeros(4)
    for i, inn in enumerate(match["innings"]):
        if i > 1 or inn.get("super_over"):
            break
        legal = 0
        spells = defaultdict(set)
        for over in inn["overs"]:
            for ball in over["deliveries"]:
                spells[people[ball["bowler"]]].add(over["over"])
                if {"wides", "noballs"}.intersection(ball.get("extras", {})):
                    continue
                legal += 1
                if legal in (36, 60, 90):
                    point = ("first" if not i else "chase") + str(legal // 6)
                    sign = 1 if i else -1
                    yield point, *(
                        sign * reserve(spells, ratings, day, legal // 6, equal)
                        for equal in (False, True)
                    )


def additions(matches):
    ratings = cricket.Ratings()

    def update(m):
        info = m["info"]
        fixture = dict(
            teams=info["teams"], xi={}, venue=info["venue"], date=info["dates"][0]
        )
        ratings.update(m, fixture, None)

    for mid, m in chronological(matches, update, order_by_id=True):
        for point, actual, equal in snapshots(m, ratings):
            yield (mid, point), (actual, equal)


def run(matches, saved):
    a, history, _, _ = scoreboard.replay(matches)
    if a != saved:
        raise ValueError("Scoreboard replay differs from frozen predictions")
    extra = dict(additions(matches))
    output = {"base": a, "reserve": [], "equal": [], "tree": [], "tree_reserve": []}
    train = []
    for year, group in groupby(history, key=lambda r: r["year"]):
        test = list(group)
        if year >= 2018:
            for name, index in (
                ("reserve", 0),
                ("equal", 1),
                ("tree", None),
                ("tree_reserve", 0),
            ):

                def vector(r):
                    if index is None:
                        return r["x"]
                    return np.r_[r["x"], extra[r["id"], r["state"]["point"]][index]]

                x = np.stack([vector(r) for r in test])
                if name.startswith("tree"):
                    clf = CatBoostClassifier(
                        iterations=100,
                        depth=4,
                        learning_rate=0.05,
                        random_seed=42,
                        verbose=False,
                        thread_count=3,
                        allow_writing_files=False,
                    )
                    clf.fit(
                        np.stack([vector(r) for r in train]), [r["y"] for r in train]
                    )
                else:
                    clf = scoreboard.model([dict(x=vector(r), y=r["y"]) for r in train])
                for row, p in zip(test, clf.predict_proba(x)[:, 1], strict=True):
                    output[name].append(
                        dict({k: v for k, v in row.items() if k != "x"}, p=float(p))
                    )
        train.extend(r for r in test if r["y"] is not None)
    means = {k: scoreboard.scores(v)["log_loss"] for k, v in output.items()}
    contrasts = {
        f"{b}-{a}": scoreboard.compare(output[a], output[b])
        for a, b in (
            ("base", "reserve"),
            ("equal", "reserve"),
            ("tree", "tree_reserve"),
            ("base", "tree"),
        )
    }
    return output, dict(loss=means, paired=contrasts)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--league", choices=scoreboard.LEAGUES, default="ipl")
    parser.add_argument("--out", type=Path, default=Path("bowling-results"))
    args = parser.parse_args()
    saved = Path("scoreboard-results") / args.league / "predictions.json"
    with threadpool_limits(1):
        output, metrics = run(
            cricket.load(args.league + "_json.zip"), json.loads(saved.read_text())
        )
    out = args.out / args.league
    out.mkdir(parents=True, exist_ok=False)
    for name, obj in (("predictions", output), ("metrics", metrics)):
        (out / (name + ".json")).write_text(json.dumps(obj, allow_nan=False) + "\n")
    print(args.league, metrics, flush=True)
