"""Diagnostic conditional on observed zone, not a pre-delivery forecast."""
import json, math
from collections import Counter
from cricket import load, balls
from shot_labels import load_labels
from shot_features import _zone

SOURCES = (("control", 4), ("ctrl", 5))


def loss(y, p):
    p = min(max(p, 0.001), 0.999)
    return -(y * math.log(p) + (1 - y) * math.log(1 - p))


def pack(n, base, prior):
    f = lambda x: x / n if n else None
    return {
        "n": n,
        "mean_log_loss_group": f(base),
        "mean_log_loss_group_plus_prior": f(prior),
        "difference_group_minus_group_plus_prior": f(base - prior),
    }


def evaluate(train, test, k):
    cnt, tot, res, rn = Counter(), Counter(), Counter(), Counter()
    for r in train:
        key = (r[2], r[3])
        cnt[key] += 1
        tot[key] += r[k]

    def mean(z, p):
        return (tot[(z, p)] + 1) / (cnt[(z, p)] + 2)

    for r in train:
        key = (r[1], r[2])
        res[key] += r[k] - mean(r[2], r[3])
        rn[key] += 1
    base = prior = 0.0
    for r in test:
        mu, key = mean(r[2], r[3]), (r[1], r[2])
        base += loss(r[k], mu)
        prior += loss(r[k], mu + res[key] / (rn[key] + 60))
    return len(test), base, prior


if __name__ == "__main__":
    matches = load("ipl_json.zip")
    labels = load_labels(matches)
    data = []
    for mid, m in matches:
        year = int(m["info"]["dates"][0][:4])
        if not 2019 <= year <= 2024:
            continue
        people = m["info"]["registry"]["people"]
        ordinal = Counter()
        for i, over, b in balls(m):
            ordinal[(i, over)] += 1
            lab = labels.get((mid, i + 1, over + 1, ordinal[(i, over)]), {})
            extras = b.get("extras", {})
            if "wides" in extras or "noballs" in extras:
                continue
            line, length, shot = lab.get("line"), lab.get("length"), lab.get("shot")
            c1, c2 = lab.get("control"), lab.get("ctrl")
            blank = lambda v: v is None or (isinstance(v, str) and not v.strip())
            if any(map(blank, (line, length, shot))):
                continue
            if c1 not in ("0", "1") or c2 not in ("0", "1"):
                continue
            phase = 0 if over < 6 else 1 if over < 15 else 2
            data.append(
                (
                    year,
                    people[b["batter"]],
                    _zone(line, length),
                    phase,
                    int(c1),
                    int(c2),
                )
            )

    out = {"by_year": {}, "overall": {}}
    totals = {s: [0, 0.0, 0.0] for s, _ in SOURCES}
    for year in range(2021, 2025):
        train = [r for r in data if r[0] < year]
        test = [r for r in data if r[0] == year]
        row = {}
        for source, k in SOURCES:
            stat = evaluate(train, test, k)
            row[source] = pack(*stat)
            for j, x in enumerate(stat):
                totals[source][j] += x
        out["by_year"][str(year)] = row
    for source, _ in SOURCES:
        out["overall"][source] = pack(*totals[source])
    print(json.dumps(out, indent=2, sort_keys=True))
