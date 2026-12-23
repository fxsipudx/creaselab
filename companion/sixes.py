"""Save the next-six-balls forecast after every ball, before the next one, then mark it.

    python -m companion.sixes        # the tally so far

companion/record.py calls this while it watches a match. Rules: the last section of
docs/research/next-six.md. A forecast not saved in time is counted as missed, never filled in.
"""

import json
import pickle
import subprocess
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

import ledger
from companion.feed import ball_list, digest
from companion.warned import mark, whole

ROOT = Path(__file__).resolve().parent.parent
# Change any of these and the count starts again. Player ratings and scoring level are inputs.
BRAIN = ("website/data/six-model.js", "website/data/six-usual.js", "website/js/six.js", "website/js/next.js", "website/js/balls.js", "website/js/curve.js", "website/js/warn.js", "companion/nextsix.js")
DATA = ("website/data/six-men.js", "website/data/live-data.js")
BOARD = "leap-results/next6-board.pkl"  # the same brain with the scoreboard only: what the exam compared with
ENOUGH = 100  # matches before the one verdict


def scoreboard(rows):
    """What the scoreboard-only brain says for saved rows, with its own tilt, saved beside them. It is frozen, and its hash was saved with each forecast, so
    working it out afterwards gives what it would have said then."""
    import sys

    sys.path.append(str(ROOT / "judge"))
    import six_end
    import six_start

    model = pickle.loads((ROOT / BOARD).read_bytes())
    X = np.array([[r["x"].get(c, 0) for c in model["cols"]] for r in rows], float)
    n = [r["x"]["legal_bowled"] for r in rows]
    t = [r["tilt"][r["x"]["league"]][r["x"]["innings"]][int(k >= 12)] if k < six_start.OVERS else 0.0 for r, k in zip(rows, n)]
    return [[round(float(v), 5) for v in p] for p in six_start.tilted(six_end.brain(model, X, "six"), np.array(t))]


def page_says(league, teams, note, items):
    body = json.dumps(dict(league=league, teams=list(teams), note=note, items=items))
    r = subprocess.run(["node", str(ROOT / "companion/nextsix.js")], input=body, capture_output=True, text=True, timeout=20)
    if r.returncode:
        raise ValueError(r.stderr.strip()[-200:])
    return json.loads(r.stdout)


def innings(items, period):
    one = {i.get("sequence", 0): i for i in items if i.get("period") == period and i.get("innings")}
    return [one[k] for k in sorted(one)]


def lines(path):
    return path.read_text(encoding="utf-8").splitlines() if path.exists() else []


def look(root, league, mid, snap, items):
    """Save what the page says about the balls to come. None if this ball is saved already or the list is not good."""
    if snap.phase not in ("live", "break"):
        return None
    path = root / "live" / league / mid / "six.jsonl"
    now, first, old = innings(items, snap.innings), innings(items, 1), lines(path)
    after = [snap.innings, now[-1]["sequence"] if now else 0]
    # Any ball at or before one already saved: ESPN can serve an old list again. The first forecast stands.
    if any(json.loads(x)["after"] >= after for x in old):
        return None
    if any(rows and not whole(rows) for rows in (first, now)) or not normal(first) or (snap.innings == 2 and (not normal(now) or not first or not finished(first) or snap.target != first[-1]["innings"]["runs"] + 1)):
        return None
    at = now[-1]["innings"] if now else dict(balls=0, runs=0, wickets=0)
    if at["balls"] < snap.legal or at["runs"] < snap.score or at["wickets"] < snap.wickets:
        return None  # the scoreboard knows of something the list does not
    if not now and (snap.innings == 1 or snap.phase != "break"):
        return None  # nothing bowled: the page has no list to read
    said = page_says(league, snap.teams, snap.note, items)
    if not said or said["innings"] != snap.innings:
        return None
    row = dict(said, id=mid, league=league, after=after, brain=mark(BRAIN), data=mark(DATA), frozen=mark((BOARD,)), before=digest(old[-1].encode()) if old else None,
               issued=datetime.now(timezone.utc).isoformat())
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(row, sort_keys=True, allow_nan=False, separators=(",", ":")) + "\n")
    return row


def normal(rows):
    """No ball of a shortened innings, and no revised target."""
    return all((i["innings"].get("ballLimit") or 120) == 120 for i in rows)


def unbroken(old):
    """Every line carries the hash of the line before it."""
    return all(json.loads(x)["before"] == (digest(old[k - 1].encode()) if k else None) for k, x in enumerate(old))


def finished(rows):
    last = rows[-1]["innings"]
    return last["balls"] >= (last.get("ballLimit") or 120) or last["wickets"] >= 10 or bool(last.get("target") and last["runs"] >= last["target"])


def came(rest, over=None):
    """Runs and wickets in the next six legal balls of `rest`, or in what is left of an over."""
    runs = fell = legal = 0
    lost, n = rest[0]
    for i in rest[1:]:
        if over and i["over"]["number"] != over:
            break
        x = i["innings"]
        runs, legal, n = runs + i["scoreValue"], legal + x["balls"] - n, x["balls"]
        fell, lost = fell + x["wickets"] - lost, x["wickets"]
        if not over and legal == 6:
            break
    return [runs, fell]


