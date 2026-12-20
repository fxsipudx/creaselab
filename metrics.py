"""Evaluation metrics for binary IPL match forecasts.

Seasons are calendar years. Bootstrap differences are model minus baseline, so
positive values mean the model has worse log loss than the baseline.
"""

from datetime import date
import re
import warnings

import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import brier_score_loss, log_loss, roc_auc_score

_EPS = np.finfo(float).eps
_N_BINS = 10
_N_BOOTSTRAP = 2000
_BOOTSTRAP_SEED = 0
_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def _validate(rows):
    try:
        rows = list(rows)
    except TypeError as exc:
        raise ValueError("rows must be a non-empty sequence") from exc
    if not rows:
        raise ValueError("rows must be non-empty")

    parsed = []
    model_names = None
    for row in rows:
        if not isinstance(row, dict):
            raise ValueError("each row must be a dict")
        try:
            date_text, y, probs = row["date"], row["y"], row["probs"]
        except KeyError as exc:
            raise ValueError("each row requires date, y, and probs") from exc

        if not isinstance(date_text, str) or not _DATE_RE.match(date_text):
            raise ValueError("date must use YYYY-MM-DD")
        try:
            match_date = date.fromisoformat(date_text)
        except ValueError as exc:
            raise ValueError("date must be a valid calendar date") from exc

        if isinstance(y, bool) or not isinstance(y, (int, np.integer)) or y not in (0, 1):
            raise ValueError("y must be integer 0 or 1")
        if not isinstance(probs, dict) or not probs:
            raise ValueError("probs must be a non-empty dict")
        if any(not isinstance(name, str) for name in probs):
            raise ValueError("model names must be strings")

        names = set(probs)
        if model_names is None:
            model_names = names
        elif names != model_names:
            raise ValueError("every row must contain the same models")

        clean_probs = {}
        for name, prob in probs.items():
            try:
                prob = float(prob)
            except (TypeError, ValueError) as exc:
                raise ValueError(f"probability for {name!r} must be numeric") from exc
            if not np.isfinite(prob) or prob < 0.0 or prob > 1.0:
                raise ValueError(f"probability for {name!r} must be in [0, 1]")
            clean_probs[name] = prob

        parsed.append({"season": match_date.year, "y": int(y), "probs": clean_probs})

    return parsed, sorted(model_names)


def _losses(y, p):
    pc = np.clip(p, _EPS, 1.0 - _EPS)
    return -(y * np.log(pc) + (1.0 - y) * np.log1p(-pc))


def _reliability_bins(y, p):
    assignments = np.clip((p * _N_BINS).astype(int), 0, _N_BINS - 1)
    bins = []
    for index in range(_N_BINS):
        mask = assignments == index
        count = int(mask.sum())
        bins.append(
            {
                "bin": index,
                "lower": round(index / _N_BINS, 10),
                "upper": round((index + 1) / _N_BINS, 10),
                "count": count,
                "mean_predicted": float(p[mask].mean()) if count else None,
                "observed_rate": float(y[mask].mean()) if count else None,
            }
        )
    return bins


def _calibration(y, p):
    empty = {"intercept": None, "slope": None}
    pc = np.clip(p, _EPS, 1.0 - _EPS)
    x = np.log(pc) - np.log1p(-pc)
    if np.unique(y).size < 2 or np.unique(x).size < 2:
        return empty
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            fit = LogisticRegression(C=1e9, solver="lbfgs", max_iter=1000)
            fit.fit(x.reshape(-1, 1), y)
        intercept = float(fit.intercept_[0])
        slope = float(fit.coef_[0, 0])
    except (ValueError, FloatingPointError, np.linalg.LinAlgError):
        return empty
    if not np.isfinite(intercept) or not np.isfinite(slope):
        return empty
    return {"intercept": intercept, "slope": slope}


def _accuracy(y, p):
    correct = np.where(p == 0.5, 0.5, ((p > 0.5).astype(int) == y).astype(float))
    return float(correct.mean())


def _comparison(diff, inverse, counts, draws, denominators):
    result = {"difference": float(diff.mean()), "ci95": None}
    if draws is not None:
        season_sums = np.bincount(inverse, weights=diff, minlength=len(counts))
        boot = season_sums[draws].sum(axis=1) / denominators
        low, high = np.percentile(boot, [2.5, 97.5])
        result["ci95"] = [float(low), float(high)]
    return result


def evaluate(rows):
    """Return JSON-serializable forecast metrics for every model in rows."""
    parsed, model_names = _validate(rows)
    y = np.array([row["y"] for row in parsed], dtype=float)
    seasons = np.array([row["season"] for row in parsed], dtype=int)
    probs = {
        name: np.array([row["probs"][name] for row in parsed], dtype=float)
        for name in model_names
    }

    season_ids, inverse = np.unique(seasons, return_inverse=True)
    counts = np.bincount(inverse, minlength=len(season_ids)).astype(float)
    if len(season_ids) > 1:
        rng = np.random.default_rng(_BOOTSTRAP_SEED)
        draws = rng.integers(0, len(season_ids), size=(_N_BOOTSTRAP, len(season_ids)))
        denominators = counts[draws].sum(axis=1)
    else:
        draws = denominators = None

    loss_by_model = {name: _losses(y, p) for name, p in probs.items()}
    output = {
        "n_matches": len(parsed),
        "seasons": [int(season) for season in season_ids],
        "models": {},
    }

    for name in model_names:
        p = probs[name]
        pc = np.clip(p, _EPS, 1.0 - _EPS)
        model_metrics = {
            "log_loss": float(log_loss(y, np.column_stack((1.0 - pc, pc)), labels=[0, 1])),
            "brier": float(brier_score_loss(y, p)),
            "accuracy": _accuracy(y, p),
            "roc_auc": float(roc_auc_score(y, p)) if np.unique(y).size == 2 else None,
            "reliability_bins": _reliability_bins(y, p),
            "calibration": _calibration(y, p),
        }
        for baseline in ("elo", "team", "coin", "transfer"):
            key = f"log_loss_difference_vs_{baseline}"
            if baseline in loss_by_model:
                diff = loss_by_model[name] - loss_by_model[baseline]
                model_metrics[key] = _comparison(diff, inverse, counts, draws, denominators)
            else:
                model_metrics[key] = {"difference": None, "ci95": None}
        output["models"][name] = model_metrics

    return output
