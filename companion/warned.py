"""Save every wicket warning before its over starts, then mark it at the end of the innings.

    python -m companion.warned        # the tally so far

companion/record.py calls this while it watches a match. Rules for judging the tally:
docs/research/warnings.md. A warning that was not saved in time is counted as missed,
never filled in.
"""

import json
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from urllib.request import Request, urlopen

import ledger
from companion.feed import SERIES, ball_list, digest

ROOT = Path(__file__).resolve().parent.parent
SUMMARY = "https://site.api.espn.com/apis/site/v2/sports/cricket/{}/summary?event={}"
CODE = ("website/js/warn.js", "website/js/balls.js", "website/js/impact.js")
DATA = ("website/data/warn-data.js", "website/data/batting-data.js", "website/data/live-data.js")


def summary(league, mid, timeout=10):
    with urlopen(Request(SUMMARY.format(SERIES[league], mid), headers={"User-Agent": "creaselab"}), timeout=timeout) as r:
        return json.load(r)


def page_says(league, teams, note, items, about):
    body = json.dumps(dict(league=league, teams=list(teams), note=note, items=items, summary=about))
    r = subprocess.run(["node", str(ROOT / "companion/warning.js")], input=body, capture_output=True, text=True, timeout=20)
    if r.returncode:
        raise ValueError(r.stderr.strip()[-200:])
    return json.loads(r.stdout)


def first_innings(items):
    return sorted((i for i in items if i.get("period") == 1 and i.get("innings")), key=lambda i: i.get("sequence", 0))


def look(root, league, mid, snap):
    """Save the warning for the next over. None if it is not time, or the ball list is not there yet."""
    if snap.phase != "live" or snap.innings != 1 or snap.legal % 6 or not 6 <= snap.legal <= 108:
        return None
    over = snap.legal // 6 + 1
    path = root / "live" / league / mid / f"warn{over:02}.jsonl"
    if path.exists():
        return None
    items = ball_list(league, mid)
    one = first_innings(items)
    # The over's last ball must be the newest one: a later ball means the over has begun.
    if not one or (one[-1]["innings"]["balls"], one[-1]["innings"]["runs"], one[-1]["innings"]["wickets"]) != (snap.legal, snap.score, snap.wickets) or one[-1]["over"]["number"] != over - 1:
        return None
    try:
        about = summary(league, mid)
    except (OSError, ValueError):
        about = {}  # the page carries on without team lists too
    said = page_says(league, snap.teams, snap.note, items, about)
    if not said or said["over"] != over:
        return None
    row = dict(said, id=mid, league=league, team=snap.batting, issued=datetime.now(timezone.utc).isoformat(), last_ball=one[-1]["sequence"],
               code=digest(b"".join((ROOT / f).read_bytes() for f in CODE)), data=digest(b"".join((ROOT / f).read_bytes() for f in DATA)))
    ledger.append(path, row)
    return row


def settle(root, league, mid, items):
    """What happened in overs 2 to 19 of the first innings, beside what was said."""
    folder, one = root / "live" / league / mid, first_innings(items)
    path = folder / "warn-result.jsonl"
    done = one and (one[-1]["innings"]["balls"] >= 120 or one[-1]["innings"]["wickets"] >= 10 or any(i.get("period") == 2 for i in items))
    if path.exists() or not done or not list(folder.glob("warn[0-9]*.jsonl")):
        return None
    overs, lost = [], 0
    for n in range(1, 20):
        balls = [i for i in one if i["over"]["number"] == n]
        if not balls:
            break
        fell, lost = balls[-1]["innings"]["wickets"] > lost, balls[-1]["innings"]["wickets"]
        if n == 1:
            continue
        file = folder / f"warn{n:02}.jsonl"
        said, bowled = json.loads(file.read_text()) if file.exists() else None, balls[0].get("bbbTimestamp")
        began = datetime.fromtimestamp(int(bowled) / 1000, timezone.utc).isoformat() if bowled else None
        overs.append(dict(over=n, wicket=fell, began=began, word=said and said["word"], usual=said and said["usual"],
                          in_time=bool(said and began and ledger.stamp(said["issued"]) < ledger.stamp(began))))
    row = dict(id=mid, league=league, settled=datetime.now(timezone.utc).isoformat(), overs=overs)
    ledger.append(path, row)
    return row


def tally(root):
    """By league and word: overs, wickets, and how many the usual rate would give."""
    out, missed = {}, 0
    for f in sorted((root / "live").glob("*/*/warn-result.jsonl")):
        r = json.loads(f.read_text())
        for o in r["overs"]:
            if not o["in_time"]:
                missed += 1
                continue
            t = out.setdefault((r["league"], o["word"]), [0, 0, 0.0])
            t[0] += 1
            t[1] += o["wicket"]
            t[2] += o["usual"]
    return out, missed


def main(root=ROOT / "ledger"):
    for folder in sorted({f.parent for f in (root / "live").glob("*/*/warn[0-9]*.jsonl")}):
        if not (folder / "warn-result.jsonl").exists():
            settle(root, folder.parent.name, folder.name, ball_list(folder.parent.name, folder.name))
    out, missed = tally(root)
    for (league, word), (n, y, usual) in sorted(out.items()):
        print(f"{league} {word:7} {n:4} overs, a wicket in {y / n:.0%}, usual {usual / n:.0%}")
    print(f"{missed} overs missed. The verdict waits for 200 'higher' warnings (docs/research/warnings.md).")


if __name__ == "__main__":
    main()