def settle(root, league, mid, items):
    """What the balls brought, beside each forecast. None until both ball lists are complete. Written once."""
    folder, both = root / "live" / league / mid, [innings(items, 1), innings(items, 2)]
    path, old = folder / "six-result.jsonl", lines(folder / "six.jsonl")
    if path.exists() or not old or not all(rows and whole(rows) and finished(rows) for rows in both):
        return None
    note = dict(id=mid, league=league, settled=datetime.now(timezone.utc).isoformat(), played=both[0][0].get("bbbTimestamp"))
    wrong = "" if unbroken(old) else "the log has been changed or has lost a line"
    if not all(map(normal, both)) or both[1][-1]["innings"].get("target") != both[0][-1]["innings"]["runs"] + 1:
        wrong = "shortened, or the target was revised"
    if wrong:  # kept, and never counted
        row = dict(note, left_out=wrong, balls=0, forecasts=[])
        ledger.append(path, row)
        return row
    said = {}
    for r in map(json.loads, old):
        said.setdefault(tuple(r["after"]), r)  # the first forecast for a ball is the one that counts
    board = scoreboard(list(said.values()))
    for r, p in zip(said.values(), board):
        r["board"] = p
    marked = []
    for period, rows in enumerate(both, 1):
        for k in range(len(rows)):  # before ball k
            last = rows[k - 1] if k else None
            r, stamp = said.get((period, last["sequence"] if k else 0)), rows[k].get("bbbTimestamp")
            bowled = datetime.fromtimestamp(int(stamp) / 1000, timezone.utc) if stamp else None
            if not r:
                marked.append(None)
                continue
            start = (last["innings"]["wickets"], last["innings"]["balls"]) if k else (0, 0)
            marked.append(dict(after=r["after"], in_time=bool(bowled and ledger.stamp(r["issued"]) < bowled), brain=r["brain"], six=r["six"], usual=r["usual"], board=r["board"], frozen=mark((BOARD,)) == r["frozen"],
                               came=came([start, *rows[k:]]), came_over=came([start, *rows[k:]], rows[k]["over"]["number"])))
    row = dict(note, balls=len(marked), forecasts=[m for m in marked if m])
    ledger.append(path, row)
    return row


def box(runs, fell):
    return sum(runs >= e for e in (4, 7, 10, 15)) + 5 * (fell > 0)


def verdict(rows, brain, enough=ENOUGH):
    """The one judgement, on the first `enough` matches. None before then."""
    gain, plain, wicket, big, used = [], [], [], [], []
    for r in rows:
        f = [x for x in r["forecasts"] if x["in_time"] and x["brain"] == brain and x["frozen"]]
        if f and len(used) < enough:
            used.append(f"{r['league']}/{r['id']}")
            at = [box(*x["came"]) for x in f]
            for into, name in ((gain, "board"), (plain, "usual")):
                into.append(np.mean([np.log(max(x[name][k], 1e-4) / max(x["six"][k], 1e-4)) for x, k in zip(f, at)]))
            wicket += [(sum(x["six"][5:]), k >= 5) for x, k in zip(f, at)]
            big += [(sum(x["six"][b] for b in (3, 4, 8, 9)), k % 5 >= 3) for x, k in zip(f, at)]
    if len(used) < enough:
        return None
    gain = np.array(gain)
    low, high = np.percentile(gain[np.random.default_rng(40).integers(0, len(gain), (10000, len(gain)))].mean(1), [2.5, 97.5])
    tops = {}
    for name, v in (("wicket", wicket), ("ten or more", big)):
        v = np.array(v, float)
        tops[name] = [float(x) for x in v[v[:, 0] >= np.quantile(v[:, 0], 0.9)].mean(0)]
    return dict(matches=len(used), change=float(gain.mean()), low=float(low), high=float(high), against_usual=float(np.mean(plain)), top_tenth=tops, brain=brain, cohort=used,
                passed=bool(high < 0 and all(abs(a - b) <= 0.06 for a, b in tops.values())))


def main(root=ROOT / "ledger"):
    brain = mark(BRAIN)
    final = root / "live" / f"six-verdict-{brain[:12]}.jsonl"
    if final.exists():
        return print(json.loads(final.read_text()))
    for file in (root / "live").glob("*/*/six.jsonl"):  # a list that was not whole when the match ended
        if not (file.parent / "six-result.jsonl").exists():
            settle(root, file.parent.parent.name, file.parent.name, ball_list(file.parent.parent.name, file.parent.name))
    rows = sorted((json.loads(f.read_text()) for f in (root / "live").glob("*/*/six-result.jsonl")), key=lambda r: int(r["played"] or 0))
    good = [sum(x["in_time"] and x["brain"] == brain for x in r["forecasts"]) for r in rows]
    out = [r for r in rows if r.get("left_out")]
    print(f"{len(rows)} matches marked, {sum(good)} forecasts in time, {sum(r['balls'] for r in rows) - sum(good)} missed or from an older brain. {len(out)} matches left out.")
    if v := verdict(rows, brain):
        ledger.append(final, dict(v, decided=datetime.now(timezone.utc).isoformat()))
    print(v or f"The verdict waits for {ENOUGH} matches (docs/research/next-six.md): {sum(g > 0 for g in good)} so far.")


if __name__ == "__main__":
    main()
