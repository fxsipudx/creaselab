import numpy as np

from cricket import balls, fixture, load, team
from progression_data import events
from progression_fit import _features
from resource_value import transitions


def observed(ball):
    runs = ball["runs"]
    legal = not {"wides", "noballs"}.intersection(ball.get("extras", {}))
    boundary = runs["batter"] in (4, 6) and not runs.get("non_boundary")
    outs = sum(
        w["kind"] not in ("retired hurt", "retired not out")
        for w in ball.get("wickets", [])
    )
    return legal, (runs["total"], int(boundary), outs)


def games(path):
    for mid, m in load(path):
        info = m["info"]
        start, end = info["dates"][0], info["dates"][-1]
        year = int(start[:4])
        if not 2016 <= year <= 2026 or start[:4] != end[:4]:
            continue
        state = transitions(m)
        if not state or m["innings"][1]["target"]["runs"] != 1 + sum(
            r[-1] for r in state
        ):
            continue
        try:
            xi = fixture(m)["xi"]
        except ValueError:
            continue
        if len(set().union(*xi.values())) != 22:
            continue
        base = {"venue:" + info["venue"]: 1.0}
        for side, inn in zip(("bat", "field"), m["innings"][:2]):
            name = team(inn["team"])
            base[side + ":" + name] = 1.0
            base.update({side + ":xi:" + p: 0.2 for p in xi[name]})
        x, y, legal = [], [], []
        chase = np.zeros(3)
        count = 0
        stream = events(mid, m)
        for i, _, b in balls(m):
            valid, outcome = observed(b)
            if i == 0:
                row = next(stream)
                f = {k: v for k, v in _features(row).items() if k[0] in "AIFRW"}
                x.append(f)
                y.append(outcome)
                legal.append(int(valid))
            elif i == 1:
                chase += outcome
                count += valid
                if count == 36:
                    break
        if count != 36 or any(
            (a, o[2], o[0]) != s[2:] for a, o, s in zip(legal, y, state, strict=True)
        ):
            continue
        yield dict(
            id=mid,
            date=start,
            end=end,
            year=year,
            base=base,
            x=x,
            y=np.asarray(y, dtype=float),
            legal=np.asarray(legal),
            chase=chase,
        )
