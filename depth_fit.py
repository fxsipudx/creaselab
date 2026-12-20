import numpy as np
from sklearn.feature_extraction import DictVectorizer
from sklearn.linear_model import Ridge

from depth_features import MODELS
from progression_fit import _binary_loss, predict


def matrices(rows):
    vec = DictVectorizer(sparse=True)
    vec.fit(r[2] for r in rows if r[1] < 2023)
    X = vec.transform(r[2] for r in rows).tocsr()
    names = np.array([n[0] for n in vec.feature_names_])
    y = np.array([r[3] for r in rows], dtype=int)
    years = np.array([r[1] for r in rows], dtype=int)
    return X, names, y, years


def evaluate(rows):
    X, names, y, years = matrices(rows)
    train = years < 2023
    test = np.flatnonzero(years >= 2023)
    keys = np.array([rows[i][0] for i in test])
    uniq, first, inv = np.unique(keys, return_index=True, return_inverse=True)
    n = np.bincount(inv, minlength=len(uniq))
    yt = y[test]
    team = np.array([r[4] for r in rows], dtype=float)
    loss, boundary, wicket, runs = {}, {}, {}, {}
    for model, blocks in MODELS.items():
        p = np.clip(predict(X, names, y, years, blocks), 1e-15, 1.0)
        ll = -np.log(p[np.arange(len(yt)), yt])
        loss[model] = np.bincount(inv, weights=ll, minlength=len(uniq))
        boundary[model] = np.bincount(
            inv, weights=_binary_loss(p[:, 2], yt == 2), minlength=len(uniq)
        )
        wicket[model] = np.bincount(
            inv, weights=_binary_loss(p[:, 3], yt == 3), minlength=len(uniq)
        )
        cols = np.isin(names, list(blocks))
        reg = Ridge(alpha=100, solver="lsqr", tol=1e-6)
        reg.fit(X[train][:, cols], team[train])
        err = (team[test] - reg.predict(X[test][:, cols])) ** 2
        runs[model] = np.bincount(inv, weights=err, minlength=len(uniq))
    out = []
    for i in range(len(uniq)):
        src = rows[test[first[i]]]
        out.append(
            {
                "id": src[0],
                "year": int(src[1]),
                "n": int(n[i]),
                "loss": {m: float(v[i]) for m, v in loss.items()},
                "boundary": {m: float(v[i]) for m, v in boundary.items()},
                "wicket": {m: float(v[i]) for m, v in wicket.items()},
                "runs": {m: float(v[i]) for m, v in runs.items()},
            }
        )
    return out
