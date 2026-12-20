"""Test the fixed blend without restricting to weather-covered IPL matches."""
import json

import numpy as np
from threadpoolctl import threadpool_limits

from architecture_study import design, losses, probabilities
from progression_data import stream
from sequence_report import summarize


def main():
    rows = list(stream("ipl_json.zip"))
    y = np.array([r[7] for r in rows])
    records = []
    for year in range(2023, 2027):
        x, xv, tr, te = design(rows, year, year + 1)
        p = probabilities("logit", 0.01, x, y[tr], xv)
        q = probabilities("trees", 300, x, y[tr], xv)
        ids = np.array([rows[i][0] for i in te])
        chase = np.array(
            [any(k.startswith("innings_over_2_") for k in rows[i][2]) for i in te]
        )
        for label, mask in (("first", ~chase), ("chase", chase)):
            keys, inv, counts = np.unique(
                ids[mask], return_inverse=True, return_counts=True
            )
            sums = {
                name: np.bincount(inv, weights=losses(pred[mask], y[te][mask]))
                for name, pred in (("logit", p), ("trees", q), ("blend", (p + q) / 2))
            }
            for j, key in enumerate(keys):
                records.append(
                    dict(
                        id=str(key),
                        year=year,
                        target=label,
                        n=int(counts[j]),
                        loss={k: float(v[j]) for k, v in sums.items()},
                    )
                )
    print(json.dumps(summarize(records, list(sums), ["blend-logit", "blend-trees"])))


if __name__ == "__main__":
    with threadpool_limits(1):
        main()
