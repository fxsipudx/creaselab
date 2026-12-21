"""Final paired research comparison: HK against K and H, with J diagnostic."""

import json
from pathlib import Path

import numpy as np
from threadpoolctl import threadpool_limits

from cricket import load
from strike_hazard import catch_counts, deliveries, ipl_rule, rollout


def parity(current, prior):
    for name, group in prior.items():
        if name == "max_rejected":
            continue
        if (
            current[name]["n"] != group["n"]
            or current[name]["matches"] != group["matches"]
        ):
            raise ValueError(("Changed panel", name))
        for weighting in ("match", "exposure"):
            np.testing.assert_allclose(
                current[name][weighting]["scores"][:4],
                group[weighting]["scores"],
                rtol=0,
                atol=1e-9,
            )


def gates(d, p):
    result = {}
    for weighting in ("match", "exposure"):
        for index, control in enumerate(("K", "H"), start=4):
            result[f"{weighting}_{control}"] = dict(
                post=d["post_all"][weighting]["high"][index][0] < 0,
                multiple=p["all"][weighting]["high"][index][2] < 0,
                delivery=max(d["all"][weighting]["change"][index]) <= 0,
                runs=max(p["all"][weighting]["change"][index][:2]) <= 0,
            )
    return result


def run(matches):
    controls = json.loads(Path("hazard-calibration.json").read_bytes())
    prior = json.loads(Path("strike-hazard.json").read_bytes())
    ref = json.loads(Path("two-over.json").read_bytes())
    counts = catch_counts(matches)
    rules = {year: ipl_rule(year, counts) for year in range(2018, 2027)}
    nested = {}
    fits, d = deliveries(matches, controls, rules, nested)
    parity(d, prior["delivery"])
    p = rollout(matches, ref, controls, rules, fits, nested)
    parity(p, prior["paths"])
    checks = gates(d, p)
    return dict(
        offsets=nested,
        delivery=d,
        paths=p,
        gates=checks,
        passed=all(all(v.values()) for v in checks.values()),
    )


if __name__ == "__main__":
    with threadpool_limits(1):
        report = run(load("ipl_json.zip"))
    Path("nested-hazard.json").write_text(
        json.dumps(report, allow_nan=False, indent=2) + "\n"
    )
    print(report["gates"])
