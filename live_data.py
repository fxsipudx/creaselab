import numpy as np
from cricket import balls
from sequence_data import events
from delivery_data import dataset
from delivery_study import design
from live_types import LEVELS, FIELDS

OUTCOMES = ("dot", "rotate", "boundary", "wicket", "illegal")


def history_features(rows):
    lag = np.zeros((len(rows), 3 * len(OUTCOMES) + 1))
    mix = np.zeros((len(rows), sum(len(levels) for levels in LEVELS)))
    for i, row in enumerate(rows):
        recent = row["history"][-3:]
        for back, token in enumerate(reversed(recent)):
            if token[3] in OUTCOMES:
                lag[i, back * len(OUTCOMES) + OUTCOMES.index(token[3])] = 1.0
        if recent:
            lag[i, 3 * len(OUTCOMES)] = float(recent[-1][4] == row["bowler"])
        offset = 0
        for pos, (_field, cats) in enumerate(zip(FIELDS, LEVELS)):
            for token in recent:
                value = token[pos]
                if value != "?" and value in cats:
                    mix[i, offset + cats.index(value)] += 1.0
            offset += len(cats)
    return lag, mix


def build(matches, labels):
    rows = list(events(matches, labels))
    delivery_rows = [d for d in dataset(matches) if 2019 <= int(d["date"][:4]) <= 2024]
    source = (
        (mid, inn, over, b)
        for mid, m in matches
        if "2019" <= m["info"]["dates"][0][:4] <= "2024"
        for inn, over, b in balls(m)
    )
    for row, delivery, (mid, inn, over, b) in zip(
        rows, delivery_rows, source, strict=True
    ):
        if (
            (delivery["id"], delivery["bat"], delivery["bowl"], delivery["phase"])
            != (row["id"], row["batter"], row["bowler"], row["phase"])
            or (mid, inn, over) != (row["id"], row["inn"], row["over"])
            or delivery["through"] >= delivery["date"]
        ):
            raise ValueError(f"Invalid alignment or cutoff in {mid}")
        row["legal"] = not {"wides", "noballs"}.intersection(b.get("extras", {}))
    history = np.asarray(design(delivery_rows)["history"], dtype=float)
    state = np.asarray(
        [
            [s["score"], s["legal"], float(s["wickets"]), float(s["ball"])]
            for s in (r.get("state", r) for r in rows)
        ],
        dtype=float,
    )
    A = np.column_stack((history, state))
    lag, mix = history_features(rows)
    B = np.column_stack((A, lag))
    C = np.column_stack((B, mix))
    y = np.asarray([int(d["y"]) for d in delivery_rows], dtype=int)
    return rows, A, B, C, y
