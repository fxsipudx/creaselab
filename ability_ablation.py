"""Matched scalar controls for the fixed-shrinkage component study."""

import argparse
import json
from collections import defaultdict
from datetime import date
from pathlib import Path

import numpy as np
from threadpoolctl import threadpool_limits

import cricket
from component_ability import panel
from delivery_study import probabilities
from era_ratings import summary
from over_data import phase
from study_io import sha256
from venue import HALF_LIFE, PRIOR_BALLS, canonical


LABELS = ("dot", "1-3 or 5", "4", "6+", "wicket", "illegal")


class ModernScalar:
    def __init__(self):
        self.environment = defaultdict(lambda: np.zeros(2))
        self.ground = defaultdict(lambda: np.zeros(2))
        self.players = {}
        self.through = 0

    def stats(self, key, day):
        if key not in self.players:
            return np.zeros((3, 2))
        stamp, stats = self.players[key]
        return stats * 2 ** ((stamp - day) / 365)

    def baseline(self, day, context, ground):
        weight = 2 ** ((self.through - day) / HALF_LIFE)
        n, s = self.environment[context[0]] * weight
        mean = (s + 100) / (n + 100)
        n, s = self.environment[context] * weight
        base = (s + 150 * mean) / (n + 150)
        n, s = self.ground[ground]
        return base, base + s / (n + PRIOR_BALLS)

    def prepare(self, match, original):
        info = match["info"]
        start = info["dates"][0]
        day = date.fromisoformat(start).toordinal()
        if self.through >= day or original.through >= start:
            raise ValueError("History crosses cutoff")
        ids = info["registry"]["people"]
        venue = canonical(info["venue"])
        rows, updates, cache = [], [], {}
        lost = [0, 0]
        for inn, over, ball in cricket.balls(match):
            stage = phase(over)
            keys = ((0, ids[ball["batter"]]), (1, ids[ball["bowler"]]))
            for key in keys:
                if (key, stage) not in cache:
                    role, pid = key
                    old = original.stats(pid, day)[role, :, :2]
                    new = self.stats(key, day)
                    # A touches both roles together; B1 decays each role lazily.
                    if not np.allclose(old[:, 0], new[:, 0], rtol=1e-13, atol=1e-13):
                        raise ValueError("Mismatched exposure")
                    cache[key, stage] = tuple(
                        s / (n + 100)
                        for n, s in (old.sum(axis=0), new[stage], new.sum(axis=0))
                    )
            bat, bowl = (cache[key, stage] for key in keys)
            rows.append((*bat, *bowl))
            context = (stage, inn, min(3, lost[inn] // 3))
            ground = (stage, venue)
            base, expected = self.baseline(day, context, ground)
            # Keep the legacy scalar credit convention, not B2's striker labels.
            credit = any(
                w["kind"]
                not in (
                    "retired hurt",
                    "run out",
                    "retired out",
                    "obstructing the field",
                )
                for w in ball.get("wickets", [])
            )
            value = ball["runs"]["total"] - 5 * credit
            error = value - expected
            updates.append(
                (
                    keys,
                    context,
                    ground,
                    value,
                    value - base,
                    (error + bowl[1], -error + bat[1]),
                )
            )
            lost[inn] += sum(
                w["kind"] not in ("retired hurt", "retired not out")
                for w in ball.get("wickets", [])
            )
        return rows, updates

    def release(self, end, updates):
        day = date.fromisoformat(end).toordinal()
        if day < self.through:
            raise ValueError("Out of order")
        if self.through and day != self.through:
            for cell in self.environment.values():
                cell *= 2 ** ((self.through - day) / HALF_LIFE)
        self.through = day
        for keys, context, ground, value, local, errors in updates:
            stage = context[0]
            for k in (stage, context):
                self.environment[k] += (1, value)
            self.ground[ground] += (1, local)
            for key, error in zip(keys, errors, strict=True):
                if key not in self.players or self.players[key][0] != day:
                    self.players[key] = day, self.stats(key, day)
                self.players[key][1][stage] += (1, error)


def controls(matches):
    original, modern = cricket.Ratings(), ModernScalar()
    pending, batches = [], []
    for _, match in matches:
        dates = match["info"]["dates"]
        pending.sort(key=lambda item: item[0])
        while pending and pending[0][0] < dates[0]:
            end, old, updates = pending.pop(0)
            original.update(old, cricket.fixture(old), None)
            modern.release(end, updates)
        rows, updates = modern.prepare(match, original)
        pending.append((dates[-1], match, updates))
        if rows:
            batches.append(np.asarray(rows))
    return np.vstack(batches)


def diagnostics(p, labels, sizes):
    starts = sizes.cumsum() - sizes
    mask = np.arange(6) == labels[:, None]
    contribution = -np.log(np.where(mask, p, 1.0))
    binary = contribution - np.log1p(-np.where(mask, 0.0, p))
    return [
        np.add.reduceat(x, starts, axis=0) / sizes[:, None]
        for x in (contribution, binary)
    ]


def evaluate(matches, saved):
    keys, data, _ = panel(matches)
    extra = controls(matches)
    blocks = dict(
        A=data[:, 6:8],
        B0=np.column_stack((data[:, 6:8], extra[:, [0, 3]])),
        B1=extra[:, [1, 4, 2, 5]],
        B2=data[:, 8:26],
    )
    context = np.column_stack(
        (
            np.eye(6)[data[:, 0].astype(int)],
            np.eye(4)[data[:, 1].astype(int)],
            data[:, 2:6],
        )
    )
    years = np.repeat([r["year"] for r in keys], [r["n"] for r in keys])
    y = data[:, -1].astype(int)
    rows = []
    for year in range(2018, 2027):
        train = np.flatnonzero((years >= year - 6) & (years < year))
        test = np.flatnonzero(years == year)
        batch = [r.copy() for r in keys if r["year"] == year]
        sizes = np.array([r["n"] for r in batch])
        for name, block in blocks.items():
            p = probabilities(np.column_stack((context, block)), train, test, y)
            loss = -np.log(p[np.arange(len(test)), y[test]])
            means = np.add.reduceat(loss, sizes.cumsum() - sizes) / sizes
            for r, value in zip(batch, means, strict=True):
                r[name] = value
            if name in ("B1", "B2"):
                parts, binary = diagnostics(p, y[test], sizes)
                for r, a, b in zip(batch, parts, binary, strict=True):
                    r[name + "_parts"] = a.tolist()
                    r[name + "_binary"] = b.tolist()
        rows.extend(batch)
    for row, ref in zip(rows, saved, strict=True):
        if row["B2"] != ref["B"] or any(
            row[k] != v for k, v in ref.items() if k not in ("B", "C")
        ):
            raise ValueError(f"Endpoint mismatch: {row['id']}")
    return rows


def report(rows):
    result = {}
    for a, b in (("A", "B0"), ("B0", "B1"), ("B1", "B2")):
        stats = summary([dict(r, base=r[a], recent=r[b]) for r in rows])
        stats.pop("advance")
        result[f"{b}-{a}"] = stats
    primary = result["B2-B1"]
    result["passed"] = bool(
        primary["delta"] < 0
        and primary["ci95"][1] < 0
        and max(primary["omit"].values()) < 0
    )
    for kind in ("binary", "parts"):
        values = np.array(
            [[r[f"{name}_{kind}"] for name in ("B1", "B2")] for r in rows]
        ).mean(axis=0)
        result[kind] = {
            label: dict(B1=a, B2=b, delta=b - a)
            for label, a, b in zip(LABELS, *values, strict=True)
        }
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, default=Path("ablation-results"))
    parser.add_argument(
        "--saved", type=Path, default=Path("component-results/matches.json")
    )
    args = parser.parse_args()
    if args.out.exists():
        raise FileExistsError(args.out)
    with threadpool_limits(1):
        rows = evaluate(
            cricket.load("ipl_json.zip"), json.loads(args.saved.read_text())
        )
    metrics = report(rows)
    files = [
        args.saved,
        "ipl_json.zip",
        "ability_ablation.py",
        "component_ability.py",
        "delivery_study.py",
        "resource_level.py",
        "cricket.py",
        "era_ratings.py",
        "over_data.py",
        "venue.py",
        "delivery_data.py",
        "eras.py",
        "study_io.py",
    ]
    args.out.mkdir(parents=True, exist_ok=False)
    for name, obj in (
        ("matches", rows),
        ("metrics", metrics),
        ("manifest", {str(p): sha256(p) for p in files}),
    ):
        (args.out / (name + ".json")).write_text(
            json.dumps(obj, allow_nan=False, indent=2) + "\n"
        )
    print(json.dumps(metrics, indent=2))


if __name__ == "__main__":
    main()
