"""Historical first-meeting test. Tracking informs past profiles only."""

import argparse
import json
from collections import Counter, defaultdict
from itertools import groupby
from pathlib import Path

import numpy as np
from threadpoolctl import threadpool_limits

from cricket import balls, load
from delivery_data import dataset
from delivery_study import design, losses
from study_io import sha256
from tracking_audit import URL, tracked_seam


class PaceHistory:
    def __init__(self):
        self.bowled = Counter()
        self.fast = Counter()
        self.faced = Counter()
        self.residual = Counter()

    def complete_year(self, samples):
        cells = defaultdict(list)
        for _, inn, phase, _, _, fast, runs in samples:
            cells[inn, phase, fast].append(runs)
        means = {k: np.mean(v) for k, v in cells.items()}
        for _, inn, phase, bowler, batter, fast, runs in samples:
            self.bowled[bowler] += 1
            self.fast[bowler] += int(fast)
            self.faced[batter, fast] += 1
            self.residual[batter, fast] += runs - means[inn, phase, fast]

    def profiles(self, year):
        prior = self.fast.total() / max(1, self.bowled.total())
        mix = {
            p: (self.fast[p] + 60 * prior) / (n + 60)
            for p, n in self.bowled.items()
            if n >= 30
        }
        response = {}
        bands = defaultdict(list)
        for batter in sorted({p for p, _ in self.faced}):
            slow, fast = self.faced[batter, False], self.faced[batter, True]
            response[batter] = self.residual[batter, True] / (
                60 + fast
            ) - self.residual[batter, False] / (60 + slow)
            bands[int(np.searchsorted([1, 30, 100], fast, side="right"))].append(batter)
        rng = np.random.default_rng([42, year])
        placebo = {}
        for group in bands.values():
            placebo.update(
                zip(group, rng.permutation([response[p] for p in group]), strict=True)
            )
        return mix, response, placebo


def progression(matches):
    for mid, match in matches:
        faced = Counter()
        ids = match["info"]["registry"]["people"]
        for innings, _, ball in balls(match):
            batter = ids[ball["batter"]]
            yield mid, batter, ids[ball["bowler"]], faced[innings, batter]
            faced[innings, batter] += int("wides" not in ball.get("extras", {}))


def panel(matches, tracking):
    history = PaceHistory()
    rows, extras = [], []
    matched = zip(dataset(matches), progression(matches), strict=True)
    for year, group in groupby(matched, lambda item: int(item[0]["date"][:4])):
        mix, response, placebo = history.profiles(year)
        for row, (mid, bat, bowl, faced) in group:
            if (row["id"], row["bat"], row["bowl"]) != (mid, bat, bowl):
                raise ValueError("Misaligned delivery history")
            if bowl not in mix or year < 2013:
                continue
            if row["through"] >= row["date"]:
                raise ValueError("Future rating in design")
            p = mix[bowl]
            r = response.get(bat, 0.0)
            rows.append(row)
            extras.append(
                [
                    np.log1p(faced),
                    np.log1p(history.bowled[bowl]),
                    np.log1p(history.faced[bat, False]),
                    np.log1p(history.faced[bat, True]),
                    p,
                    r,
                    p * r,
                    p * placebo.get(bat, 0.0),
                ]
            )
        # Release tracking only after *all* rows in that season are fixed.
        history.complete_year(tracking.get(year, []))
    return rows, np.array(extras)


def evaluate(rows, extra):
    base = np.column_stack((design(rows)["history"], extra[:, :-2]))
    years = np.array([int(r["date"][:4]) for r in rows])
    y = np.array([r["y"] for r in rows])
    first = np.array([r["unseen"] for r in rows])
    results = []
    for year in range(2017, 2022):
        train = np.flatnonzero(years < year)
        test = np.flatnonzero((years == year) & first)
        fold = {}
        for i in test:
            mid = rows[i]["id"]
            rec = fold.setdefault(mid, dict(year=year, id=mid, attempts=0, exposed=0))
            rec["attempts"] += 1
            rec["exposed"] += int(extra[i, 3] > 0)
        for name, x in (
            ("base", base),
            ("pace", np.column_stack((base, extra[:, -2]))),
            ("shuffled", np.column_stack((base, extra[:, -1]))),
        ):
            for i, loss in zip(test, losses(x, train, test, y), strict=True):
                rec = fold[rows[i]["id"]]
                rec[name] = rec.get(name, 0.0) + float(loss) / rec["attempts"]
        results.extend(fold.values())
    return results


def summary(records):
    report = dict(
        matches=len(records),
        attempts=sum(r["attempts"] for r in records),
        exposed=sum(r["exposed"] for r in records),
    )
    for name in ("base", "pace", "shuffled"):
        report[name] = np.mean([r[name] for r in records])
    for control in ("base", "shuffled"):
        rng = np.random.default_rng(42)
        draws = np.zeros(10000)
        by_year = {}
        for year, fold in groupby(records, lambda r: r["year"]):
            diff = [r["pace"] - r[control] for r in fold]
            by_year[year] = np.mean(diff)
            draws += rng.choice(diff, (10000, len(diff))).sum(axis=1)
        report["vs_" + control] = dict(
            delta=report["pace"] - report[control],
            by_year=by_year,
            ci95=np.quantile(draws / len(records), [0.025, 0.975]).tolist(),
        )
    return report


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, default=Path("pace-results"))
    out = parser.parse_args().out
    if out.exists():
        raise FileExistsError(out)
    matches = [
        (mid, m) for mid, m in load("ipl_json.zip") if m["info"]["dates"][0] < "2022"
    ]
    tracking = defaultdict(list)
    coverage = Counter()
    for sample in tracked_seam(matches, coverage, Counter()):
        tracking[sample[0]].append(sample)
    with threadpool_limits(1):
        records = evaluate(*panel(matches, tracking))
    report = summary(records)
    manifest = dict(
        source=URL,
        coverage=coverage,
        hashes={
            p: sha256(p)
            for p in (
                "ipl_json.zip",
                "player_meta.csv",
                "pace_study.py",
                "tracking_audit.py",
                "delivery_study.py",
                "delivery_data.py",
                "matchup.py",
                "profiles.py",
                "cricket.py",
                "eras.py",
                "study_io.py",
            )
        },
    )
    out.mkdir(parents=True, exist_ok=False)
    for name, data in (
        ("matches", records),
        ("metrics", report),
        ("manifest", manifest),
    ):
        (out / (name + ".json")).write_text(
            json.dumps(data, allow_nan=False, indent=2) + "\n"
        )
    print(json.dumps(report, allow_nan=False, indent=2))


if __name__ == "__main__":
    main()
