"""Exploratory tracking coverage and era-to-era repeatability, not a forecast."""

import csv
import io
from collections import Counter, defaultdict
from itertools import groupby
from urllib.request import urlopen

import numpy as np

from cricket import balls, load


URL = (
    "https://raw.githubusercontent.com/alittlefitness/HawkeyeStats/"
    "0310d869d2eb8ec61f15b748ea6b65ea4fa49d53/mensIPLHawkeyeStats.csv"
)


def reference(matches):
    ref = defaultdict(list)
    for mid, m in matches:
        innings = [
            [b for o in i["overs"] for b in o["deliveries"]] for i in m["innings"][:2]
        ]
        key = tuple(tuple(b["runs"]["total"] for b in balls) for balls in innings)
        ref[key].append((mid, m["info"], innings))
    return ref


def aligned(rows, innings, ids):
    # A consistent one-to-one mapping inside a match catches shifted player rows.
    mapping = {}
    for r, b in zip(rows, sum(innings, []), strict=True):
        if int(r["batterRuns"]) != b["runs"]["batter"]:
            return False
        for src, dst in (
            ("batterId", "batter"),
            ("bowlerId", "bowler"),
            ("nonStrikerId", "non_striker"),
        ):
            if mapping.setdefault(r[src], ids[b[dst]]) != ids[b[dst]]:
                return False
    return len(set(mapping.values())) == len(mapping)


def repeat(label, values):
    both = sorted(values[0].keys() & values[1].keys())
    pairs = np.array([[v[p] for p in both] for v in values])
    if len(both) < 3:
        print(label, len(both), "insufficient")
        return
    r = np.corrcoef(pairs)[0, 1]
    samples = np.random.default_rng(42).integers(len(both), size=(5000, len(both)))
    with np.errstate(invalid="ignore"):
        draws = [np.corrcoef(pairs[:, s])[0, 1] for s in samples]
    print(label, len(both), r, np.nanquantile(draws, [0.025, 0.975]))


def checked_speed(row, coverage):
    speed = float(row["ballSpeed"]) * 3.6
    if not 60 <= speed <= 165:
        return None
    coverage["speed_ok"] += 1
    try:
        x, y, s, h = [float(row[k]) for k in ("pitchX", "pitchY", "stumpsX", "stumpsY")]
    except ValueError:
        return None
    if not (abs(x) <= 2 and -2 <= y <= 20 and abs(s) <= 3 and -1 <= h <= 4):
        return None
    coverage["geometry_ok"] += 1
    return speed


def tracked_seam(matches, coverage, by_year):
    """Matched historical measurements only; never filter forecast rows with them."""
    ref = reference(matches)
    seen = set()
    with urlopen(URL, timeout=60) as response:
        reader = csv.DictReader(io.TextIOWrapper(response, encoding="utf-8-sig"))
        for _, group in groupby(reader, lambda row: row["matchId"]):
            all_rows = list(group)
            coverage["games"] += 1
            coverage["attempts"] += len(all_rows)
            coverage["missing_speed"] += sum(
                float(r["ballSpeed"]) == -1 for r in all_rows
            )
            rows = [r for r in all_rows if r["delivery"].split(".")[0] in ("1", "2")]
            key = tuple(
                tuple(int(r["runs"]) for r in rows if r["delivery"].startswith(prefix))
                for prefix in ("1.", "2.")
            )
            hits = ref.get(key, [])
            if len(hits) != 1:
                continue
            mid, info, innings = hits[0]
            if mid in seen:
                raise ValueError("Duplicate Cricsheet match")
            seen.add(mid)
            year = int(info["dates"][0][:4])
            by_year[year] += 1
            ids = info["registry"]["people"]
            if not aligned(rows, innings, ids):
                continue
            coverage["aligned_games"] += 1
            for r, b in zip(rows, sum(innings, []), strict=True):
                speed = checked_speed(r, coverage)
                if speed is None:
                    continue
                if not r["bowlingStyle"].endswith("SEAM") or {
                    "wides",
                    "noballs",
                }.intersection(b.get("extras", {})):
                    continue
                inn, over, _ = map(int, r["delivery"].split("."))
                phase = 0 if over <= 6 else 1 if over <= 15 else 2
                yield (
                    year,
                    inn,
                    phase,
                    ids[b["bowler"]],
                    ids[b["batter"]],
                    speed >= 140,
                    b["runs"]["batter"],
                )


def main():
    matches = load("ipl_json.zip")
    coverage, by_year = Counter(), Counter()
    samples = list(tracked_seam(matches, coverage, by_year))
    print(coverage, by_year)
    print("legal seam", len(samples), "fast", sum(s[-2] for s in samples))
    cells = defaultdict(list)
    for year, inn, phase, _, _, fast, runs in samples:
        cells[year, inn, phase, fast].append(runs)
    means = {k: np.mean(v) for k, v in cells.items()}
    bowlers, bats = [{}, {}], [{}, {}]
    for era in (0, 1):
        mix = defaultdict(list)
        residual = defaultdict(lambda: [[], []])
        for year, inn, phase, bowler, batter, fast, runs in samples:
            if (year >= 2017) == era:
                mix[bowler].append(fast)
                residual[batter][fast].append(runs - means[year, inn, phase, fast])
        bowlers[era] = {k: np.mean(v) for k, v in mix.items() if len(v) >= 100}
        bats[era] = {
            k: np.mean(v[1]) - np.mean(v[0])
            for k, v in residual.items()
            if min(map(len, v)) >= 30
        }
    repeat("bowler share >=140", bowlers)
    repeat("batter excess runs/ball fast vs other seam", bats)

    # Sensitivity only: exclude pairs seen anywhere in earlier IPL seasons,
    # including deliveries with no usable tracking and games before 2012.
    known = set()
    for _, m in matches:
        if m["info"]["dates"][0] >= "2017":
            break
        ids = m["info"]["registry"]["people"]
        known.update((ids[b["bowler"]], ids[b["batter"]]) for _, _, b in balls(m))
    new = defaultdict(lambda: [[], []])
    for year, inn, phase, bowler, batter, fast, runs in samples:
        if year >= 2017 and (bowler, batter) not in known:
            new[batter][fast].append(runs - means[year, inn, phase, fast])
    unseen = {
        k: np.mean(v[1]) - np.mean(v[0])
        for k, v in new.items()
        if min(map(len, v)) >= 30
    }
    repeat(
        "same restricted batters, all opponents",
        [bats[0], {k: bats[1][k] for k in unseen}],
    )
    repeat("only later opponents not faced before 2017", [bats[0], unseen])


if __name__ == "__main__":
    main()
