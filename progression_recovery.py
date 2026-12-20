import json, warnings
import numpy as np
from sklearn.exceptions import ConvergenceWarning
from threadpoolctl import threadpool_limits
from progression_data import stream
from progression_fit import matrices, predict

CLASSES = ["dot", "rotation", "boundary", "wicket", "illegal"]
BASE = np.log(np.array([0.33, 0.42, 0.16, 0.05, 0.04]))
SLOPE = np.array([-0.5, 0, 1, 0.4, 0])
BLOCKS = {"curve": "ARWS", "player": "ARWSP"}


def synthesize(rows, rng):
    ids = list(dict.fromkeys(r[3] for r in rows))
    effects = dict(zip(ids, rng.normal(0, 2, len(ids))))
    faced = np.array([min(r[4], 15) / 15 - 0.5 for r in rows])[:, None]
    mult = (1 + np.array([effects[r[3]] for r in rows]))[:, None]
    logits = BASE + faced * SLOPE * mult
    logits -= logits.max(1, keepdims=True)
    probs = np.exp(logits)
    probs /= probs.sum(1, keepdims=True)
    return np.array([rng.choice(len(CLASSES), p=p) for p in probs])


def permute_ids(rows, rng):
    maps = {}
    for year in sorted({r[1] for r in rows}):
        ids = list(dict.fromkeys(r[3] for r in rows if r[1] == year))
        perm = [ids[i] for i in rng.permutation(len(ids))]
        maps[year] = dict(zip(ids, perm))
    return [r[:3] + (maps[r[1]][r[3]],) + r[4:] for r in rows]


def mean_log_loss(probs, y, years):
    yy = np.asarray(y).ravel()[np.asarray(years).ravel() >= 2023]
    if yy.dtype.kind not in "biuf":
        lut = {c: i for i, c in enumerate(CLASSES)}
        yy = np.array([lut[v] if v in lut else int(v) for v in yy])
    yt = yy.astype(int)
    p = np.asarray(probs, dtype=float)
    return float(-np.log(np.clip(p[np.arange(len(yt)), yt], 1e-15, 1)).mean())


def evaluate(rows, synth_y):
    X, names, real_y, years = matrices(rows)
    out = {}
    for label, target in (("real", real_y), ("synthetic", synth_y)):
        out[label] = {
            k: mean_log_loss(predict(X, names, target, years, b), target, years)
            for k, b in BLOCKS.items()
        }
    return out


def main():
    rng = np.random.default_rng(42)
    rows = list(stream("ipl_json.zip"))
    synth_y = synthesize(rows, rng)
    return {
        "original": evaluate(rows, synth_y),
        "negative_control": evaluate(permute_ids(rows, rng), synth_y),
    }


if __name__ == "__main__":
    warnings.simplefilter("error", ConvergenceWarning)
    with threadpool_limits(1):
        print(json.dumps(main(), indent=2))
