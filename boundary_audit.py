"""Reconcile unrestricted and player-supported IPL over-16 chase samples."""

import json
from collections import Counter, defaultdict

from cricket import load
from over_scenarios import History, panel
from tactical_stats import lost


class OverKey:
    def features(self, state, p):
        return (state.n, state.target)

    def record(self, m, state, p, balls):
        return ()


def audit(matches):
    supported = {
        r[0]
        for r in panel(matches, History(), extension=OverKey())
        if r[5] and r[6] == 15 and r[7] is not None
    }
    groups = defaultdict(Counter)
    for mid, m in matches:
        info = m["info"]
        if (
            not "2018" <= info["dates"][0][:4] <= "2026"
            or len(m["innings"]) < 2
            or info["outcome"].get("method")
        ):
            continue
        chase = m["innings"][1]
        target = chase.get("target", {})
        overs = chase["overs"]
        if target.get("overs") != 20 or len(overs) < 16:
            continue
        prefix = [b for o in overs[:15] for b in o["deliveries"]]
        if sum(map(lost, prefix)) >= 4:
            continue
        need = (
            target["runs"]
            - chase.get("penalty_runs", {}).get("pre", 0)
            - sum(b["runs"]["total"] for b in prefix)
        )
        band = "low" if need < 40 else "middle" if need < 60 else "high"
        balls = overs[15]["deliveries"]
        runs = sum(b["runs"]["total"] for b in balls)
        four, six = [
            sum(
                b["runs"]["batter"] == k and not b["runs"].get("non_boundary")
                for b in balls
            )
            for k in (4, 6)
        ]
        illegal = sum(
            bool({"wides", "noballs"}.intersection(b.get("extras", {}))) for b in balls
        )
        fall = any(map(lost, balls))
        for sample in ["all", "supported"] if mid in supported else ["all"]:
            groups[sample + ":" + band].update(
                matches=1,
                runs=runs,
                fours=four,
                sixes=six,
                illegal=illegal,
                boundary=four + six > 0,
                multiple=four + six >= 2,
                tail=runs >= 15,
                dismissal=fall,
                both=fall and four + six > 0,
            )
    return groups


if __name__ == "__main__":
    print(json.dumps(audit(load("ipl_json.zip")), indent=2, sort_keys=True))
