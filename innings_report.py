import metrics
import numpy as np
from scipy.special import expit, ndtri

LEVELS = np.array([x / 100.0 for x in range(5, 100, 10)])


def _finite(x):
    try:
        return bool(np.isfinite(float(x)))
    except (TypeError, ValueError, OverflowError):
        return False


def _mean(values):
    return float(np.mean(values)) if values else None


def _pinball_mean(y, quantiles):
    diff = y - np.asarray(quantiles, dtype=float)
    return float(np.mean(np.maximum(LEVELS * diff, (LEVELS - 1.0) * diff)))


def _json(x):
    if isinstance(x, dict):
        return {str(k): _json(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [_json(v) for v in x]
    if isinstance(x, np.ndarray):
        return _json(x.tolist())
    if isinstance(x, np.generic):
        return _json(x.item())
    if isinstance(x, float) and not np.isfinite(x):
        return None
    if x is None or isinstance(x, (str, int, float, bool)):
        return x
    return x.isoformat() if hasattr(x, "isoformat") else str(x)


def summarize(rows):
    rows = list(rows)
    eligible = [r for r in rows if r.get("eligible")]
    scored = [r for r in eligible if _finite(r.get("score"))]
    mae = {
        k: [] for k in ("par", "sim_mean", "forecast_mean", "forecast_q10grid_median")
    }
    pinball = {"q10grid": [], "gaussian": []}
    coverage = {"q10grid": [], "gaussian": []}
    wicket_mse = {"w1": [], "w2": []}
    losses, counts = [], np.arange(11)
    for row in scored:
        score = float(row["score"])
        f = row.get("forecast") or {}
        q = sorted(float(x) for x in f.get("q10grid", ()))
        if len(q) == 10 and all(np.isfinite(q)):
            mae["forecast_q10grid_median"].append(abs(score - float(np.median(q))))
            pinball["q10grid"].append(_pinball_mean(score, q))
            coverage["q10grid"].append(float(q[0] <= score <= q[-1]))
        mean, sd = f.get("mean"), f.get("sd")
        if _finite(mean):
            mean = float(mean)
            mae["forecast_mean"].append(abs(score - mean))
            if _finite(sd):
                gaussian = [mean + float(sd) * float(ndtri(t)) for t in LEVELS]
                pinball["gaussian"].append(_pinball_mean(score, gaussian))
                coverage["gaussian"].append(float(gaussian[0] <= score <= gaussian[-1]))
        for key in ("par", "sim_mean"):
            if _finite(row.get(key)):
                mae[key].append(abs(score - float(row[key])))
        for key in ("w1", "w2"):
            probs = f.get(key + "_probs")
            if isinstance(probs, dict):
                probs = [probs.get(i, probs.get(str(i), 0.0)) for i in range(11)]
            if _finite(row.get(key)) and probs is not None and len(probs) == 11:
                expected = float(np.dot(np.asarray(probs, dtype=float), counts))
                wicket_mse[key].append((expected - float(row[key])) ** 2)
    for row in scored:
        score, f = float(row["score"]), row.get("forecast") or {}
        req = (f.get("logit_at_par"), f.get("slope"), row.get("par"), row.get("y"))
        if all(_finite(x) for x in req):
            p = float(
                expit(
                    float(f["logit_at_par"])
                    + float(f["slope"]) * (score - float(row["par"]))
                )
            )
            if row.get("first") == row["teams"][0]:
                p = 1.0 - p
            p = min(max(p, 1e-15), 1.0 - 1e-15)
            y = float(row["y"])
            losses.append(-(y * np.log(p) + (1.0 - y) * np.log(1.0 - p)))
    out = {
        "n_rows": len(rows),
        "n_eligible": len(eligible),
        "n_scored": len(scored),
        "metrics": {
            "all": metrics.evaluate(rows),
            "matched_eligible": metrics.evaluate(eligible),
        },
        "first_score_mae": {k: _mean(v) for k, v in mae.items()},
        "mean_pinball_loss": {k: _mean(v) for k, v in pinball.items()},
        "interval_90_coverage": {k: _mean(v) for k, v in coverage.items()},
        "wicket_count_mse": {k: _mean(v) for k, v in wicket_mse.items()},
        "actual_target_diagnostic": {"log_loss": _mean(losses), "n": len(losses)},
    }
    return _json(out)
