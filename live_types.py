import numpy as np
from sklearn.feature_extraction import DictVectorizer
from sklearn.linear_model import LogisticRegression
from sequence_features import features

FIELDS = ("length", "line", "variation")
LEVELS = (
    ("FULL", "FULL_TOSS", "GOOD_LENGTH", "SHORT", "SHORT_OF_A_GOOD_LENGTH", "YORKER"),
    (
        "OUTSIDE_OFFSTUMP",
        "ON_THE_STUMPS",
        "DOWN_LEG",
        "WIDE_OUTSIDE_OFFSTUMP",
        "WIDE_DOWN_LEG",
    ),
    (
        "stock",
        "leg spinner",
        "off cutter",
        "off break",
        "googly",
        "slower",
        "quicker",
        "arm",
        "out-swinging",
        "in-swinging",
        "leg cutter",
        "seaming in",
        "seaming away",
    ),
)
OFFSETS = (0, 6, 11, 24)


def _target(row, field):
    return (row.get("targets") or {}).get(field)


def _feature_dict(row):
    return {k: v for k, v in features(row).items() if k.startswith(("A:", "B:", "U:"))}


def encode(rows):
    rows = list(rows)
    out = np.zeros((len(rows), 24), dtype=float)
    for fi, (field, levels) in enumerate(zip(FIELDS, LEVELS)):
        lookup = {v: j for j, v in enumerate(levels)}
        for i, row in enumerate(rows):
            value = _target(row, field)
            if value:
                out[i, OFFSETS[fi] + lookup[value]] = 1.0
    return out


def _fit_block(xtrain, xtest, yvalues, levels):
    block = np.zeros((xtest.shape[0], len(levels)))
    mask = np.array([bool(v) for v in yvalues])
    if not mask.any():
        raise ValueError("No earlier observations")
    ytrain = [v for v, keep in zip(yvalues, mask) if keep]
    if len(set(ytrain)) == 1:
        only = ytrain[0]
        block[:, levels.index(only)] = 1.0
        return block
    clf = LogisticRegression(C=0.1, max_iter=4000, solver="lbfgs")
    clf.fit(xtrain[mask], ytrain)
    prob = clf.predict_proba(xtest)
    for j, cls in enumerate(clf.classes_):
        block[:, levels.index(cls)] = prob[:, j]
    return block


def predict_types(rows):
    rows = list(rows)
    out = np.full((len(rows), 24), np.nan)
    years = np.array([int(r["year"]) for r in rows])
    feat_rows = [_feature_dict(r) for r in rows]
    for year in sorted(set(years))[1:]:
        train = np.flatnonzero(years < year)
        test = np.flatnonzero(years == year)
        vec = DictVectorizer(sparse=True)
        xtrain = vec.fit_transform([feat_rows[i] for i in train])
        xtest = vec.transform([feat_rows[i] for i in test])
        for fi, (field, levels) in enumerate(zip(FIELDS, LEVELS)):
            yvalues = [_target(rows[i], field) for i in train]
            block = _fit_block(xtrain, xtest, yvalues, levels)
            out[test, OFFSETS[fi] : OFFSETS[fi + 1]] = block
    return out


def adapt(rows, p, alpha=12):
    rows = list(rows)
    p = np.asarray(p, dtype=float)
    out = np.empty_like(p)
    actual = encode(rows)
    counts = {}
    for i, row in enumerate(rows):
        key = (row["id"], row["inn"], row["bowler"])
        count = counts.setdefault(key, np.zeros(24))
        for fi in range(len(FIELDS)):
            a, b = OFFSETS[fi], OFFSETS[fi + 1]
            out[i, a:b] = (alpha * p[i, a:b] + count[a:b]) / (alpha + count[a:b].sum())
        count += actual[i]
    return out
