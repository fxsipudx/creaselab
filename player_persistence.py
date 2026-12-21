"""Retrospective player-season descriptions. Never use as pre-match features."""

import argparse
import json
import zipfile
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

from cricket import balls
from eras import FILES
from over_data import CREDIT, phase
from study_io import sha256
from venue import PRIOR_BALLS, canonical

RATES = ("boundary", "wicket", "rotation", "dot", "illegal", "early", "late")
ROLES = ("bat", "bowl")


def season(league, info):
    if league in ("bbl", "sma"):
        return int(str(info["season"])[:4])
    return int(info["dates"][0][:4])


def matches(league):
    with zipfile.ZipFile(FILES[league]) as archive:
        for name in archive.namelist():
            if not name.endswith(".json"):
                continue
            m = json.loads(archive.read(name))
            info = m["info"]
            if info["overs"] != 20 or info.get("balls_per_over", 6) != 6:
                continue
            if (
                info["dates"][-1] >= "2027"
                or league == "bbl"
                and season(league, info) >= 2026
            ):
                continue
            yield name[:-5], m


def windows(games):
    limits = defaultdict(list)
    for _, m in games:
        limits[season("ipl", m["info"])].extend(m["info"]["dates"])
    return {y: (max(limits[y - 1]), min(limits[y])) for y in range(2018, 2027)}


def gap_year(dates, gaps):
    return next(
        (y for y, (end, start) in gaps.items() if end < dates[0] and dates[-1] < start),
        None,
    )


