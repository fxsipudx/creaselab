from datetime import date
from math import log1p

import numpy as np


def _role(meta, pid):
    role = str(meta[pid].get("role", ""))
    return role == "Wicketkeeper", role == "Bowler" or "all-rounder" in role.lower()


def _group(meta, pid):
    keeper, bowling = _role(meta, pid)
    return "keeper" if keeper else "bowling option" if bowling else "batter"


def _overseas(meta, pid):
    return int(bool(meta[pid].get("overseas", False)))


def _better(candidate, current):
    return (
        current is None
        or candidate[0] > current[0]
        or (candidate[0] == current[0] and candidate[1] < current[1])
    )


def select(players, meta, scores):
    dp = {(0, 0, 0, 0): (0.0, ())}
    for pid in sorted(players):
        keeper, bowling = _role(meta, pid)
        overseas, score = _overseas(meta, pid), float(scores[pid])
        for (count, foreign, has_keep, options), (total, chosen) in list(dp.items()):
            if count == 11 or foreign + overseas > 4:
                continue
            state = (
                count + 1,
                foreign + overseas,
                has_keep | int(keeper),
                min(5, options + int(bowling)),
            )
            candidate = (total + score, chosen + (pid,))
            if _better(candidate, dp.get(state)):
                dp[state] = candidate
    best = None
    for (count, _, has_keep, options), candidate in dp.items():
        if count == 11 and has_keep and options == 5 and _better(candidate, best):
            best = candidate
    if best is None:
        raise ValueError("infeasible")
    return list(best[1])


def project(squads, ratings, day, team, unavailable=()):
    ordinal = date.fromisoformat(day).toordinal()
    players = set(squads.candidates(day, team)) - set(unavailable)
    meta = squads.meta
    recent = list(squads.recent(day, team))[:5]
    rates, selection = {}, {}
    for pid in players:
        v = np.asarray(ratings.stats(pid, ordinal), dtype=float)
        rates[pid] = v[:, :, 1] / (100.0 + v[:, :, 0])
        starts = sum(w for xi, w in zip(recent, (6, 3, 2, 1, 0.5)) if pid in xi)
        last = 1 if pid in ratings.last.get(team, []) else 0
        selection[pid] = log1p(float(v[:, :, 0].sum())) + starts + last
    xi = select(players, meta, selection)
    bat_mean = {pid: float(rates[pid][0].mean()) for pid in players}
    bowl_mean = {pid: float(rates[pid][1].mean()) for pid in players}
    value = {pid: 16.0 * bat_mean[pid] + 20.0 * bowl_mean[pid] for pid in players}
    xi_set = set(xi)
    overseas = sum(_overseas(meta, pid) for pid in xi)
    above = {}
    for pid in xi:
        bench = [
            other
            for other in players - xi_set
            if _group(meta, other) == _group(meta, pid)
            and overseas - _overseas(meta, pid) + _overseas(meta, other) <= 4
        ]
        above[pid] = (
            None
            if not bench
            else float(value[pid] - max(value[other] for other in bench))
        )
    total = sum((rates[pid] for pid in xi), np.zeros((2, 3)))
    batting = sorted((bat_mean[pid] for pid in xi), reverse=True)
    bowling = sorted((bowl_mean[pid] for pid in xi), reverse=True)
    gaps = [gap for gap in above.values() if gap is not None]
    retained = squads.retained(day, team)
    if hasattr(retained, "item"):
        retained = retained.item()
    features = [float(x) for x in total.flatten()] + [
        float(sum(batting[5:8])),
        float(sum(bowling[:5])),
        float(sum(gaps) / len(gaps)) if gaps else 0.0,
        retained,
    ]
    return {
        "xi": xi,
        "names": [meta[pid]["name"] for pid in xi],
        "above_backup": above,
        "features": features,
    }
