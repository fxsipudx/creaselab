"""What the friend knows before a match: player records, head-to-heads and a control reader.

    python -m companion.knowledge

Reads the local archives, `leap-results/` leagues and ball facts. Writes numbers
only: no commentary text is stored in the page's data.
"""

import csv
import gzip
import json
import pickle
import re
import zipfile
from collections import defaultdict
from datetime import date
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
LEAP = ROOT / "leap-results"
SINCE = "2024-01-01"
CREDIT = {"bowled", "caught", "caught and bowled", "hit wicket", "lbw", "stumped"}
WORD = re.compile(r"[a-z][a-z'-]+")
FEATURES = 2500


def phase(over):
    return 0 if over < 6 else 1 if over < 15 else 2


def archives():
    yield from ((k, ROOT / f"{k}_json.zip") for k in ("ipl", "bbl", "psl", "cpl", "sma", "t20s_male"))
    yield from ((p.stem, p) for p in sorted((LEAP / "leagues").glob("*.zip")))


def records():
    """Recent T20 records by player and phase, and every batter-bowler meeting."""
    bat = defaultdict(lambda: np.zeros((3, 3)))  # phase x (balls, runs, outs)
    bowl = defaultdict(lambda: np.zeros((3, 3)))
    meet = defaultdict(lambda: [0, 0, 0])
    active, names, latest = set(), {}, {}
    for league, path in archives():
        with zipfile.ZipFile(path) as z:
            for name in z.namelist():
                if not name.endswith(".json"):
                    continue
                m = json.loads(z.read(name))
                info = m["info"]
                if info["gender"] != "male" or info.get("balls_per_over", 6) != 6:
                    continue
                reg, day = info["registry"]["people"], info["dates"][0]
                latest[league] = max(latest.get(league, ""), day)
                if league in ("ipl", "bbl") and day >= "2025-01-01":
                    for squad in info["players"].values():
                        active.update(reg[p] for p in squad)
                        names.update((reg[p], p) for p in squad)
                for inn in m["innings"]:
                    if inn.get("super_over"):
                        continue
                    for o in inn.get("overs", []):
                        h = phase(o["over"])
                        for b in o["deliveries"]:
                            x = b.get("extras", {})
                            out = any(w["kind"] in CREDIT for w in b.get("wickets", []))
                            gone = any(w["player_out"] == b["batter"] for w in b.get("wickets", []))
                            i, j, r = reg[b["batter"]], reg[b["bowler"]], b["runs"]["batter"]
                            legal = "wides" not in x
                            if legal:
                                k = meet[i, j]
                                k[0] += 1
                                k[1] += r
                                k[2] += out
                            if day >= SINCE:
                                if legal:
                                    bat[i][h] += (1, r, gone)
                                bowl[j][h] += (not {"wides", "noballs"} & set(x), r + x.get("wides", 0) + x.get("noballs", 0), out)
    return bat, bowl, meet, active, names, {k: latest[k] for k in ("ipl", "bbl")}


def control(rows):
    """Mis-hit share since 2025, by player, from the ball facts."""
    out = defaultdict(lambda: [0, 0])
    for r in rows:
        if r["d"] >= "2025-01-01" and not r["wide"]:
            c = out[r["batid"]]
            c[0] += 1
            c[1] += r["ctrl"] == "0"
    return out


def words(text):
    w = WORD.findall(text.lower())
    return set(w) | {a + " " + b for a, b in zip(w, w[1:])}


