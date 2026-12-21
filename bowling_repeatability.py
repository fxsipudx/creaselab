"""Within-league, dated first-N bowling histories and disjoint future blocks."""

import json
from collections import defaultdict
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path
from typing import NamedTuple

import numpy as np
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from threadpoolctl import threadpool_limits

from cricket import balls, load
from over_data import charge, phase
from over_scenarios import History
from replay_clock import chronological
from scoreboard import LEAGUES


THRESHOLDS = (30, 60, 120, 240, 480)
MODELS = ("phase", "role", "raw", "fixed", "learned")
FOLLOW = timedelta(days=365)


class Attempt(NamedTuple):
    start: date
    end: date
    mid: str
    over: int
    innings: int
    residual: tuple


@dataclass
class Block:
    league: str
    player: str
    day: date
    n: int
    role: np.ndarray
    past: np.ndarray
    count: int
    target: np.ndarray | None
    settled: date | None
    later: np.ndarray | None
    later_count: int
    censored: bool


def careers(matches):
    h = History()
    records = defaultdict(list)
    for mid, m in chronological(matches, h.update):
        h.prepare(m)
        norms = h.pending[id(m)]
        info = m["info"]
        start, end = map(date.fromisoformat, (info["dates"][0], info["dates"][-1]))
        for inn, over, b in balls(m):
            p = info["registry"]["people"][b["bowler"]]
            history = records[p]
            if not p or (
                history and history[-1].mid != mid and history[-1].end >= start
            ):
                raise ValueError("Missing identity or ambiguous match order")
            r, w = charge(b)
            a, c = norms[phase(over)]
            history.append(Attempt(start, end, mid, over, inn, (r - a, w - c)))
    return records, max(date.fromisoformat(m["info"]["dates"][-1]) for _, m in matches)


def average(events):
    return np.mean([v.residual for v in events], axis=0) if events else None


def landmark(league, player, events, n, archive_end):
    prefix = events[:n]
    last = prefix[-1]
    deadline = last.start + FOLLOW
    role = np.r_[
        np.bincount([phase(a.over) for a in prefix], minlength=3) / n,
        np.mean([a.innings for a in prefix]),
        np.log1p(len({a.mid for a in prefix})),
        np.log1p((last.start - prefix[0].start).days),
        np.mean([a.over for a in prefix]),
    ]
    future = [a for a in events[n:] if a.end <= deadline]
    direct = future[:60]
    later = [a for a in future if a.mid != last.mid][:60]
    return Block(
        league,
        player,
        last.start,
        n,
        role,
        average(prefix),
        len(direct),
        average(direct),
        direct[-1].end if len(direct) == 60 else None,
        average(later) if len(later) == 60 else None,
        len(later),
        deadline > archive_end,
    )


def cohorts(matches, league):
    records, end = careers(matches)
    blocks = defaultdict(list)
    for player, events in records.items():
        for n in THRESHOLDS:
            if len(events) >= n:
                blocks[str(n)].append(landmark(league, player, events, n, end))
        for band, name in ((1, "middle"), (2, "death")):
            subset = [a for a in events if phase(a.over) == band]
            if len(subset) >= 60:
                blocks[name].append(landmark(league, player, subset, 60, end))
    return blocks


def fold(blocks, year):
    """The landmark year is not sufficient: target settlement gates training."""
    test = [b for b in blocks if b.day.year == year and not b.censored]
    train = [b for b in blocks if b.settled and b.settled < date(year, 1, 1)]
    if not test:
        return []
    n = test[0].n
    fixed = n / (100 + n)
    if len(train) < 10:
        expected = np.zeros((len(test), 4))
        slope = np.full(2, fixed)
    else:
        x = np.stack([b.role for b in train])
        y = np.stack([np.r_[b.past, b.target] for b in train])
        model = make_pipeline(StandardScaler(), Ridge(alpha=10)).fit(x, y)
        expected = model.predict(np.stack([b.role for b in test]))
        past, future = np.split(y - model.predict(x), 2, axis=1)
        slope = ((past * future).sum(0) / np.maximum((past**2).sum(0), 1e-12)).clip(
            0, 1
        )
    results = []
    for b, e in zip(test, expected, strict=True):
        role = e[2:]
        signal = b.past - e[:2]
        predictions = np.stack(
            [
                np.zeros(2),
                role,
                role + signal,
                role + fixed * signal,
                role + slope * signal,
            ]
        )
        results.append((b, predictions, slope, len(train)))
    return results


