"""Regulation T20 rotation feasibility at an over break in either innings."""

import argparse
import json
from pathlib import Path

from tactical_rotation import allocations, bowling_state
from tactical_rules import profile


def report(data):
    rules = profile(data["league"], data["date"])
    if data["limit"] != 120 or data.get("adjusted", False) is not False:
        raise ValueError("Need an uninterrupted regulation innings")
    used, last, strike = bowling_state(data)
    reserve = data.get("reserve", {})
    if not isinstance(reserve, dict) or any(
        k not in {"16", "17", "18", "19", "20"} or not isinstance(v, str)
        for k, v in reserve.items()
    ):
        raise ValueError("Expected reserve mapping from death over to bowler")
    result = allocations(
        used, last, data["completed"], strike, {int(k): v for k, v in reserve.items()}
    )
    return dict(rules_version=rules.version, next_over=data["completed"] + 1, **result)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    print(
        json.dumps(report(json.loads(parser.parse_args().input.read_bytes())), indent=2)
    )
