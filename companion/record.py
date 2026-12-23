"""Watch one live match and put each v1 checkpoint in the ledger as it happens.

    python -m companion.record bbl 1545506

A checkpoint the feed did not show cleanly is never filled in later. It goes in missed.jsonl.
"""

import argparse
import http.client
import json
import time
from datetime import datetime, timezone
from pathlib import Path

import ledger
from companion.feed import SERIES, URL, ball_list, checkpoint, clean_end, digest, fetch, passed, snapshot, waiting
from companion import lite, sixes, warned
from companion.models import scoreboard_v1

ROOT = Path(__file__).resolve().parent.parent
# A reply cut off half-way is an HTTPException, which is neither of the other two.
OFFLINE = (OSError, ValueError, http.client.HTTPException)


def request(league, snap, point, raw, at):
    state = None
    if point != "pre":
        state = dict(
            first=snap.first,
            point=point,
            score=snap.score,
            wickets=snap.wickets,
            target=snap.target,
            limit=120,
        )
    return dict(
        teams=list(snap.teams),
        start=snap.start,
        cutoff=at.isoformat(),
        source=f"{URL.format(SERIES[league])} body_sha256={digest(raw)}",
        state=state,
    )


def shadow(root, league, mid, row):
    """Save what the live page's model and the simple rule said at the same moment.

    Kept apart from the v1 ledger, whose protocol covers v1 alone.
    """
    s, point = row["input"]["state"], row["point"]
    m = lite.load(league, ledger.stamp(row["input"]["start"]).year)
    done = 0 if point == "break" else 6 * int(point[5:])
    state = (int(s["target"] is not None), done, s["score"], s["wickets"], s["target"])
    out = dict(
        id=mid,
        league=league,
        point=point,
        issued=datetime.now(timezone.utc).isoformat(),
        team=row["team"],
        state=s,
        scoreboard_v1=row["p"],
        curve_v3=lite.first_win(m, state),
        run_rate=lite.simple_first_win(m, point, s["score"], s["wickets"], s["target"]),
        curve_version=m["version"],
        model_file=digest(lite.DATA.read_bytes()),
    )
    ledger.append(root / "live" / league / mid / f"{point}.jsonl", out)
    return out


def say(text):
    print(f"{datetime.now(timezone.utc):%H:%M:%S} {text}", flush=True)


def confirmed(league, mid, snap, tries=4, wait=3):
    """Check a score against the ball list, which can be a few seconds behind."""
    for k in range(tries):
        try:
            if clean_end(snap, ball_list(league, mid)):
                return True
        except (*OFFLINE, KeyError, TypeError) as error:
            say(f"ball list unavailable: {error!r}")
        if k + 1 < tries:
            time.sleep(wait)
    return False


def note_missed(root, league, mid, points, snap, at):
    """Keep a list of checkpoints that went by unrecorded, so gaps can be counted."""
    path = root / "live" / league / mid / "missed.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as f:
        for point in points:
            f.write(json.dumps(dict(id=mid, league=league, point=point, noticed=at.isoformat(), score=snap.score, wickets=snap.wickets, legal=snap.legal)) + "\n")
            say(f"{point} missed: the ball list never agreed in time")


def step(league, mid, before, body, raw, at, root, confirm=confirmed):
    """Handle one poll. Returns the new snapshot, or None if the match is absent."""
    event = next((e for e in body.get("events", []) if str(e["id"]) == mid), None)
    if event is None:
        return None
    snap = snapshot(event)
    folder = root / league / mid
    start = ledger.stamp(snap.start)
    if snap.phase == "pre" and at < start and not (folder / "pre.jsonl").exists():
        ledger.issue(root, league, mid, request(league, snap, "pre", raw, at))
        say("pre-match control saved")
    gone = [p for p in passed(before, snap) if not (folder / f"{p}.jsonl").exists()]
    if gone:
        note_missed(root, league, mid, gone, snap, at)
    point = checkpoint(before, snap) or waiting(before, snap)
    if point and not (folder / f"{point}.jsonl").exists() and not confirm(league, mid, snap):
        say(f"{point} not saved yet: the ball list does not agree with {snap.score}/{snap.wickets}" + (f", target {snap.target}" if point == "break" else ""))
    elif point and not (folder / f"{point}.jsonl").exists():
        path, pin = scoreboard_v1(league, start.year)
        row = ledger.issue(
            root,
            league,
            mid,
            request(league, snap, point, raw, at),
            artifact=path,
            artifact_hash=pin,
        )
        both = shadow(root, league, mid, row)
        say(
            f"{point}: {snap.score}/{snap.wickets}, {snap.first} v1 {row['p']:.1%}, "
            f"v3 {both['curve_v3']:.1%}, run rate {both['run_rate']:.1%}"
        )
    if snap.phase == "done" and snap.winner and not (folder / "result.jsonl").exists():
        if folder.exists():
            ledger.settle(root, league, mid, snap.winner, URL.format(SERIES[league]))
            say(f"settled: {snap.winner}")
    return snap


