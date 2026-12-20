"""IPL checks: raw first-innings counts and a planted shared signal."""

import json

import numpy as np
from threadpoolctl import threadpool_limits

from environment_data import games
from environment_fit import evaluate
from environment_state import forecast, snapshots


def scores(rows):
    records = evaluate(rows)
    actual = np.array([r["actual"] for r in records])
    return {
        name: np.sqrt(
            np.mean(
                (np.array([r["pred"][name] for r in records]) - actual) ** 2, axis=0
            )
        ).tolist()
        for name in ("B", "E", "placebo")
    }


def main():
    gs = list(games("ipl_json.zip"))
    forecast(gs)
    rows = snapshots(gs, 20)
    by_id = {g["id"]: g for g in gs}
    raw, synthetic = [], []
    rng = np.random.default_rng(42)
    common = {g["id"]: rng.normal() for g in gs}
    for r in rows:
        g = by_id[r["id"]]
        # Use the same design as E, but replace its residuals with observed rates.
        raw.append(dict(r, delta=g["y"].mean(axis=0), early=g["y"][:36].mean(axis=0)))
        # Inject an independent shared scoring shock into both sides of the
        # comparison, including the first total seen by the scoreboard model.
        shock = common[r["id"]]
        change = np.array([0.35 * shock, 0.10 * shock, 0.0])
        other = common[r["donor_id"]]
        fake = np.array([0.35 * other, 0.10 * other, 0.0])
        synthetic.append(
            dict(
                r,
                score=r["score"] + r["n"] * change[0],
                delta=r["delta"] + change,
                early=r["early"] + change,
                fake_delta=r["fake_delta"] + fake,
                fake_early=r["fake_early"] + fake,
                target=r["target"] + 36 * change,
            )
        )
    print(
        json.dumps(
            {"real": scores(rows), "raw": scores(raw), "synthetic": scores(synthetic)},
            indent=2,
        )
    )


if __name__ == "__main__":
    with threadpool_limits(1):
        main()
