"""Lengths each batter is slower or quicker from than most against pace, and which fast bowlers bowl there most.

    PYTHONPATH=. python -m companion.bowlto

Rules and exam: docs/research/how-to-bowl.md. Spin failed that exam, so it is not exported.
"""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.append(str(ROOT / "judge"))

import bowlto1  # noqa: E402
import weak1  # noqa: E402
from companion.captain import espn  # noqa: E402

LINE = 0.03
# The exam, 2024-26: runs a ball on the named length against the batter's other balls.
PASSED = dict(slow=-0.09, strong=0.09)


def main():
    d, ids = weak1.facts(), espn()
    d = d[d.spin == 0]
    a, _ = bowlto1.record(d)
    kept = d.batid.value_counts()
    bats = {ids[p]: {} for p, n in kept.items() if n >= 200 and p in ids}
    for (p, _, k), v in a.items():
        if p in ids and abs(v) >= LINE:
            bats[ids[p]][k] = round(v, 3)
    usual = d.length.value_counts(normalize=True).reindex(range(6))
    n = d.groupby(["bowlid", "length"]).size().unstack(fill_value=0).reindex(columns=range(6), fill_value=0)
    bowls = {ids[p]: [round((c + weak1.K * u) / (r.sum() + weak1.K), 3) for c, u in zip(r, usual)] for p, r in n.iterrows() if r.sum() >= 200 and p in ids}
    out = dict(through=d.d.max(), passed=PASSED, usual=[round(u, 3) for u in usual], bats=bats, bowls=bowls)
    (ROOT / "website/data/bowlto-data.js").write_text(f"var BOWLTO={json.dumps(out, separators=(',', ':'), allow_nan=False)};\n")
    print(len(bats), "batters,", sum(bool(b) for b in bats.values()), "with a named length;", len(bowls), "fast bowlers; through", out["through"])


if __name__ == "__main__":
    main()
