"""Matched development replay against the frozen scoreboard-v1 model."""

import argparse
import hashlib
import json
from collections import defaultdict
from itertools import groupby
from pathlib import Path

import numpy as np
from threadpoolctl import threadpool_limits

import cricket
import scoreboard as baseline


def progression(match):
    """Longest- and shortest-set survivors of the observed pair, never the next pair."""
    result = {"break": np.zeros(4)}
    for index, inn in enumerate(i for i in match["innings"] if not i.get("super_over")):
        stats = defaultdict(lambda: [0, 0])
        legal = 0
        for over in inn.get("overs", []):
            for ball in over["deliveries"]:
                extras = ball.get("extras", {})
                batter = ball["batter"]
                stats[batter][0] += int("wides" not in extras)
                stats[batter][1] += ball["runs"]["batter"]
                if {"wides", "noballs"}.intersection(extras):
                    continue
                legal += 1
                if legal not in (36, 60, 90):
                    continue
                out = {w["player_out"] for w in ball.get("wickets", [])}
                pair = [
                    stats[name] if name not in out else [0, 0]
                    for name in (batter, ball["non_striker"])
                ]
                point = ("first" if index == 0 else "chase") + str(legal // 6)
                result[point] = (1 if index == 0 else -1) * np.array(
                    sorted(pair, reverse=True)
                ).ravel()
    return result


def additions(matches):
    ratings = cricket.Ratings()
    pending = []
    for day, group in groupby(matches, lambda m: m[1]["info"]["dates"][0]):
        for end, _, m in sorted(pending, key=lambda item: item[:2]):
            if end >= day:
                break
            # Only reconstruct a lineup after its match is complete.
            info = m["info"]
            try:
                f = cricket.fixture(m)
            except ValueError:
                f = dict(
                    teams=list(map(cricket.team, info["teams"])),
                    date=info["dates"][0],
                    venue=info["venue"],
                    xi={cricket.team(t): [] for t in info["teams"]},
                )
            ratings.update(m, f, None)
        pending = [item for item in pending if item[0] >= day]
        for mid, m in group:
            info = m["info"]
            pending.append((info["dates"][-1], mid, m))
            if not m["innings"]:
                continue
            first = cricket.team(m["innings"][0]["team"])
            other = next(
                cricket.team(t) for t in info["teams"] if cricket.team(t) != first
            )
            f = dict(date=day, teams=[first, other], venue=info["venue"])
            # Skip Elo and venue, keep only the six adjusted phase contrasts.
            skill = ratings.features(f, post=False)[2:8]
            for point, values in progression(m).items():
                yield (mid, point), np.r_[skill, values]


def run(matches, saved):
    a, history, _, _ = baseline.replay(matches)
    if len(a) != len(saved) or any(x != y for x, y in zip(a, saved)):
        raise ValueError("Frozen scoreboard replay mismatch")
    extra = dict(additions(matches))
    b = []
    train = []
    for year, group in groupby(history, lambda row: row["year"]):
        rows = list(group)
        x = np.stack([np.r_[r["x"], extra[r["id"], r["state"]["point"]]] for r in rows])
        if year >= 2018:
            probs = baseline.model(train).predict_proba(x)[:, 1]
            for row, p in zip(rows, probs, strict=True):
                record = {k: v for k, v in row.items() if k != "x"}
                b.append(dict(record, p=float(p)))
        train.extend(dict(x=v, y=r["y"]) for v, r in zip(x, rows, strict=True))
    return b, dict(
        a=baseline.scores(a), b=baseline.scores(b), paired=baseline.compare(a, b)
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--league", choices=baseline.LEAGUES, default="ipl")
    parser.add_argument("--baseline", type=Path, default=Path("scoreboard-results"))
    parser.add_argument("--out", type=Path, default=Path("challenger-results"))
    args = parser.parse_args()
    out = args.out / args.league
    archive = Path(args.league + "_json.zip")
    saved = args.baseline / args.league / "predictions.json"
    with threadpool_limits(1):
        b, metrics = run(cricket.load(archive), json.loads(saved.read_text()))
    files = [
        archive,
        saved,
        *map(
            Path,
            (
                "challenger.py",
                "scoreboard.py",
                "resource_value.py",
                "cricket.py",
                "INPLAY.md",
            ),
        ),
    ]
    hashes = {str(f): hashlib.sha256(f.read_bytes()).hexdigest() for f in files}
    out.mkdir(parents=True, exist_ok=False)
    for key, value in (("predictions", b), ("metrics", metrics), ("manifest", hashes)):
        (out / (key + ".json")).write_text(json.dumps(value, allow_nan=False) + "\n")
    print(
        args.league,
        metrics["a"]["log_loss"],
        metrics["b"]["log_loss"],
        metrics["paired"],
    )
