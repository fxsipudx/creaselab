import heapq

import numpy as np

import delivery_data
from cricket import balls
from shot_features import History


def historical(matches, labels):
    hist = History()
    heap = []
    serial = 0
    for mid, match in matches:
        info = match["info"]
        day = info["dates"][0]
        completion = info["dates"][-1]
        people = info["registry"]["people"]
        while heap and heap[0][0] < day:
            end, _, records = heapq.heappop(heap)
            hist.update(end, records)
        records = []
        cache = {}
        ordinals = {}
        for innings, over, ball in balls(match):
            key = (innings, over)
            ordinals[key] = ordinals.get(key, 0) + 1
            ordinal = ordinals[key]
            bat = people[ball["batter"]]
            bowl = people[ball["bowler"]]
            pair = (bat, bowl)
            if pair not in cache:
                cache[pair] = hist.vector(day, bat, bowl)
            vec, n = cache[pair]
            yield mid, day, bat, bowl, hist.through, vec, n
            label_key = (mid, innings + 1, over + 1, ordinal)
            extras = ball.get("extras") or {}
            if (
                label_key in labels
                and "wides" not in extras
                and "noballs" not in extras
                and all(
                    labels[label_key].get(k, "").strip()
                    for k in ("line", "length", "shot")
                )
            ):
                record = (bat, bowl, ball["runs"]["batter"], labels[label_key])
                records.append(record)
        heapq.heappush(heap, (completion, serial, records))
        serial += 1


def build(matches, labels):
    rows = []
    vecs = []
    ns = []
    history = historical(matches, labels)
    dataset = delivery_data.dataset(matches)
    for item, row in zip(history, dataset, strict=True):
        mid, day, bat, bowl, through, vec, n = item
        if (mid, day, bat, bowl, through) != (
            row["id"],
            row["date"],
            row["bat"],
            row["bowl"],
            row["through"],
        ) or through >= day:
            raise ValueError((mid, day, bat, bowl, through))
        if 2019 <= int(str(day)[:4]) <= 2026:
            rows.append(row)
            vecs.append(vec)
            ns.append(n)
    return rows, np.stack(vecs), np.array(ns)
