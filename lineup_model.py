import warnings
from datetime import date, datetime
import numpy as np
from sklearn.exceptions import ConvergenceWarning
from sklearn.feature_extraction import DictVectorizer
from sklearn.linear_model import LogisticRegression


def features(row, mode, perm=None):
    league = row["league"]
    result = {
        f"{league}:team:{row['teams'][0]}": 0.18,
        f"{league}:team:{row['teams'][1]}": -0.18,
        f"{league}:toss": 0.10 * row["toss"],
        f"{league}:bat": 0.10 * row["bat"],
    }
    if mode != "franchise":
        perm = perm or {}
        for side, sign in ((0, 0.06), (1, -0.06)):
            for pid in row["players"][side]:
                if mode == "shuffled" and league != "ipl":
                    pid = perm.get(pid, pid)
                result[f"p:{pid}"] = sign
    return result


def _iso_day(value):
    if isinstance(value, datetime):
        value = value.date()
    return value if isinstance(value, date) else date.fromisoformat(str(value)[:10])


def _ids(rows):
    return {pid for row in rows for side in row["players"] for pid in side}


def _end_day(row):
    return _iso_day(row["end"])


def _fit(rows, mode, perm, test, day):
    if not rows:
        return [0.5] * len(test)
    vectorizer = DictVectorizer()
    x_train = vectorizer.fit_transform([features(row, mode, perm) for row in rows])
    y = np.array([row["y"] for row in rows])
    if len(np.unique(y)) < 2:
        raise ValueError("one class")
    weights = np.array([0.5 ** ((day - _end_day(row)).days / 730.0) for row in rows])
    model = LogisticRegression(
        fit_intercept=False,
        C=1,
        solver="liblinear",
        tol=1e-7,
        max_iter=200,
        random_state=0,
    )
    with warnings.catch_warnings():
        warnings.simplefilter("error", ConvergenceWarning)
        model.fit(x_train, y, sample_weight=weights)
    x_test = vectorizer.transform([features(row, mode, perm) for row in test])
    return model.predict_proba(x_test)[:, int(np.flatnonzero(model.classes_ == 1)[0])]


def predict(history, test):
    if not history:
        raise ValueError("history must not be empty")
    if not test:
        return []
    days = {_iso_day(row["date"]) for row in test}
    if len(days) != 1:
        raise ValueError("test rows must be same-day")
    if any(row["league"] != "ipl" for row in test):
        raise ValueError("test rows must be IPL")
    day = days.pop()
    if any(_end_day(row) >= day for row in history):
        raise ValueError("history must end before the test date")
    ipl = [row for row in history if row["league"] == "ipl"]
    external = [row for row in history if row["league"] != "ipl"]
    # Include debutants in the placebo, but never another fixture's lineup.
    if len(test) > 1:
        return [predict(history, [row])[0] for row in test]
    common = sorted((_ids(ipl) | _ids(test)) & _ids(external))
    perm = (
        dict(zip(common, np.random.default_rng(42).permutation(common)))
        if common
        else {}
    )
    training = {
        "franchise": ipl,
        "domestic": ipl,
        "linked": history,
        "shuffled": history,
    }
    fitted = {mode: _fit(training[mode], mode, perm, test, day) for mode in training}
    return [
        {mode: float(fitted[mode][i]) for mode in training} for i in range(len(test))
    ]
