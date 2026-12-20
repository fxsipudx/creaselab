"""Matched-information comparison on the progression study's full design."""

import argparse
import hashlib
import json
import warnings
from pathlib import Path

import catboost
import numpy as np
import sklearn
from sklearn.exceptions import ConvergenceWarning
from sklearn.feature_extraction import DictVectorizer
from sklearn.linear_model import LogisticRegression
from threadpoolctl import threadpool_limits

from progression_data import stream
from progression_fit import MODELS, _features
from sequence_report import summarize


GRID = {"logit": (0.01, 0.1, 1.0), "trees": (60, 150, 300)}


def design(rows, cutoff, stop):
    train = [i for i, r in enumerate(rows) if r[1] < cutoff]
    test = [i for i, r in enumerate(rows) if cutoff <= r[1] < stop]

    def features(indices):
        for i in indices:
            yield {
                k: v for k, v in _features(rows[i]).items() if k[0] in MODELS["full"]
            }

    vec = DictVectorizer()
    xt = vec.fit_transform(features(train))
    xv = vec.transform(features(test))
    return xt, xv, np.array(train), np.array(test)


def probabilities(model, setting, xt, y, xv):
    if model == "logit":
        clf = LogisticRegression(
            C=setting, solver="lbfgs", max_iter=2500, multi_class="multinomial"
        )
    else:
        clf = catboost.CatBoostClassifier(
            iterations=setting,
            depth=6,
            learning_rate=0.08,
            loss_function="MultiClass",
            random_seed=42,
            thread_count=3,
            verbose=False,
            allow_writing_files=False,
        )
    clf.fit(xt, y)
    if not np.array_equal(clf.classes_, np.arange(5)):
        raise ValueError("Incomplete training classes")
    p = clf.predict_proba(xv)
    if not np.allclose(p.sum(axis=1), 1) or (p < 0).any():
        raise ValueError("Invalid probabilities")
    return p


def losses(p, y):
    return -np.log(np.maximum(p[np.arange(len(y)), y], 1e-15))


def fit(rows, y):
    xt, xv, tr, va = design(rows, 2021, 2023)
    settings = {}
    validation = {}
    for model, grid in GRID.items():
        scores = {
            v: float(losses(probabilities(model, v, xt, y[tr], xv), y[va]).mean())
            for v in grid
        }
        settings[model] = min(scores, key=scores.get)
        validation[model] = scores
    xt, xv, tr, te = design(rows, 2023, 2027)
    preds = {m: probabilities(m, v, xt, y[tr], xv) for m, v in settings.items()}
    return (
        te,
        preds,
        dict(settings=settings, validation=validation, train=len(tr), test=len(te)),
    )


def calibration(p, actual):
    # Equal-width bins, not quantiles fitted to the evaluation data.
    idx = np.minimum((p * 20).astype(int), 19)
    bins = []
    for j in np.unique(idx):
        mask = idx == j
        bins.append(
            dict(
                n=int(mask.sum()),
                forecast=float(p[mask].mean()),
                observed=float(actual[mask].mean()),
            )
        )
    return dict(
        bins=bins,
        ece=sum(b["n"] * abs(b["forecast"] - b["observed"]) for b in bins) / len(p),
    )


def report(rows, te, preds, y):
    ids, first, inv, counts = np.unique(
        [rows[i][0] for i in te],
        return_index=True,
        return_inverse=True,
        return_counts=True,
    )
    records = [
        dict(
            id=str(mid),
            year=rows[te[first[k]]][1],
            target=target,
            n=int(counts[k]),
            loss={},
        )
        for target in ("loss", "brier", "boundary", "dismissal")
        for k, mid in enumerate(ids)
    ]
    cal = {}
    for model, p in preds.items():
        cal[model] = {}
        values = {"loss": losses(p, y), "brier": ((p - np.eye(5)[y]) ** 2).sum(axis=1)}
        for label, j in (("boundary", 2), ("dismissal", 3)):
            cal[model][label] = calibration(p[:, j], y == j)
            values[label] = -np.log(
                np.maximum(np.where(y == j, p[:, j], 1 - p[:, j]), 1e-15)
            )
        for target, v in values.items():
            sums = np.bincount(inv, weights=v)
            for r, s in zip(
                (r for r in records if r["target"] == target), sums, strict=True
            ):
                r["loss"][model] = float(s)
    return records, dict(
        scores=summarize(records, list(preds), ["trees-logit"]), calibration=cal
    )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--league", choices=("ipl", "psl", "bbl", "cpl", "sma"), required=True
    )
    parser.add_argument("--out", type=Path, default=Path("architecture-results"))
    parser.add_argument("--synthetic", action="store_true")
    args = parser.parse_args()
    out = args.out / (args.league + ("-synthetic" if args.synthetic else ""))
    if out.exists():
        raise FileExistsError(out)
    path = args.league + "_json.zip"
    rows = list(stream(path))
    y = np.array([r[7] for r in rows])
    if args.synthetic:
        # An artificial interaction: established batters attack only in a chase under pressure.
        active = np.array(
            [r[4] >= 8 and r[2]["chase_required_runs_per_ball"] > 1.5 for r in rows]
        )
        p = np.tile([0.33, 0.42, 0.16, 0.05, 0.04], (len(y), 1))
        p[active] = [0.17, 0.27, 0.41, 0.11, 0.04]
        y = (np.random.default_rng(42).random((len(y), 1)) > p.cumsum(axis=1)).sum(
            axis=1
        )
    with threadpool_limits(1):
        warnings.simplefilter("error", ConvergenceWarning)
        te, preds, meta = fit(rows, y)
    records, metrics = report(rows, te, preds, y[te])
    meta.update(
        catboost=catboost.__version__,
        sklearn=sklearn.__version__,
        synthetic=args.synthetic,
    )
    meta["sha256"] = {
        f: hashlib.sha256(Path(f).read_bytes()).hexdigest()
        for f in (
            path,
            "architecture_study.py",
            "progression_data.py",
            "progression_fit.py",
            "sequence_report.py",
        )
    }
    out.mkdir(parents=True, exist_ok=False)
    for name, obj in (("matches", records), ("metrics", metrics), ("manifest", meta)):
        (out / (name + ".json")).write_text(
            json.dumps(obj, indent=2, allow_nan=False) + "\n"
        )
    np.savez_compressed(out / "probabilities.npz", idx=te, y=y[te], **preds)
    print(out, meta["settings"], metrics["scores"]["loss"]["means"])


if __name__ == "__main__":
    main()
