import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler


def fit(x, y, train, test):
    x = np.asarray(x, dtype=float)
    y = np.asarray(y)
    train = np.asarray(train, dtype=int)
    test = np.asarray(test, dtype=int)
    scaler = StandardScaler().fit(x[train])
    clf = LogisticRegression(
        C=0.01, solver="lbfgs", multi_class="multinomial", max_iter=1500
    )
    clf.fit(scaler.transform(x[train]), y[train])
    if not np.isin(y[test], clf.classes_).all():
        raise ValueError("Unseen outcome class")
    p = np.zeros((len(test), 6))
    p[:, clf.classes_] = clf.predict_proba(scaler.transform(x[test]))
    return p


def scores(rows, y, matrices, truth):
    ids = np.array([r["id"] for r in rows], dtype=str)
    years = np.array([r["year"] for r in rows], dtype=int)
    legal = np.array([r["legal"] for r in rows], dtype=bool)
    B = matrices["B"]
    complete_models = {"B": B, "diagnostic": np.hstack((B, truth))}
    subsets = [
        ("all", np.ones(len(rows), dtype=bool), matrices),
        ("complete_legal", legal & (truth.sum(axis=1) == 3), complete_models),
    ]
    out = []
    for subset, mask, models in subsets:
        for year in range(2021, 2025):
            train = np.where(mask & (years >= 2020) & (years < year))[0]
            test = np.where(mask & (years == year))[0]
            if not len(train) or not len(test):
                raise ValueError(year)
            print(subset, year, len(train), len(test), flush=True)
            match_ids, inverse, counts = np.unique(
                ids[test], return_inverse=True, return_counts=True
            )
            recs = [
                {
                    "year": year,
                    "id": str(mid),
                    "subset": subset,
                    "n": int(counts[i]),
                    "loss": {},
                    "wicket": {},
                    "boundary": {},
                }
                for i, mid in enumerate(match_ids)
            ]
            yt = y[test]
            ix = np.arange(len(test))
            for model, x in models.items():
                p = fit(x, y, train, test)
                vals = {
                    "loss": -np.log(p[ix, yt]),
                    "wicket": -np.log(np.where(yt == 4, p[:, 4], 1 - p[:, 4])),
                    "boundary": -np.log(
                        np.where(
                            (yt == 2) | (yt == 3),
                            p[:, 2] + p[:, 3],
                            1 - p[:, 2] - p[:, 3],
                        )
                    ),
                }
                for metric, value in vals.items():
                    sums = np.bincount(inverse, weights=value, minlength=len(match_ids))
                    for i in range(len(match_ids)):
                        recs[i][metric][model] = float(sums[i])
            out.extend(recs)
    return out
