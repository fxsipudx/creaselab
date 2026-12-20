import csv, collections
from cricket import team


def load_labels(matches):
    with open(".local_verified_shots.csv", newline="") as f:
        verified = list(csv.DictReader(f))
    vkeys = [
        (r["id"], int(r["inns"]), int(r["over"]), int(r["ball"])) for r in verified
    ]
    vcounts = collections.Counter(vkeys)
    labels = {}
    for r, key in zip(verified, vkeys):
        if vcounts[key] == 1:
            labels[key] = dict(r)

    groups = collections.defaultdict(list)
    with open(".local_ipl_labels.csv", newline="") as f:
        for r in csv.DictReader(f):
            groups[r["fixtureId"]].append(r)

    meta = {}
    for mid, m in matches:
        info = m["info"]
        meta[mid] = (
            m,
            set(map(str, info.get("dates", []))),
            frozenset(team(t.strip()) for t in info.get("teams", [])),
        )

    lookup = collections.defaultdict(set)
    for mid, (_, dates, ts) in meta.items():
        for d in dates:
            lookup[d, ts].add(mid)
    chosen = {}
    for fixture, rows in groups.items():
        candidates = set()
        for r in rows:
            date = (r["matchDate"] or "").strip()
            if not date:
                continue
            sides = frozenset((team(r["team1"].strip()), team(r["team2"].strip())))
            candidates.update(lookup[date, sides])
        if len(candidates) == 1:
            chosen[fixture] = next(iter(candidates))

    fixture_counts = collections.Counter(chosen.values())
    for fixture, mid in chosen.items():
        if fixture_counts[mid] != 1:
            continue
        rows = groups[fixture]
        keys = [(int(r["inns"]), int(r["over"]), int(r["ball"])) for r in rows]
        kcounts = collections.Counter(keys)
        innings = [x for x in meta[mid][0]["innings"] if not x.get("super_over")][:2]
        balls = {}
        for ino, inn in enumerate(innings, 1):
            for over in inn["overs"]:
                for bno, ball in enumerate(over["deliveries"], 1):
                    balls[(ino, over["over"] + 1, bno)] = (inn, ball)

        for r, key in zip(rows, keys):
            if kcounts[key] != 1:
                continue
            label_key = (mid,) + key
            if label_key not in labels or key not in balls:
                continue
            inn, ball = balls[key]
            if team(r["battingTeam"].strip()) != team(inn["team"].strip()):
                continue
            if not all((r[x] or "").strip() for x in ("runs", "runs_scored", "extras")):
                continue
            try:
                got = (float(r["runs"]), float(r["runs_scored"]), float(r["extras"]))
            except ValueError:
                continue
            runs = ball["runs"]
            want = (float(runs["total"]), float(runs["batter"]), float(runs["extras"]))
            if got != want:
                continue
            labels[label_key].update(
                variation=r["variation"],
                foot=r["foot"],
                contact=r["control"],
                ctrl=r["ctrl"],
            )
    return labels
