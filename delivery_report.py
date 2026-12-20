import numpy as np

MODELS = ("ability", "style", "history", "interaction")
BASELINES = MODELS[:3]
PERIODS = (("development", 2018, 2025), ("exploratory_2026", 2026, 2026))
SUBSETS = ("all", "unseen")


def summarize(results):
    def year(row):
        return int(str(row["date"])[:4])

    def block(rows):
        rows = [r for r in rows if int(r.get("n", 0)) > 0]
        if not rows:
            return None
        total_n = sum(int(r["n"]) for r in rows)
        total = {m: sum(float(r["loss"][m]) for r in rows) for m in MODELS}
        years = sorted({year(r) for r in rows})
        per_year, delivery, loss_sum = {}, [], []
        for y in years:
            part = [r for r in rows if year(r) == y]
            ny = sum(int(r["n"]) for r in part)
            sums = {m: sum(float(r["loss"][m]) for r in part) for m in MODELS}
            per_year[str(y)] = {m: sums[m] / ny for m in MODELS}
            delivery.append(ny)
            loss_sum.append([sums[m] for m in MODELS])
        delivery = np.asarray(delivery, dtype=float)
        loss_sum = np.asarray(loss_sum, dtype=float)
        diff = loss_sum[:, 3:4] - loss_sum[:, :3]
        dper = diff / delivery[:, None]
        delta = (dper * delivery[:, None]).sum(axis=0) / delivery.sum()
        ci = None
        if len(years) > 1:
            rng = np.random.default_rng(0)
            idx = rng.integers(0, len(years), size=(5000, len(years)))
            w = delivery[idx]
            boot = (dper[idx] * w[:, :, None]).sum(axis=1) / w.sum(axis=1)[:, None]
            ci = np.percentile(boot, [2.5, 97.5], axis=0).T
        interaction = {}
        for j, name in enumerate(BASELINES):
            interval = None if ci is None else [float(x) for x in ci[j]]
            interaction[name] = {"delta": float(delta[j]), "bootstrap_95": interval}
        return {
            "n": int(total_n),
            "match_count": len({r["id"] for r in rows}),
            "log_loss": {m: total[m] / total_n for m in MODELS},
            "per_year_log_loss": per_year,
            "interaction_minus_baseline": interaction,
        }

    out = {}
    for period, first, last in PERIODS:
        out[period] = {}
        for subset in SUBSETS:
            rows = [
                r
                for r in results
                if r.get("subset") == subset and first <= year(r) <= last
            ]
            out[period][subset] = block(rows)
    return out
