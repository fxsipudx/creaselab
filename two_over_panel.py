"""Pre-score denominator and terminal-label audit for two-over continuation."""

import json
from collections import Counter
from dataclasses import dataclass

from cricket import load
from over_scenarios import History, Prefix, supported
from replay_clock import chronological
from tactical_stats import lost
from verify_tactics import identified


@dataclass(frozen=True)
class Window:
    key: tuple
    starter: str
    need: int | None
    left: int
    used: frozenset
    supported: bool
    unknown_strike: bool


def window(key, state, starter, h):
    """No argument contains the observed continuation or second starter."""
    n = state.n
    need = None if state.target is None else state.target - state.score
    if (
        not 6 <= n <= 18
        or len(state.pair) != 2
        or state.w >= 10
        or (need is not None and need <= 0)
        or starter in state.last
        or state.used[starter] >= 4
    ):
        return None
    return Window(
        (*key, n),
        starter,
        need,
        10 - state.w,
        frozenset(state.used),
        supported(state.support(h, starter)),
        state.striker is None,
    )


@dataclass(frozen=True)
class Label:
    runs: int
    wickets: int
    legal: int
    second: str | None
    stop: str
    split: bool
    miscount: bool
    first_position: int = -1
    first_over_falls: int = 0


def label(w, overs, ids):
    """Stop on the terminal attempt, not at the end of a recorded over."""
    runs = falls = legal = 0
    first_position = -1
    first_over_falls = 0
    second = None
    split = miscount = False
    for i, o in enumerate(overs):
        start = legal
        bowler = None
        for ball in o["deliveries"]:
            p = ids[ball["bowler"]]
            if bowler is None:
                bowler = p
                if i == 1:
                    second = p
            split |= p != bowler
            runs += ball["runs"]["total"]
            outs = lost(ball)
            if outs and first_position < 0:
                first_position = legal
            if legal < 6:
                first_over_falls += outs
            falls += outs
            legal += int(not {"wides", "noballs"}.intersection(ball.get("extras", {})))
            miscount |= legal - start > 6
            if w.need is not None and runs >= w.need:
                stop = "target"
            elif falls >= w.left:
                stop = "all_out"
            elif legal == 12:
                stop = "horizon"
            else:
                continue
            return Label(
                runs,
                falls,
                legal,
                second,
                stop,
                split,
                miscount,
                first_position,
                first_over_falls,
            )
        miscount |= legal - start != 6
    return Label(
        runs,
        falls,
        legal,
        second,
        "archive_end",
        split,
        miscount,
        first_position,
        first_over_falls,
    )


def windows(matches, exclusions):
    h = History()
    for mid, m in chronological(matches, h.update):
        h.prepare(m)
        info = m["info"]
        if not "2018" <= info["dates"][0][:4] <= "2026":
            continue
        if info["outcome"].get("method"):
            exclusions["method_matches"] += 1
            continue
        if (
            info["overs"] != 20
            or info["balls_per_over"] != 6
            or len(m["innings"]) < 2
            or m["innings"][1].get("target", {}).get("overs") != 20
        ):
            exclusions["format_or_incomplete_matches"] += 1
            continue
        ids = info["registry"]["people"]
        for innings, inn in enumerate(m["innings"][:2], 1):
            if inn.get("penalty_runs") or inn.get("super_over"):
                exclusions["penalty_or_super_innings"] += 1
                continue
            s = Prefix(inn.get("target", {}).get("runs"))
            for n, o in enumerate(inn["overs"][:19]):
                if n != o["over"] or not o["deliveries"]:
                    exclusions["invalid_prefix_stops"] += 1
                    break
                if n >= 6:
                    p = ids[o["deliveries"][0]["bowler"]]
                    w = window((mid, innings), s, p, h)
                    if w is None:
                        exclusions["ineligible_starts"] += 1
                    elif not w.supported:
                        exclusions["thin_starts"] += 1
                    else:
                        y = label(w, inn["overs"][n:], ids)
                        # Audit only. Never feed this flag back to eligibility.
                        thin = y.second is not None and h.bowl[y.second][0] < 60
                        yield w, y, thin
                if n == 18 or n + 1 == len(inn["overs"]):
                    break
                try:
                    s.observe([identified(b, ids) for b in o["deliveries"]])
                except ValueError:
                    exclusions["invalid_prefix_stops"] += 1
                    break


def audit(matches):
    excluded = Counter()
    groups = {"first": Counter(), "chase": Counter()}
    keys = set()
    for w, y, thin in windows(matches, excluded):
        if w.key in keys:
            raise ValueError("Duplicate window")
        keys.add(w.key)
        g = groups["first" if w.need is None else "chase"]
        g.update(
            windows=1,
            unknown_strike=w.unknown_strike,
            split=y.split,
            miscount=y.miscount,
            reached=y.second is not None,
            thin_second=int(thin),
            other=y.second is not None
            and y.second not in w.used
            and y.second != w.starter,
        )
        g[y.stop] += 1
        if y.second is None:
            g["no_second_" + y.stop] += 1
    return dict(
        matches=len({k[0] for k in keys}),
        windows=len(keys),
        excluded=excluded,
        **groups
    )


if __name__ == "__main__":
    print(json.dumps(audit(load("ipl_json.zip")), allow_nan=False, indent=2))
