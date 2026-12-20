from collections import defaultdict
import numpy as np
from cricket import balls, team

RETIRED = {"retired hurt", "retired not out", "retired out"}


def _person(people, x):
    x = x.get("name") if isinstance(x, dict) else x
    return None if x is None else str(people.get(x, x))


def contributions(m, xi):
    people = m["info"]["registry"]["people"]
    rec, belongs, ids = {}, {}, []

    def touch(pid, side):
        if pid not in rec:
            rec[pid] = [0, 0, 0, 0, 0]
            ids.append(pid)
        belongs.setdefault(pid, side)

    for side, players in xi.items():
        for pid in players:
            touch(str(pid), side)
    top, batted = defaultdict(list), set()
    for ball in balls(m):
        i, _, b = ball[:3]
        bat = team(m["innings"][i]["team"])
        batted.add(bat)
        for replacement in b.get("replacements", {}).get("match", []):
            touch(people[replacement["in"]], team(replacement["team"]))
        fld = next((t for t in xi if t != bat), None) if len(xi) == 2 else None
        participants = [
            (b.get("batter"), bat, 1),
            (b.get("non_striker"), bat, 1),
            (b.get("bowler"), fld, 0),
        ]
        for name, side, atbat in participants:
            pid = _person(people, name)
            if pid is None or side is None:
                continue
            touch(pid, side)
            if atbat and pid not in top[bat]:
                top[bat].append(pid)
        striker = _person(people, b.get("batter"))
        if striker is None:
            continue
        if not (b.get("extras") or {}).get("wides"):
            rec[striker][2] += 1
        rec[striker][3] += (b.get("runs") or {}).get("batter", 0)
        for w in b.get("wickets") or []:
            kind = w.get("kind", "").lower()
            if _person(people, w.get("player_out")) == striker and kind not in RETIRED:
                rec[striker][4] += 1
    first7 = {side: set(pids[:7]) for side, pids in top.items()}
    ans = []
    for pid in ids:
        vals, side = rec[pid], belongs.get(pid)
        vals[0] = int(side in batted)
        vals[1] = int(pid in first7.get(side, ()))
        ans.append((pid, *vals))
    return ans


def _addall(totals, records):
    for pid, *vals in records:
        total = totals.setdefault(str(pid), [0] * 5)
        for j, x in enumerate(vals):
            total[j] += x


class RatingHistory:
    def __init__(self):
        self.totals = {}
        self.through = ""

    def update(self, end, records):
        if end < self.through:
            raise ValueError("nonchronological rating update")
        _addall(self.totals, records)
        self.through = end

    def profiles(self, day):
        if day <= self.through:
            raise ValueError("rating cutoff violated")
        out = {}
        for pid, (appear, top7, n, runs, outs) in self.totals.items():
            out[pid] = (
                (top7 + 3.5) / (appear + 6),
                (runs - 1.25 * n) / (n + 100),
                (0.05 * n - outs) / (n + 100),
            )
        return out


def placebo(profiles, seed):
    rng = np.random.default_rng(seed)
    strata = {}
    for pid, prof in profiles.items():
        strata.setdefault(int(prof[0] * 5), []).append(pid)
    out = dict(profiles)
    for key in sorted(strata):
        ids = sorted(strata[key])
        pairs = [profiles[pid][1:] for pid in ids]
        perm = rng.permutation(len(ids))
        for j, pid in enumerate(ids):
            pace, safety = pairs[perm[j]]
            out[pid] = (profiles[pid][0], pace, safety)
    return out