def warnings(league, mid, snap, root):
    """The wicket warnings, kept apart: a fault here cannot cost a checkpoint, nor the reverse."""
    try:
        path = root / "live" / league / mid / "warn-result.jsonl"
        if row := warned.look(root, league, mid, snap):
            say(f"over {row['over']}: wicket risk {row['word']}")
        elif (snap.phase in ("break", "done") or snap.innings == 2) and not path.exists():
            if row := warned.settle(root, league, mid, ball_list(league, mid)):
                say(f"warnings marked: {sum(o['in_time'] for o in row['overs'])} saved in time, {sum(not o['in_time'] for o in row['overs'])} missed")
    except Exception as error:
        say(f"warning not saved: {error!r}")


def forecasts(league, mid, snap, root):
    """The next-six-balls brain, after every ball. Kept apart from the rest for the same reason."""
    try:
        if snap.phase in ("live", "break"):
            if (row := sixes.look(root, league, mid, snap, ball_list(league, mid))) and row["left"] == 6 and row["legal"] % 6 == 0:
                say(f"next six balls from {row['score']}/{row['wickets']}: 10 or more {sum(row['six'][k] for k in (3, 4, 8, 9)):.0%}, wicket {sum(row['six'][5:]):.0%}")
        elif snap.phase == "done" and not (root / "live" / league / mid / "six-result.jsonl").exists():
            if row := sixes.settle(root, league, mid, ball_list(league, mid)):
                say(f"forecasts left out: {row['left_out']}" if row.get("left_out") else f"forecasts marked: {sum(f['in_time'] for f in row['forecasts'])} of {row['balls']} balls saved in time")
    except Exception as error:
        say(f"forecast not saved: {error!r}")


def watch(league, mid, root, every=12, hours=7):
    before = shown = None
    seen = ROOT / "feed-observations" / league / f"{mid}.jsonl"
    seen.parent.mkdir(parents=True, exist_ok=True)
    stop = time.monotonic() + hours * 3600
    while time.monotonic() < stop:
        try:
            body, raw, at = fetch(league)
        except OFFLINE as error:
            say(f"feed unavailable: {error}")
            time.sleep(every)
            continue
        try:
            step(league, mid, before, body, raw, at, root)
            stepped = True
        except (KeyError, TypeError, ValueError, LookupError) as error:
            say(f"no checkpoint from this poll: {error!r}")
            stepped = False
        try:
            event = next((e for e in body.get("events", []) if str(e["id"]) == mid), None)
            snap = event and snapshot(event)
        except (KeyError, TypeError, ValueError, LookupError) as error:
            say(f"skipped a poll: {error!r}")
            snap = None
        if snap:
            warnings(league, mid, snap, root)
            forecasts(league, mid, snap, root)
            if snap != shown:
                with seen.open("a", encoding="utf-8") as f:
                    f.write(json.dumps(dict(at=at.isoformat(), **snap.data())) + "\n")
            shown = snap
        if snap and stepped:  # after a fault the next poll tries the same checkpoint again
            before = snap
            if snap.phase == "done":
                say(f"finished: {snap.note}")
                return snap
        time.sleep(60 if snap and snap.phase == "pre" else every)
    say("stopped at the time limit")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("league", choices=sorted(SERIES))
    p.add_argument("id")
    p.add_argument("--root", type=Path, default=ROOT / "ledger")
    a = p.parse_args()
    watch(a.league, a.id, a.root)
