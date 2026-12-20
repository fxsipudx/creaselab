import heapq
from datetime import date, datetime

import numpy as np

from cricket import Ratings, fixture, team
from resource_value import Resource, added, prices, transitions

MODES = ("fixed", "constant", "dynamic")


def replay(matches, target=None):
    def asday(d):
        if isinstance(d, str):
            return date.fromisoformat(d[:10])
        return d.date() if isinstance(d, datetime) else d

    ratings = {key: Ratings() for key in MODES}
    resource, heap, rows, audits = Resource(), [], [], {}
    counts = np.zeros((121, 10), dtype=int)
    seq, season, innings = 0, None, 0
    V, global_average = None, 0.0

    def complete(tr):
        if not tr:
            return False
        b, w, legal, out, _ = tr[-1]
        return b - legal == 0 or w + out == 10

    def release(start):
        nonlocal innings
        while heap and heap[0][0] < start:
            _, _, m, f, winner, tr, scheduled = heapq.heappop(heap)
            for key in MODES:
                ratings[key].update(m, f, winner, prices=scheduled[key])
            resource.update(tr)
            for b, w, legal, out, runs in tr:
                counts[b - legal, w] += 1
            innings += bool(complete(tr))

    def prepare(start):
        nonlocal season, V, global_average
        release(start)
        if start.year == season:
            return
        season = start.year
        V = np.array(resource.table(), dtype=float, copy=True)
        total, cost = counts.sum(), V[:, :10] - V[:, 1:]
        global_average = float((counts * cost).sum() / total) if total else 0.0
        audits[season] = {
            "through": ratings["fixed"].through,
            "n": innings,
            "V_start": float(V[120, 0]),
            "global_average": global_average,
            "V": V.tolist(),
        }

    def verify(tr):
        if complete(tr):
            total_runs = sum(ball[4] for ball in tr)
            value = float(np.asarray(added(tr, V), dtype=float).sum())
            if abs(value - (total_runs - float(V[120, 0]))) > 1e-7:
                raise AssertionError("added does not telescope")

    def schedule(tr, year):
        if tr:
            verify(tr)
        if not tr or year < 2010:
            return {key: None for key in MODES}
        return {
            "fixed": None,
            "constant": [global_average] * len(tr),
            "dynamic": prices(tr, V),
        }

    def make_row(f):
        base = ratings["fixed"]
        row = {
            "date": f["date"],
            "through": base.through,
            "teams": f["teams"],
            "elo": base.prob(*f["teams"]),
        }
        row.update(
            {key: np.array(ratings[key].features(f, True), copy=True) for key in MODES}
        )
        return row

    cutoff = asday(target["date"]) if target is not None else None
    for mid, m in matches:
        info = m["info"]
        start = asday(info["dates"][0])
        if cutoff is not None and start >= cutoff:
            break
        end = asday(info["dates"][-1])
        if cutoff and start < cutoff <= end:
            continue
        prepare(start)
        f = fixture(m)
        outcome = info.get("outcome", {})
        winner = team(outcome.get("winner") or outcome.get("eliminator"))
        if winner is not None:
            row = make_row(f)
            row.update(id=mid, y=int(winner == f["teams"][0]))
            rows.append(row)
        tr = transitions(m)
        heapq.heappush(heap, (end, seq, m, f, winner, tr, schedule(tr, start.year)))
        seq += 1

    query = None
    if target is not None:
        prepare(cutoff)
        query = make_row(target)
    return rows, query, audits