def collect(league, gaps, activity, seen):
    cells = {role: defaultdict(lambda: [0] * 9) for role in ROLES}
    counts = Counter()
    for mid, m in matches(league):
        if mid in seen:
            raise ValueError(f"Duplicate match {mid}")
        seen.add(mid)
        info = m["info"]
        year = season(league, info)
        counts[year] += 1
        venue = canonical(info.get("venue", ""))
        ids = info["registry"]["people"]
        gap = gap_year(info["dates"], gaps) if league != "ipl" else None
        lost = Counter()
        for inn, over, b in balls(m):
            stage = phase(over)
            context = (year, inn, stage, min(lost[inn] // 3, 2))
            wickets = b.get("wickets", [])
            lost[inn] += sum(
                w["kind"] not in ("retired hurt", "retired not out") for w in wickets
            )
            legal = not {"wides", "noballs"}.intersection(b.get("extras", {}))
            runs = b["runs"]
            boundary = runs["batter"] in (4, 6) and not runs.get("non_boundary")
            credit = any(
                w["kind"] in CREDIT and w["player_out"] == b["batter"] for w in wickets
            )
            for role, person in zip(ROLES, (b["batter"], b["bowler"])):
                pid = ids[person]
                row = cells[role][pid, context, venue]
                row[0] += 1
                if legal:
                    row[1] += 1
                    row[2] += boundary
                    row[3] += credit
                    row[4] += 1 <= runs["batter"] <= 3
                    row[5] += runs["total"] == 0
                    row[7] += stage == 0
                    row[8] += stage == 2
                    if gap:
                        activity[role, pid, gap] += 1
                else:
                    row[6] += 1
    return cells, counts


def groups(keys):
    mapping = {}
    index = np.fromiter((mapping.setdefault(k, len(mapping)) for k in keys), dtype=int)
    return mapping, index


def summed(index, values):
    return np.column_stack([np.bincount(index, weights=v) for v in values.T])


def peers(keys, players, values):
    """Sum across the group, excluding all observations for the focal player."""
    _, group = groups(keys)
    _, own = groups(zip(group, players))
    return summed(group, values)[group] - summed(own, values)[own]


def profiles(cells, role):
    players, contexts, venues = zip(*cells)
    years = [c[0] for c in contexts]
    x = np.asarray(list(cells.values()), dtype=float)
    attempts, legal, boundaries = x[:, :3].T
    denominators = np.column_stack((legal, legal, legal - boundaries, legal, attempts))
    stats = np.column_stack((x[:, 2:7], denominators))
    pool = peers(contexts, players, stats)
    fallback = peers(years, players, stats)
    num, den = np.split(pool, 2, axis=1)
    back_num, back_den = np.split(fallback, 2, axis=1)
    expected = np.where(den > 0, num, back_num) / np.maximum(
        1, np.where(den > 0, den, back_den)
    )
    residual = x[:, 2:7] - expected * denominators
    venue_num, venue_den = np.split(
        peers(venues, players, np.column_stack((residual, denominators))), 2, axis=1
    )
    adjusted = residual - denominators * venue_num / (venue_den + PRIOR_BALLS)
    keys, index = groups(zip(players, years))
    counts = summed(index, np.column_stack((denominators, legal, legal)))
    totals = summed(index, np.column_stack((adjusted, x[:, 7:9])))
    if role == "bowl":
        totals[:, 0] *= -1
    rates = totals / np.maximum(1, counts)
    if np.any(counts[counts[:, 0] >= 60] == 0):
        raise ValueError("Undefined component for eligible player")
    return {
        k: (int(counts[i, 0]), rates[i]) for k, i in keys.items() if counts[i, 0] >= 60
    }


def pairs(profiles, lag):
    return [(p, y) for p, y in sorted(profiles) if (p, y - lag) in profiles]


def correlation(x, y):
    x = x - x.mean(axis=0)
    y = y - y.mean(axis=0)
    return (x * y).sum(axis=0) / np.sqrt((x * x).sum(axis=0) * (y * y).sum(axis=0))


def primary(x, y, players):
    # One multiplicity for every overlapping pair belonging to the same player.
    ids, index = groups(players)
    rng = np.random.default_rng(42)
    draws = []
    for _ in range(5000):
        weights = np.bincount(rng.integers(len(ids), size=len(ids)), minlength=len(ids))
        sample = np.repeat(np.arange(len(index)), weights[index])
        a, b = correlation(x[sample, :2], y[sample, :2])
        draws.append(a - b)
    a, b = correlation(x[:, :2], y[:, :2])
    return dict(delta=a - b, ci95=np.quantile(draws, [0.025, 0.975]).tolist())


def matrix(profile, role, ipl):
    result = {}
    for lag in (1, 2, 3):
        keys = pairs(profile, lag)
        x = np.stack([profile[p, y - lag][1] for p, y in keys])
        y = np.stack([profile[k][1] for k in keys])
        players = [p for p, _ in keys]
        rates = dict(zip(RATES, correlation(x, y), strict=True))
        if role == "bat":
            rates.pop("illegal")
        result[lag] = dict(pairs=len(keys), players=len(set(players)), rates=rates)
        if ipl and role == "bowl" and lag == 1:
            result[lag]["contrast"] = primary(x, y, players)
    return result


def coverage(profile, role, activity, gaps):
    rows = [(p, y, activity[role, p, y]) for p, y in pairs(profile, 1) if y in gaps]
    values = np.array([n for _, _, n in rows])
    return (
        dict(
            n=len(rows),
            median=float(np.median(values)),
            any=int(sum(values > 0)),
            at60=int(sum(values >= 60)),
            at300=int(sum(values >= 300)),
        ),
        rows,
    )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, default=Path("persistence-results"))
    out = parser.parse_args().out
    if out.exists():
        raise FileExistsError(out)
    gaps = windows(matches("ipl"))
    activity, seen = Counter(), set()
    report, ipl, records = {}, {}, []
    for league in FILES:
        cells, counts = collect(league, gaps, activity, seen)
        report[league] = dict(seasons=counts)
        for role in ROLES:
            profile = profiles(cells.pop(role), role)
            report[league][role] = matrix(profile, role, league == "ipl")
            if league == "ipl":
                ipl[role] = profile
            records.extend(
                (league, role, p, y, n, *rates)
                for (p, y), (n, rates) in profile.items()
            )
        print(league, report[league]["bowl"][1], flush=True)
    gap_rows = {}
    report["gap"] = {}
    for role in ROLES:
        report["gap"][role], gap_rows[role] = coverage(ipl[role], role, activity, gaps)
    print(report["gap"])
    files = [
        *FILES.values(),
        "player_persistence.py",
        "eras.py",
        "over_data.py",
        "cricket.py",
        "venue.py",
        "study_io.py",
    ]
    manifest = {str(f): sha256(f) for f in files}
    out.mkdir(parents=True, exist_ok=False)
    for name, obj in (
        ("metrics", report),
        ("profiles", records),
        ("gap", gap_rows),
        ("manifest", manifest),
    ):
        (out / (name + ".json")).write_text(json.dumps(obj, allow_nan=False) + "\n")


if __name__ == "__main__":
    main()