def contrast(errors, ids, comparisons=(1, 3)):
    # Collapse within-ID contributions, retaining equal player-league weight.
    _, index, counts = np.unique(ids, return_inverse=True, return_counts=True)
    d = errors[:, -1:] - errors[:, comparisons]
    sums = np.zeros((len(counts), *d.shape[1:]))
    np.add.at(sums, index, d)
    rng = np.random.default_rng(42)
    samples = []
    for _ in range(20):
        draws = rng.multinomial(
            len(counts), np.full(len(counts), 1 / len(counts)), size=500
        )
        samples.append(
            (draws @ sums.reshape(len(counts), -1)) / (draws @ counts)[:, None]
        )
    lo, hi = np.quantile(np.vstack(samples), [0.025, 0.975], axis=0).reshape(
        2, *d.shape[1:]
    )
    return dict(change=d.mean(axis=0).tolist(), low=lo.tolist(), high=hi.tolist())


def score(rows, later=False, intervals=False):
    if not rows:
        return None
    blocks, pred, slopes, sizes = zip(*rows)
    actual = np.stack([b.later if later else b.target for b in blocks])
    past = np.stack([b.past for b in blocks])
    pred = np.stack(pred)
    errors = (pred - actual[:, None, :]) ** 2
    ids = [b.player for b in blocks]
    result = dict(
        blocks=len(rows),
        players=len(set(ids)),
        fallback=sum(k < 10 for k in sizes),
        rmse=np.sqrt(errors.mean(axis=0)).tolist(),
        bias=(pred - actual[:, None, :]).mean(axis=0).tolist(),
        slope=np.mean(slopes, axis=0).tolist(),
    )
    center = past - past.mean(0)
    covariance = (center * (actual - actual.mean(0))).sum(0)
    denom = np.sqrt((center**2).sum(0) * ((actual - actual.mean(0)) ** 2).sum(0))
    result["correlation"] = [
        float(x / y) if y else None for x, y in zip(covariance, denom)
    ]
    if intervals:
        result.update(contrast(errors, ids))
        result["vs_phase"] = contrast(errors, ids, (0,))
        years = np.array([b.day.year for b in blocks])
        d = errors[:, -1:] - errors[:, [1, 3]]
        result["omit_year"] = {
            int(y): d[years != y].mean(axis=0).tolist()
            for y in np.unique(years)
            if np.any(years != y)
        }
    return result


def summarize(rows, censored, intervals=False):
    full = [r for r in rows if r[0].count == 60]
    separate = [r for r in full if r[0].later is not None]
    partial = [r for r in rows if 0 < r[0].count < 60]
    none = [r for r in rows if not r[0].count]
    selection = {}
    for name, group in (
        ("none", none),
        ("partial", partial),
        ("full", full),
        ("no_later_match", [r for r in rows if not r[0].later_count]),
        ("later_match", [r for r in rows if r[0].later_count]),
    ):
        selection[name] = dict(
            count=len(group),
            past=np.mean([b.past for b, *_ in group], axis=0).tolist()
            if group
            else None,
        )
    return dict(
        eligible=len(rows),
        censored=censored,
        selection=selection,
        full=score(full, intervals=intervals),
        any=score(full + partial, intervals=intervals),
        matched=score(separate),
        next_match=score(separate, later=True, intervals=intervals),
    )


def run():
    results = {}
    combined = defaultdict(list)
    censored = defaultdict(int)
    for league in LEAGUES:
        print(league, flush=True)
        league_report = {}
        for key, blocks in cohorts(load(f"{league}_json.zip"), league).items():
            years = sorted({b.day.year for b in blocks if b.day.year >= 2018})
            rows = [r for year in years for r in fold(blocks, year)]
            recent = sum(b.censored and b.day.year >= 2018 for b in blocks)
            league_report[key] = summarize(rows, recent)
            combined[key].extend(rows)
            censored[key] += recent
        results[league] = league_report
    pooled = {k: summarize(v, censored[k], True) for k, v in combined.items()}
    primary = pooled["60"]
    passed = all(
        primary["full"]["high"][j][0] < 0 and primary["next_match"]["change"][j][0] < 0
        for j in range(2)
    )
    return dict(models=MODELS, leagues=results, pooled=pooled, passed=passed)


if __name__ == "__main__":
    with threadpool_limits(1):
        report = run()
    Path("bowling-repeatability.json").write_text(
        json.dumps(report, allow_nan=False, indent=2) + "\n"
    )
    print(report["passed"])