def reader(rows):
    """A small logistic model for "in control". Returns weights and held-out accuracy."""
    from scipy.sparse import csr_matrix
    from sklearn.linear_model import LogisticRegression

    texts, y, year, cache = [], [], [], {}
    for r in rows:
        if not r["tag"] or r["tag"][3] not in ("0", "1"):
            continue
        key = r["l"], r["i"]
        if key not in cache:
            with gzip.open(LEAP / "history" / f"{key[0]}-{key[1]}.json.gz", "rt") as f:
                q = sorted(json.load(f), key=lambda z: z["s"])
            cache = {key: {k: iter([a["txt"] for a in q if a["per"] == k]) for k in (1, 2)}}
        # rows keep the feed's order, so step through the innings together
        feed = cache[key].setdefault((r["k"], "list"), list(cache[key].get(r["k"], ())))
        texts.append(words(feed[r["n"]]))
        y.append(int(r["tag"][3]))
        year.append(int(r["d"][:4]))
    y, year = np.array(y), np.array(year)

    def fit(train):
        count = defaultdict(lambda: [0, 0])
        for i in np.where(train)[0]:
            for w in texts[i]:
                count[w][y[i]] += 1
        n1 = y[train].mean()
        score = {w: abs(a + b) ** 0.5 * abs(b / (a + b) - n1) for w, (a, b) in count.items() if a + b >= 40}
        vocab = {w: i for i, w in enumerate(sorted(score, key=score.get, reverse=True)[:FEATURES])}
        pairs = [(i, vocab[w]) for i, t in enumerate(texts) for w in t if w in vocab]
        x = csr_matrix((np.ones(len(pairs)), zip(*pairs)), (len(texts), len(vocab)))
        return vocab, x, LogisticRegression(C=0.3, max_iter=400).fit(x[train], y[train])

    vocab, x, m = fit(year <= 2022)
    test = year >= 2023
    p = m.predict_proba(x[test])[:, 1]
    sure = np.abs(p - 0.5) > 0.35
    report = dict(balls=int(test.sum()), right=float(((p > 0.5) == y[test]).mean()), guess=float(max(y[test].mean(), 1 - y[test].mean())), sure=float(sure.mean()), right_sure=float(((p > 0.5) == y[test])[sure].mean()), missed_called=float((y[test][p < 0.15] == 0).mean()))
    vocab, x, m = fit(year > 0)
    return dict(bias=round(float(m.intercept_[0]), 3), w={w: round(float(m.coef_[0][i]), 2) for w, i in vocab.items() if abs(m.coef_[0][i]) >= 0.05}), report


def main():
    with open(LEAP / "ballfacts.pkl", "rb") as f:
        rows = pickle.load(f)
    with open(LEAP / "people.csv", newline="") as f:
        espn = {r["identifier"]: [r[k] for k in ("key_cricinfo", "key_cricinfo_2", "key_cricinfo_3") if r.get(k)] for r in csv.DictReader(f)}
    bat, bowl, meet, active, names, through = records()
    miss = control(rows)
    people = {}
    for p in sorted(active):
        ids = espn.get(p) or []
        if not ids:
            continue
        row = dict(n=names[p])
        if bat[p][:, 0].sum() >= 60:
            row["bat"] = [[int(v) for v in h] for h in bat[p]]
        if bowl[p][:, 0].sum() >= 60:
            row["bowl"] = [[int(v) for v in h] for h in bowl[p]]
        if miss[p][0] >= 150:
            row["miss"] = [miss[p][0], round(miss[p][1] / miss[p][0], 3)]
        for i in ids:
            people[i] = row
    first = {p: (espn.get(p) or [None])[0] for p in active}
    pairs = {f"{first[a]}-{first[b]}": v for (a, b), v in meet.items() if a in active and b in active and first[a] and first[b] and (v[2] >= 3 or v[0] >= 30)}
    base = [[int(v) for v in sum(b[h] for b in bat.values())] for h in range(3)]
    over = [[int(v) for v in sum(b[h] for b in bowl.values())] for h in range(3)]
    everyone = [m for m in miss.values() if m[0] >= 150]
    text, report = reader(rows)
    data = dict(built=date.today().isoformat(), since=SINCE, through=through, people=people, meet=pairs, base=base, over=over, miss=round(sum(m[1] for m in everyone) / sum(m[0] for m in everyone), 3), reader=text)
    out = json.dumps(data, separators=(",", ":"), ensure_ascii=False)
    (ROOT / "website/data/friend-data.js").write_text(f"var FRIEND={out};\n")
    print(len(people), "players", len(pairs), "head-to-heads", len(text["w"]), "words", len(out) // 1024, "KB", "average mis-hit", data["miss"])
    print("control reader", {k: round(v, 3) for k, v in report.items()})
    print("active without an ESPN id", sum(not espn.get(p) for p in active), "of", len(active))


if __name__ == "__main__":
    main()
