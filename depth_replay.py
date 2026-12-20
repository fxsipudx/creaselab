import heapq

import cricket
from depth_ratings import RatingHistory, contributions, placebo
from progression_data import events
from depth_features import augment


def _dates(m):
    dates = m["info"]["dates"]
    return str(min(dates)), str(max(dates))


def context(m, xi):
    active = {t: set(players) for t, players in xi.items()}
    registry = m["info"]["registry"]["people"]
    seen, stats, inning = set(), {}, None

    for i, over, b in cricket.balls(m):
        if i > 1:
            break
        if i != inning:
            inning = i
            seen, stats = set(), {}
            batting = cricket.team(m["innings"][i]["team"])

        replacements = (b.get("replacements") or {}).get("match", [])
        for r in replacements:
            side = cricket.team(r["team"])
            if (
                registry[r["out"]] not in active[side]
                or registry[r["in"]] in active[side]
            ):
                raise ValueError("inconsistent substitution")
            active[side].remove(registry[r["out"]])
            active[side].add(registry[r["in"]])

        batter, partner = registry[b["batter"]], registry[b["non_striker"]]
        if batter not in active[batting] or partner not in active[batting]:
            raise ValueError("current pair is not in the active XI")

        seen.update((batter, partner))
        partner_faced, partner_runs = stats.get(partner, (0, 0))
        waiting = tuple(sorted(active[batting] - seen))

        yield partner, partner_faced, partner_runs, waiting, over, b["runs"]["total"]

        current = stats.setdefault(batter, [0, 0])
        current[1] += b["runs"]["batter"]
        if "wides" not in (b.get("extras") or {}):
            current[0] += 1


def build(matches, seed=42):
    rows, skipped, pending, seq = [], {}, [], 0
    history = RatingHistory()
    items = matches.items() if hasattr(matches, "items") else matches

    for mid, m in sorted(items, key=lambda x: (_dates(x[1])[0], str(x[0]))):
        start, end = _dates(m)
        while pending and pending[0][0] < start:
            completed_end, _, completed = heapq.heappop(pending)
            history.update(completed_end, completed)

        try:
            xi = cricket.fixture(m)["xi"]
            if len(set().union(*xi.values())) != 22:
                raise ValueError("overlapping XIs")
            contexts = list(context(m, xi))
        except ValueError as exc:
            skipped[mid] = str(exc)
            continue

        if 2016 <= int(start[:4]) <= 2026:
            profiles = history.profiles(start)
            shuffled = placebo(profiles, seed + int(start.replace("-", "")))
            # An adjusted chase is omitted by events; its first innings is retained.
            for j, row in enumerate(events(mid, m)):
                extra = contexts[j]
                rows.append(augment(row, extra, profiles, shuffled))

        heapq.heappush(pending, (end, seq, list(contributions(m, xi))))
        seq += 1

    return rows, skipped
