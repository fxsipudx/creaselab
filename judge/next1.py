"""Scoring for the next six balls. Rules: docs/research/next-six.md. No models here."""
import numpy as np

EDGES = np.array([4, 7, 10, 15])  # 0-3, 4-6, 7-9, 10-14, 15 or more


def box(runs, wickets):
    """0-4 no wicket, 5-9 at least one, by runs."""
    return np.searchsorted(EDGES, np.asarray(runs), side="right") + 5 * (np.asarray(wickets) > 0)


def rows(ids, exam=False):
    """Development rows, or the exam's. Asking for the exam is a deliberate act."""
    year = np.array([int(i[2]) for i in ids])
    return (year >= 2024) if exam else (year >= 2020) & (year <= 2023)


def loss(p, y):
    p = np.asarray(p, float)
    assert p.shape == (len(y), 10) and np.allclose(p.sum(1), 1, atol=1e-4) and (p > 0).all()
    return -np.log(p[np.arange(len(y)), y])


def change(new, old, match, level=0.90, seed=6, draws=10000):
    """Mean change in loss, each match weighing the same, and its range over redrawn matches."""
    _, inv = np.unique(match, return_inverse=True)
    v = np.bincount(inv, np.asarray(new) - np.asarray(old)) / np.bincount(inv)
    rng = np.random.default_rng(seed)
    q = [v[rng.integers(0, len(v), len(v))].mean() for _ in range(draws)]
    lo, hi = np.percentile(q, [50 - 50 * level, 50 + 50 * level])
    return float(v.mean()), float(lo), float(hi), len(v)


def tenth(p, y):
    """In the tenth most worried: said and happened, for a wicket and for 10 or more runs."""
    out = {}
    for name, cols in (("wicket", range(5, 10)), ("ten or more", (3, 4, 8, 9))):
        s, h = p[:, list(cols)].sum(1), np.isin(y, list(cols))
        top = s >= np.quantile(s, 0.9)
        out[name] = (round(float(s[top].mean()), 3), round(float(h[top].mean()), 3), round(float(h.mean()), 3))
    return out


if __name__ == "__main__":
    assert box([0, 3, 4, 6, 7, 9, 10, 14, 15, 30], [0] * 10).tolist() == [0, 0, 1, 1, 2, 2, 3, 3, 4, 4]
    assert box([3, 15], [1, 2]).tolist() == [5, 9]
    ids = [("ipl", "1", y, 0, 0, 1) for y in range(2019, 2027)]
    assert rows(ids).sum() == 4 and rows(ids, exam=True).sum() == 3 and not (rows(ids) & rows(ids, exam=True)).any()
    rng = np.random.default_rng(1)
    y, match = rng.integers(0, 10, 9000), np.repeat(np.arange(300), 30)
    flat = np.full((9000, 10), 0.1)
    good = flat * 0.9 + 0.1 * np.eye(10)[y]
    a = change(loss(good, y), loss(flat, y), match)
    assert a[2] < 0 and abs(change(loss(flat, y), loss(flat, y), match)[0]) < 1e-12
    miss = np.mean([change(rng.normal(size=9000), 0 * y, match, draws=400, seed=k)[2] < 0 for k in range(300)])
    print("scoring checks pass; a useless change looks good in", round(float(miss), 3), "of tries (5% expected)")
