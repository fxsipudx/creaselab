"""Offline annual conditional-logit fit plus strictly pre-day history and chase index."""

import argparse
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
from threadpoolctl import threadpool_limits

from cricket import load
from over_data import CREDIT, History, stream
from over_study import fit_choice
from scoreboard_artifact import canonical, sha
from tactical_artifact import sources
from tactical_rules import PROFILES, profile
from tactical_stats import observation


def annual(matches, year):
    prior = [r for r in matches if r[1]["info"]["dates"][-1][:4] < str(year)]
    rows = list(stream(prior))
    if not rows:
        raise ValueError("No training history")
    blocks = [r[3] for r in rows]
    start = np.cumsum([0] + [len(x) for x in blocks[:-1]])
    with threadpool_limits(1):
        scaler, beta = fit_choice(
            np.vstack(blocks)[:, :17], start, start + np.array([r[4] for r in rows])
        )
    return dict(
        mean=scaler.mean_.tolist(),
        scale=scaler.scale_.tolist(),
        beta=beta.tolist(),
        training_through=max(m["info"]["dates"][-1] for _, m in prior),
    )


def compile_day(matches, league, day, archive_hash, params):
    rules = profile(league, day)
    hist = History()
    available = Counter()
    years = set()
    through = ""
    index = {str(n): [] for n in range(6, 20)}
    for _, m in matches:
        info = m["info"]
        if info["event"]["name"] != rules.event:
            raise ValueError("Wrong league archive")
        dates = info["dates"]
        if dates[-1] >= day:
            continue
        hist.update(m)
        through = max(through, dates[-1])
        if dates[0] < rules.history_from:
            continue
        season = str(info["season"])
        available[season] += 1
        years.add(int(dates[0][:4]))
        for n in range(6, 20):
            row = observation(rules, day, n, m)
            if row:
                index[str(n)].append([*row, season])
    usage = defaultdict(dict)
    for (p, i), count in hist.usage.items():
        usage[p][str(i)] = count
    phases = {p: [hist.phases[p, i].tolist() for i in range(3)] for p in usage}
    pairs = defaultdict(dict)
    for (p, h), v in hist.pairs.items():
        pairs[p][h] = v.tolist()
    return dict(
        schema="tactics-v1",
        league=league,
        day=day,
        through=through,
        rules=rules.version,
        archive_hash=archive_hash,
        code=sources(),
        credit=sorted(CREDIT),
        training_code={
            k: sha(Path(__file__).with_name(k).read_bytes())
            for k in (
                "compile_tactics.py",
                "over_study.py",
                "over_data.py",
                "cricket.py",
                "replay_clock.py",
            )
        },
        index=index,
        available=available,
        years=sorted(years),
        usage=usage,
        phases=phases,
        pairs=pairs,
        **params
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("league", choices=PROFILES)
    parser.add_argument("day")
    parser.add_argument("output", type=Path)
    parser.add_argument("--archive", type=Path)
    parser.add_argument("--allow-year-gap", action="store_true")
    args = parser.parse_args()
    profile(args.league, args.day)
    archive = args.archive or Path(args.league + "_json.zip")
    matches = load(archive)
    year = int(args.day[:4])
    params = annual(matches, year)
    if int(params["training_through"][:4]) != year - 1 and not args.allow_year_gap:
        parser.error("Missing preceding calendar year; review before --allow-year-gap")
    raw = canonical(
        compile_day(matches, args.league, args.day, sha(archive.read_bytes()), params)
    )
    with args.output.open("xb") as output:
        output.write(raw)
    print(sha(raw), args.output, len(raw))
