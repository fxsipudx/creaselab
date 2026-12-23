"""Save every wicket warning before its over starts, then mark it at the end of the innings.

    python -m companion.warned        # the tally so far

companion/record.py calls this while it watches a match. Rules for judging the tally:
docs/research/warnings.md. A warning that was not saved in time is counted as missed,
never filled in.
"""

import http.client
import json
import subprocess
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.request import Request, urlopen

import numpy as np

import ledger
from companion.feed import SERIES, ball_list, digest

ROOT = Path(__file__).resolve().parent.parent
SUMMARY = "https://site.api.espn.com/apis/site/v2/sports/cricket/{}/summary?event={}"
# What is on trial: change any of these and the count starts again. Player ratings and the
# scoring level are refreshed as usual; they are inputs, and their hash is kept beside.
TRIAL = ("website/data/warn-data.js", "website/js/warn.js", "website/js/balls.js", "website/js/impact.js", "website/js/curve.js", "companion/warning.js")
DATA = ("website/data/batting-data.js", "website/data/live-data.js")
ENOUGH = 400  # "higher" warnings saved in time before the one verdict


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
    one = {i.get("sequence", 0): i for i in items if i.get("period") == 1 and i.get("innings")}
    return [one[k] for k in sorted(one)]


def mark(files):
    return digest(b"".join((ROOT / f).read_bytes() for f in files))


def whole(one):
    """Every ball is there: legal balls one at a time, and each score follows from the last."""
    n = score = lost = 0
    for i in one:
        x = i["innings"]
        if x["balls"] - n not in (0, 1) or i["over"]["number"] != n // 6 + 1 or x["runs"] != score + i["scoreValue"] or x["wickets"] - lost not in (0, 1):
            return False
        n, score, lost = x["balls"], x["runs"], x["wickets"]
    return bool(one)


def ended(one):
    """The list runs to the end of the innings: every ball, or all out.

    A target that agrees is not enough: a last wicket adds no run, so a list without it has
    the right total. An innings that rain ended early never gets here (see main()).
    """
    last = one[-1]["innings"]
    return last["balls"] >= (last.get("ballLimit") or 120) or last["wickets"] >= 10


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
    if not whole(one) or (one[-1]["innings"]["balls"], one[-1]["innings"]["runs"], one[-1]["innings"]["wickets"]) != (snap.legal, snap.score, snap.wickets) or one[-1]["over"]["number"] != over - 1:
        return None
    try:
        about = summary(league, mid)
    except (OSError, ValueError, http.client.HTTPException):
        about = {}  # the page carries on without team lists too
    said = page_says(league, snap.teams, snap.note, items, about)
    if not said or said["over"] != over:
        return None
    row = dict(said, id=mid, league=league, team=snap.batting, issued=datetime.now(timezone.utc).isoformat(), last_ball=one[-1]["sequence"],
               trial=mark(TRIAL), data=mark(DATA))
    ledger.append(path, row)
    return row


def settle(root, league, mid, items):
    """What happened in overs 2 to 19 of the first innings, beside what was said.

    None until the ball list is complete: one lost ball would put a wicket in the wrong over,
    and this file is written once. A match with nothing saved still counts its missed overs.
    """
    folder, one = root / "live" / league / mid, first_innings(items)
    path = folder / "warn-result.jsonl"
    if path.exists() or not whole(one) or not ended(one):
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
        overs.append(dict(over=n, wicket=fell, began=began, word=said and said["word"], usual=said and said["usual"], trial=said and said["trial"],
                          in_time=bool(said and began and ledger.stamp(said["issued"]) < ledger.stamp(began))))
    row = dict(id=mid, league=league, settled=datetime.now(timezone.utc).isoformat(), overs=overs)
    ledger.append(path, row)
    return row


def results(root):
    """Marked matches in the order they were played, not the order they were marked."""
    rows = [json.loads(f.read_text()) for f in (root / "live").glob("*/*/warn-result.jsonl")]
    return sorted(rows, key=lambda r: min([o["began"] for o in r["overs"] if o["began"]] or [r["settled"]]))


def tally(rows, trial):
    """By league and word: overs, wickets, and how many the usual rate would give."""
    out, missed, other = {}, 0, 0
    for r in rows:
        for o in r["overs"]:
            if not o["in_time"]:
                missed += 1
            elif o["trial"] != trial:
                other += 1
            else:
                t = out.setdefault((r["league"], o["word"]), [0, 0, 0.0])
                t[0], t[1], t[2] = t[0] + 1, t[1] + o["wicket"], t[2] + o["usual"]
    return out, missed, other


def verdict(rows, trial, enough=ENOUGH):
    """The one judgement, on the matches up to the one that reached `enough`. None before then."""
    n, gap, every, cohort = [], [], [], []
    for r in rows:
        said = [o for o in r["overs"] if o["in_time"] and o["trial"] == trial and o["word"] == "higher"]
        if said and sum(n) < enough:
            n.append(len(said))
            cohort.append(f"{r['league']}/{r['id']}")
            gap.append(sum(o["wicket"] - o["usual"] for o in said))
            every += [o["wicket"] - o["usual"] for o in r["overs"] if o["in_time"] and o["trial"] == trial]
    if sum(n) < enough:
        return None
    n, gap = np.array(n), np.array(gap)
    pick = np.random.default_rng(400).integers(0, len(n), (10000, len(n)))
    low, high = np.percentile(gap[pick].sum(1) / n[pick].sum(1), [2.5, 97.5])
    return dict(warnings=int(n.sum()), matches=len(n), gap=float(gap.sum() / n.sum()), low=float(low), high=float(high), passed=bool(low > 0),
                gap_beyond_these_matches=float(gap.sum() / n.sum() - np.mean(every)), trial=trial, cohort=cohort)


def main(root=ROOT / "ledger"):
    final = root / "live" / f"warn-verdict-{mark(TRIAL)[:12]}.jsonl"
    if final.exists():  # said once: a match marked later cannot change it
        return print(json.loads(final.read_text()))
    waiting, dropped, week = 0, 0, datetime.now(timezone.utc) - timedelta(days=7)
    for folder in sorted({f.parent for f in (root / "live").glob("*/*/warn[0-9]*.jsonl")}):
        if not (folder / "warn-result.jsonl").exists():
            if settle(root, folder.parent.name, folder.name, ball_list(folder.parent.name, folder.name)) is None:
                old = ledger.stamp(json.loads(min(folder.glob("warn[0-9]*.jsonl")).read_text())["issued"]) < week
                waiting, dropped = waiting + (not old), dropped + old
    rows, trial = results(root), mark(TRIAL)
    out, missed, other = tally(rows, trial)
    for (league, word), (n, y, usual) in sorted(out.items()):
        print(f"{league} {word:7} {n:4} overs, a wicket in {y / n:.0%}, usual {usual / n:.0%}")
    print(f"{len(rows)} matches. {missed} overs missed, {other} from an older version, {waiting} matches not marked yet, {dropped} left out after a week.")
    v = None if waiting else verdict(rows, trial)  # an unmarked match could belong before the 400th
    if v:
        ledger.append(final, dict(v, decided=datetime.now(timezone.utc).isoformat(), left_out=dropped))
    print(v or f"The verdict waits for {ENOUGH} 'higher' warnings (docs/research/warnings.md): {sum(t[0] for (_, w), t in out.items() if w == 'higher')} so far.")


if __name__ == "__main__":
    main()
