"""Descriptive next-over choice only. No player-specific treatment effects."""

from collections import Counter, defaultdict
from datetime import date

import numpy as np
from threadpoolctl import threadpool_limits

from cricket import load
from over_data import History, charge, snapshot, stream
from over_study import choice


def forecast(league, day, score, lost, target, overs, *, archive=None):
    """Use observed chase deliveries only; all player names must be registry IDs."""
    year = date.fromisoformat(day).year
    matches = [
        (mid, m)
        for mid, m in load(archive or f"{league}_json.zip")
        if m["info"]["dates"][-1] < day
    ]
    history = History()
    for _, m in sorted(matches, key=lambda item: item[1]["info"]["dates"][-1]):
        history.update(m)
    training = list(
        stream([(mid, m) for mid, m in matches if m["info"]["dates"][0][:4] < day[:4]])
    )
    if not training:
        raise ValueError("No previous annual training panel")
    faced = Counter()
    live = defaultdict(lambda: np.zeros(3))
    spells = defaultdict(list)
    runs = wickets = 0
    for i, deliveries in enumerate(overs):
        last = set()
        legal = 0
        for ball in deliveries:
            if legal == 6:
                raise ValueError("Extra delivery after completed over")
            pid = ball["bowler"]
            if pid not in last:
                spells[pid].append(i)
                last.add(pid)
            live[pid] += (1, *charge(ball))
            runs += ball["runs"]["total"]
            extras = ball.get("extras", {})
            legal += int(not {"wides", "noballs"}.intersection(extras))
            faced[ball["batter"]] += int("wides" not in extras)
            wickets += sum(
                w["kind"] not in ("retired hurt", "retired not out")
                for w in ball.get("wickets", [])
            )
        if legal != 6:
            raise ValueError("Need six legal deliveries per observed over")
    if (runs, wickets) != (score, lost):
        raise ValueError("Delivery prefix and chase state disagree")
    final = overs[-1][-1]
    gone = {w["player_out"] for w in final.get("wickets", [])}
    pair = [final[k] for k in ("batter", "non_striker") if final[k] not in gone]
    players, _, x = snapshot(
        len(overs), target, score, lost, pair, faced, spells, last, live, history
    )
    blocks = [r[3] for r in training] + [x]
    start = np.cumsum([0] + [len(b) for b in blocks[:-1]])
    labels = start[:-1] + np.array([r[4] for r in training])
    with threadpool_limits(1):
        p = choice(np.vstack(blocks)[:, :17], start, labels, len(training))
    return dict(
        training_before=year,
        history_before=day,
        probabilities={
            pid or "OTHER": float(v) for pid, v in zip(players, p, strict=True)
        },
    )
