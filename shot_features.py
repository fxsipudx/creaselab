from collections import defaultdict
from datetime import date
import numpy as np

HL = 540.0
FULL = {"FULL", "FULL_TOSS", "YORKER"}
DOWN_LEG = {"DOWN_LEG", "WIDE_DOWN_LEG"}
SPIN = {"GOOGLY", "OFF_BREAK", "LEG_SPINNER", "ARM"}


def _norm(value):
    return "_".join(str(value).strip().upper().replace("-", " ").split())


def _need(label, key):
    value = label.get(key) if isinstance(label, dict) else None
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"label {key!r} must be nonempty")
    return _norm(value)


def _zone(line, length):
    if line in DOWN_LEG:
        return 0
    if length == "SHORT":
        return 5
    return 1 + 2 * (length not in FULL) + (line != "ON_THE_STUMPS")


def _shot(shot):
    if shot.startswith(("DEFEN", "LEFT")) or "LEAVE" in shot:
        return 0
    if "DRIVE" in shot:
        return 1
    if "CUT" in shot or "PULL" in shot:
        return 2
    return 3 if "SWEEP" in shot or "SWEPT" in shot else 4


def _variation(value):
    return (
        0
        if value == "STOCK"
        else 1
        if value in SPIN
        else 2
        if value in {"OFF_CUTTER", "LEG_CUTTER", "SLOWER"}
        else 3
    )


def _touch(state, day):
    if state["date"] is not None and state["date"] != day:
        weight = 0.5 ** ((day - state["date"]).days / HL)
        for value in state.values():
            if isinstance(value, np.ndarray):
                value *= weight
    state["date"] = day


def _bat_state():
    z = np.zeros
    return {
        "date": None,
        "n": z(6),
        "runs": z(6),
        "m": z(6),
        "control": z(6),
        "ctrl": z(6),
        "shot": z(5),
        "foot": z(3),
    }


def _bowl_state():
    return {"date": None, "zone": np.zeros(6), "variation": np.zeros(4)}


def _arr(state, key, factor, size):
    return state[key] * factor if state is not None else np.zeros(size)


class History:
    def __init__(self):
        self.through = ""
        self.batters = defaultdict(_bat_state)
        self.bowlers = defaultdict(_bowl_state)

    def update(self, end, records):
        day = date.fromisoformat(end)
        if end < self.through:
            raise ValueError("updates must be chronological")
        rows = [
            (
                bat,
                bowl,
                runs,
                label,
                _need(label, "line"),
                _need(label, "length"),
                _need(label, "shot"),
            )
            for bat, bowl, runs, label in records
        ]
        for bat, bowl, runs, label, line, length, shot in rows:
            zone = _zone(line, length)
            bs, bw = self.batters[bat], self.bowlers[bowl]
            _touch(bs, day)
            _touch(bw, day)
            bs["n"][zone] += 1
            bs["runs"][zone] += runs
            bw["zone"][zone] += 1
            control, ctrl = label.get("control"), label.get("ctrl")
            if control in ("0", "1") and ctrl in ("0", "1"):
                bs["m"][zone] += 1
                bs["control"][zone] += int(control)
                bs["ctrl"][zone] += int(ctrl)
            bs["shot"][_shot(shot)] += 1
            foot = label.get("foot")
            if isinstance(foot, str) and foot.strip():
                foot = _norm(foot)
                bs["foot"][
                    0 if foot == "FRONT_FOOT" else 1 if foot == "BACK_FOOT" else 2
                ] += 1
            variation = label.get("variation")
            if isinstance(variation, str) and variation.strip():
                bw["variation"][_variation(_norm(variation))] += 1
        self.through = end

    def vector(self, day, bat, bowl):
        if day <= self.through:
            raise ValueError("day must be after completed history")
        day = date.fromisoformat(day)
        bs, bw = self.batters.get(bat), self.bowlers.get(bowl)
        bf = 0.5 ** ((day - bs["date"]).days / HL) if bs else 0.0
        pf = 0.5 ** ((day - bw["date"]).days / HL) if bw else 0.0
        n, runs, m, control, ctrl = [
            _arr(bs, key, bf, 6) for key in ("n", "runs", "m", "control", "ctrl")
        ]
        shots, foot = _arr(bs, "shot", bf, 5), _arr(bs, "foot", bf, 3)
        zones, variations = _arr(bw, "zone", pf, 6), _arr(bw, "variation", pf, 4)
        vector = np.concatenate(
            (
                n / (n + 60),
                (runs - 1.3 * n) / (n + 60),
                zones / (zones.sum() + 60),
                m / (m + 60),
                shots / (shots.sum() + 60),
                (control - 0.7 * m) / (m + 60),
                foot / (foot.sum() + 60),
                variations / (variations.sum() + 60),
                (ctrl - 0.7 * m) / (m + 60),
            )
        )
        return vector.astype(float), float(m.sum())
