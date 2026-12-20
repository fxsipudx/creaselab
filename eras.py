"""Point-in-time delivery distributions for the post-toss simulator."""

import heapq
import json
import zipfile
from collections import defaultdict
from contextlib import ExitStack
from datetime import date
from pathlib import Path

import numpy as np

from cricket import balls


LEAGUES = ("ipl", "sma", "bbl", "psl", "cpl", "t20s_male")
FILES = {name: Path(f"{name}_json.zip") for name in LEAGUES}
# Dot, one, two, three, four, five, six+, dismissal, illegal extra.
PRIOR = np.array([30., 37., 7., 1., 11., .2, 5., 5., 4.])


def regime(day):
    year = int(day[:4])
    return 2025 if year >= 2025 else 2024 if year == 2024 else 2023 if year == 2023 else 0


def events():
    """Read one match at a time; release only after the last day of play."""
    with ExitStack() as stack:
        files = {k: stack.enter_context(zipfile.ZipFile(v)) for k, v in FILES.items()}
        index, seen = [], set()
        for k, archive in files.items():
            for line in archive.read("README.txt").decode().splitlines():
                fields = line.split(" - ", 5)
                if len(fields) != 6 or not fields[4].isdigit():
                    continue
                day, mid = fields[0], fields[4]
                if mid in seen:
                    raise ValueError(f"Duplicate match {mid}")
                seen.add(mid)
                index.append((day, mid, k))
        if len(index) != sum(n.endswith(".json") for z in files.values() for n in z.namelist()):
            raise ValueError("Cricsheet archive index incomplete")
        pending = []
        for day, mid, k in sorted(index):
            while pending and pending[0][0] < day:
                yield "update", heapq.heappop(pending)
            match = json.loads(files[k].read(mid + ".json"))
            dates = match["info"]["dates"]
            if dates[0] != day:
                raise ValueError(mid)
            if k == "ipl":
                yield "forecast", (day, mid, k, match)
            heapq.heappush(pending, (dates[-1], mid, k, match))
        while pending:
            yield "update", heapq.heappop(pending)


def outcome(ball):
    if any(w["kind"] != "retired hurt" for w in ball.get("wickets", [])):
        return 7
    if {"wides", "noballs"}.intersection(ball.get("extras", {})):
        return 8
    return min(ball["runs"]["total"], 6)


class Pool:
    def __init__(self):
        self.players = {}
        self.counts = defaultdict(lambda: np.zeros((2, 3, 9)))
        self.through = ""

    def update(self, day, league, match):
        if day < self.through:
            raise ValueError("Nonchronological update")
        self.through = day
        stamp = date.fromisoformat(day).toordinal()
        people = match["info"]["registry"]["people"]
        population = self.counts[league]
        era = self.counts[regime(day)] if league == "ipl" else None
        for inn, over, ball in balls(match):
            phase = 0 if over < 6 else 1 if over < 15 else 2
            event = outcome(ball)
            population[inn, phase, event] += 1
            if era is not None:
                era[inn, phase, event] += 1
            for role, name in enumerate(("batter", "bowler")):
                key = (people[ball[name]], league)
                if key not in self.players:
                    self.players[key] = stamp, np.zeros((2, 3, 9))
                previous, counts = self.players[key]
                if stamp != previous:
                    counts *= .5 ** ((stamp - previous) / 540)
                    self.players[key] = stamp, counts
                counts[role, phase, event] += 1

    def distributions(self, f, rules=True, cross=True):
        if self.through >= f["date"]:
            raise ValueError("History crosses forecast cutoff")
        stamp = date.fromisoformat(f["date"]).toordinal()
        leagues = LEAGUES if cross else ("ipl",)
        means = {k: normalize(self.counts[k].sum(axis=0) + PRIOR) for k in leagues}
        base = normalize(self.counts["ipl"] + PRIOR)
        if rules:
            base = normalize(self.counts[regime(f["date"])] + 1500 * base)

        def player(pid):
            total = np.zeros((2, 3, 9))
            for league in leagues:
                if (pid, league) not in self.players:
                    continue
                last, counts = self.players[pid, league]
                exposure = counts * .5 ** ((stamp - last) / 540)
                if league != "ipl":
                    # Transfer relative performance rather than the league's scoring rate.
                    exposure = .2 * exposure * means["ipl"] / means[league]
                total += exposure
            # Empirical Bayes Dirichlet prior centred on the IPL phase distribution.
            ratio = normalize(total + 160 * means["ipl"]) / means["ipl"]
            return ratio, total.sum(axis=-1)

        squads = {}
        for t in f["teams"]:
            squad = [player(pid) for pid in sorted(f["xi"][t])]
            squads[t] = tuple(np.stack(parts) for parts in zip(*squad))
        return base, squads


def normalize(values):
    return values / values.sum(axis=-1, keepdims=True)
