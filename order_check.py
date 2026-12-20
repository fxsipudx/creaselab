import json
import warnings
import numpy as np
from sklearn.exceptions import ConvergenceWarning
from threadpoolctl import threadpool_limits
from cricket import load
from shot_labels import load_labels
from sequence_data import events
from sequence_features import features
from sequence_fit import score

LABELS = (
    "FULL",
    "FULL_TOSS",
    "GOOD_LENGTH",
    "SHORT",
    "SHORT_OF_A_GOOD_LENGTH",
    "YORKER",
)


def length_only(rows):
    return [{**r, "targets": {"length": r["targets"].get("length", "")}} for r in rows]


def shuffled_x(rows, rng):
    x = []
    for r in rows:
        h = r.get("history", ())
        p = rng.permutation(len(h))
        x.append(features({**r, "history": tuple(h[int(i)] for i in p)}))
    return x


def synthetic_rows(rows, rng):
    out = []
    for r in rows:
        y = r["targets"].get("length", "")
        if y:
            prev = r["history"][-1][0] if r.get("history") else None
            y = (
                prev
                if prev in LABELS and rng.random() < 0.75
                else LABELS[rng.integers(len(LABELS))]
            )
        out.append({**r, "targets": {"length": y}})
    return out


def mean_losses(records):
    if isinstance(records, dict):
        records = [records] if "loss" in records else records.values()
    sums, ns = {}, {}
    for rec in records:
        for k, v in rec["loss"].items():
            sums[k] = sums.get(k, 0.0) + float(v)
            ns[k] = ns.get(k, 0) + rec["n"]
    return {k: sums[k] / ns[k] for k in sorted(sums) if ns[k]}


def main():
    warnings.simplefilter("error", ConvergenceWarning)
    matches = load("ipl_json.zip")
    rows = length_only(list(events(matches, load_labels(matches))))
    x_real = [features(r) for r in rows]
    x_shuf = shuffled_x(rows, np.random.default_rng(42))
    synth = synthetic_rows(rows, np.random.default_rng(43))
    out = {}
    for year in range(2021, 2025):
        out[str(year)] = {
            "real_shuffled_order": mean_losses(score(rows, x_shuf, year)),
            "synthetic_actual_order": mean_losses(score(synth, x_real, year)),
            "synthetic_shuffled_order": mean_losses(score(synth, x_shuf, year)),
        }
    print(json.dumps(out, indent=2, sort_keys=True))


if __name__ == "__main__":
    with threadpool_limits(1):
        main()
