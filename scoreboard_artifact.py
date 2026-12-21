"""Standard-library-only, pinned scoreboard-v1 inference."""

import hashlib
import json
import math
import re
from dataclasses import dataclass
from datetime import date
from pathlib import Path


POINTS = ("first6", "first10", "first15", "break", "chase6", "chase10", "chase15")
LEAGUES = ("ipl", "bbl", "cpl", "psl", "sma")
SOURCES = (
    "scoreboard.py",
    "resource_value.py",
    "cricket.py",
    "scoreboard_artifact.py",
    "compile_scoreboard.py",
)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def canonical(data):
    return json.dumps(
        data, sort_keys=True, allow_nan=False, separators=(",", ":")
    ).encode()


def design(state, table):
    """Portable mirror of the frozen 10 shared + 70 checkpoint features."""
    point, score, w, target, limit = (
        state[k] for k in ("point", "score", "wickets", "target", "limit")
    )
    if point not in POINTS or any(type(v) is not int for v in (score, w, limit)):
        raise ValueError("Invalid checkpoint or noninteger state")
    first = point.startswith("first")
    elapsed = 0 if point == "break" else 6 * int(point[5:])
    if score < 0 or not 0 <= w <= 10 or not elapsed < limit <= 120:
        raise ValueError("Invalid score, wickets or innings length")
    if first and target is not None:
        raise ValueError("First innings cannot know the target")
    if not first and (type(target) is not int or target <= score or w == 10):
        raise ValueError("Need an active chase or innings-break target")
    if point == "break" and (score or w):
        raise ValueError("Invalid break")
    left = limit - elapsed
    remaining = table[left][w]
    margin = (
        score + remaining - table[limit][0] if first else target - 1 - score - remaining
    )
    rate = 0 if first else (target - score) / left
    values = [
        1,
        margin,
        margin / math.sqrt(left),
        remaining,
        w,
        w * w,
        rate,
        rate * w,
        score,
        0 if first else target - 1 - table[limit][0],
    ]
    features = values + [0.0] * 70
    index = 10 * (1 + POINTS.index(point))
    features[index : index + 10] = values
    return features


def number(x):
    if type(x) not in (int, float) or not math.isfinite(x):
        raise ValueError("Expected finite number")
    return x


def vector(v, n):
    if not isinstance(v, list) or len(v) != n:
        raise ValueError("Invalid artifact dimensions")
    return tuple(map(number, v))


@dataclass(frozen=True)
class Artifact:
    league: str
    year: int
    through: str
    archive_hash: str
    artifact_hash: str
    table: tuple
    mean: tuple
    scale: tuple
    coef: tuple
    intercept: float

    def predict(self, state):
        x = design(state, self.table)
        z = self.intercept + math.fsum(
            ((v - m) / s) * c
            for v, m, s, c in zip(x, self.mean, self.scale, self.coef, strict=True)
        )
        if z >= 0:
            return 1 / (1 + math.exp(-z))
        e = math.exp(z)
        return e / (1 + e)


def load_artifact(path, expected_hash, league, year):
    raw = Path(path).read_bytes()
    if sha(raw) != expected_hash:
        raise ValueError("Artifact SHA-256 mismatch")
    d = json.loads(raw)
    fields = {
        "schema",
        "model",
        "league",
        "year",
        "through",
        "archive_hash",
        "code",
        "table",
        "scaler_mean",
        "scaler_scale",
        "coef",
        "intercept",
    }
    if (
        not isinstance(d, dict)
        or set(d) != fields
        or canonical(d) != raw
        or type(d["schema"]) is not int
        or d["schema"] != 1
        or d["model"] != "scoreboard-v1"
    ):
        raise ValueError("Invalid scoreboard artifact schema or encoding")
    if (
        league not in LEAGUES
        or d["league"] != league
        or type(d["year"]) is not int
        or d["year"] != year
        or not 1 <= year <= 9999
    ):
        raise ValueError("Artifact league/year mismatch")
    through = d["through"]
    if (
        not isinstance(through, str)
        or date.fromisoformat(through).year >= year
        or date.fromisoformat(through).isoformat() != through
    ):
        raise ValueError("Invalid training cutoff")
    if (
        not isinstance(d["code"], dict)
        or set(d["code"]) != set(SOURCES)
        or not all(
            isinstance(h, str) and re.fullmatch("[0-9a-f]{64}", h)
            for h in [d["archive_hash"], *d["code"].values()]
        )
    ):
        raise ValueError("Invalid provenance")
    if d["code"]["scoreboard_artifact.py"] != sha(Path(__file__).read_bytes()):
        raise ValueError("Artifact requires a different inference implementation")
    if not isinstance(d["table"], list) or len(d["table"]) != 121:
        raise ValueError("Invalid resource table")
    table = tuple(vector(row, 11) for row in d["table"])
    scale = vector(d["scaler_scale"], 80)
    if (
        min(scale) <= 0
        or any(table[0])
        or any(row[-1] or min(row) < 0 for row in table)
    ):
        raise ValueError("Invalid scale or resource boundary")
    return Artifact(
        league,
        year,
        through,
        d["archive_hash"],
        expected_hash,
        table,
        vector(d["scaler_mean"], 80),
        scale,
        vector(d["coef"], 80),
        number(d["intercept"]),
    )
