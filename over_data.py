"""Pre-over candidate sets and prefix-only features."""

from collections import Counter, defaultdict

import numpy as np

from replay_clock import chronological


CREDIT = {"bowled", "caught", "caught and bowled", "lbw", "hit wicket", "stumped"}


def charge(ball):
    extras = ball.get("extras", {})
    runs = ball["runs"]["batter"] + extras.get("wides", 0) + extras.get("noballs", 0)
    return runs, sum(w["kind"] in CREDIT for w in ball.get("wickets", []))


def phase(n):
    return 0 if n < 6 else 1 if n < 15 else 2


class History:
    def __init__(self):
        self.usage = Counter()
        self.phases = defaultdict(lambda: np.zeros(3))
        self.pairs = defaultdict(lambda: np.zeros(3))

    def update(self, m):
        ids = m["info"]["registry"]["people"]
        for inn in m["innings"]:
            if inn.get("super_over"):
                continue
            for n, o in enumerate(inn["overs"]):
                for b in o["deliveries"]:
                    p = ids[b["bowler"]]
                    event = (1, *charge(b))
                    self.usage[p, n] += 1
                    self.phases[p, phase(n)] += event
                    self.pairs[p, ids[b["batter"]]] += event


def rates(stat, prior):
    balls, runs, wickets = stat
    return [
        (runs - 1.35 * balls) / (balls + prior),
        (wickets - 0.05 * balls) / (balls + prior),
    ]


def candidates(spells, last):
    return sorted(
        p for p, overs in spells.items() if p not in last and len(overs) < 4
    ) + [None]


def snapshot(n, target, score, lost, pair, faced, spells, last, live, hist):
    players = candidates(spells, last)
    left = 20 - n
    need = 0 if target is None else target - score
    state = [
        float(target is not None),
        score / (6 * n),
        lost,
        lost**2,
        need,
        need / left,
        min(need, 12),
        need / left * lost,
        len(pair),
        *sorted([faced[p] for p in pair] + [0] * (2 - len(pair))),
        *(int(n == j) for j in range(6, 20)),
    ]
    rows = []
    for p in players:
        used = spells.get(p, [])
        rest = n - 1 - used[-1] if used else 0
        count = hist.phases[p, phase(n)][0]
        role = count / (30 + sum(hist.phases[p, j][0] for j in range(3)))
        base = [
            int(p is None),
            int(p is None) * left,
            int(p is None) * len(spells),
            len(used),
            int(rest == 1),
            np.log1p(count),
        ]
        live_rates = rates(live[p], 12)
        skill = rates(hist.phases[p, phase(n)], 100)
        meetings = sum((hist.pairs[p, b] for b in pair), np.zeros(3))
        matchup = [np.log1p(meetings[0]), *rates(meetings, 30)]
        detail = [
            rest,
            rest**2,
            role,
            np.log1p(hist.usage[p, n]),
            *live_rates,
            *skill,
        ]
        rows.append(base + detail + matchup)
    return players, np.array(state), np.array(rows)


def outcome(deliveries, ids, players):
    """Only the starter's charges count if the over was split."""
    actual = ids[deliveries[0]["bowler"]]
    label = players.index(actual) if actual in players else len(players) - 1
    runs, wickets = np.sum(
        [charge(b) for b in deliveries if ids[b["bowler"]] == actual], axis=0
    )
    return label, float(runs), int(wickets > 0)


def examples(mid, m, hist):
    info = m["info"]
    ids = info["registry"]["people"]
    target = None
    for i, inn in enumerate(m["innings"]):
        if i > 1 or inn.get("super_over"):
            break
        spells = defaultdict(list)
        live = defaultdict(lambda: np.zeros(3))
        faced = Counter()
        pair = []
        last = set()
        lost = 0
        score = inn.get("penalty_runs", {}).get("pre", 0)
        for n, o in enumerate(inn["overs"]):
            deliveries = o["deliveries"]
            if 6 <= n < 20:
                players, state, x = snapshot(
                    n, target, score, lost, pair, faced, spells, last, live, hist
                )
                yield (mid, i, n), state, x, *outcome(deliveries, ids, players)
            last = set()
            for b in deliveries:
                p = ids[b["bowler"]]
                if p not in last:
                    spells[p].append(n)
                    last.add(p)
                live[p] += (1, *charge(b))
                score += b["runs"]["total"]
                faced[ids[b["batter"]]] += int("wides" not in b.get("extras", {}))
                lost += sum(
                    w["kind"] not in ("retired hurt", "retired not out")
                    for w in b.get("wickets", [])
                )
            final = deliveries[-1]
            gone = {w["player_out"] for w in final.get("wickets", [])}
            pair = [
                ids[final[k]] for k in ("batter", "non_striker") if final[k] not in gone
            ]
        target = score + inn.get("penalty_runs", {}).get("post", 0) + 1


def stream(matches):
    hist = History()
    for mid, m in chronological(matches, hist.update):
        dates = m["info"]["dates"]
        if dates[0][:4] != dates[-1][:4]:
            raise ValueError("Cross-year match")
        for row in examples(mid, m, hist):
            yield (int(dates[0][:4]), *row)
