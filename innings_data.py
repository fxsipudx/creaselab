from datetime import date
from heapq import heappop, heappush
import cricket
import numpy as np
from cricket import Ratings, team, fixture
from venue import canonical


def validate(f):
    ts = f.get("teams")
    xi = f.get("xi") or {}
    if (
        not isinstance(ts, (list, tuple))
        or len(ts) != 2
        or ts[0] == ts[1]
        or not all(ts)
    ):
        raise ValueError("invalid teams")
    a, b = ts
    if not isinstance(xi, dict) or set(xi) != {a, b}:
        raise ValueError("invalid xi teams")
    xa, xb = list(xi.get(a) or []), list(xi.get(b) or [])
    if len(xa) != 11 or len(xb) != 11 or len(set(xa + xb)) != 22:
        raise ValueError("invalid xi")
    if f.get("toss") not in (a, b):
        raise ValueError("invalid toss")
    if f.get("decision") not in ("bat", "field"):
        raise ValueError("invalid decision")


def strength(ids, orday, r):
    z = np.zeros((2, 3))
    for pid in sorted(ids):
        v = r.stats(pid, orday)
        z += v[:, :, 1] / (100 + v[:, :, 0])
    return z


def make_row(f, r, past):
    day = f["date"]
    a, b = f["teams"]
    first = a if (f["toss"] == a) == (f["decision"] == "bat") else b
    second = b if first == a else a
    recent = [s for _, s in past[-100:]]
    par = sum(recent) / len(recent) if recent else 160.0
    vs = [s for v, s in past if v == canonical(f["venue"])][-20:]
    local = (sum(vs) + 12 * par) / (len(vs) + 12)
    orday = date.fromisoformat(day).toordinal()
    sf = strength(f["xi"][first], orday, r)
    ss = strength(f["xi"][second], orday, r)
    x = [
        float(par),
        float(local - par),
        float(int(day[:4]) >= 2023),
        float(f["toss"] == first),
        float((r.elo[first] - r.elo[second]) / 200.0),
    ]
    for q in (sf[0], ss[1], ss[0], sf[1]):
        x.extend(float(z) for z in q)
    return {
        "x": x,
        "par": float(par),
        "date": day,
        "teams": [a, b],
        "first": first,
        "through": r.through,
    }


def labels(match, winner, outcome):
    innings = match.get("innings", [])
    ok = bool(winner) and "method" not in outcome and len(innings) >= 2
    target = innings[1].get("target", {}) if ok else {}
    overs = (
        target.get("overs")
        if isinstance(target, dict)
        else getattr(target, "overs", None)
    )
    if not ok or overs != 20:
        return False, None, None, None
    runs = target.get("runs") if isinstance(target, dict) else getattr(target, "runs")
    wickets = [0, 0]
    for i, over, ball in cricket.balls(match):
        if i < 2:
            ws = ball.get("wickets") or []
            if isinstance(ws, dict):
                ws = [ws]
            for w in ws:
                kind = w.get("kind") if isinstance(w, dict) else w
                if kind != "retired hurt":
                    wickets[i] += 1
    return True, runs - 1, wickets[0], wickets[1]


def replay(matches, target=None):
    tf = target
    cut = None
    if target is not None:
        validate(tf)
        cut = tf["date"]
    r = Ratings()
    rows = []
    past = []
    heap = []
    seq = 0

    def release(day):
        limit = date.fromisoformat(day).toordinal()
        while heap and heap[0][0] < limit:
            end, n, mid, m, f, winner, eligible, score = heappop(heap)
            r.update(m, f, winner)
            if eligible:
                past.append((canonical(f["venue"]), score))

    for mid, m in matches:
        info = m["info"]
        outcome = info["outcome"]
        start, end = info["dates"][0], info["dates"][-1]
        if cut is not None and start >= cut:
            break
        f = fixture(m)
        validate(f)
        release(f["date"])
        out = make_row(f, r, past)
        result = outcome.get("winner") or outcome.get("eliminator")
        winner = team(result) if result else None
        eligible, score, w1, w2 = labels(m, winner, outcome)
        if winner:
            if winner not in f["teams"]:
                raise ValueError(mid)
            out.update(
                id=mid,
                y=int(winner == f["teams"][0]),
                eligible=eligible,
                score=score,
                w1=w1,
                w2=w2,
            )
            rows.append(out)
        heappush(
            heap,
            (
                date.fromisoformat(end).toordinal(),
                seq,
                mid,
                m,
                f,
                winner,
                eligible,
                score,
            ),
        )
        seq += 1
    answer = None
    if target is not None:
        release(cut)
        answer = make_row(tf, r, past)
    return rows, answer
