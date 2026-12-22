"""Which fitted model file each league and year uses. Pins are reviewed by hand."""

from pathlib import Path

from scoreboard_artifact import load_artifact

ROOT = Path(__file__).resolve().parent.parent
V1 = {
    ("bbl", 2026): (
        "artifact-parity-results/bbl-2026.json",
        "b36db06b137e4f151b7dd9fb11b94952c0470bc868682a6736c18deae250b5df",
    ),
}


def scoreboard_v1(league, year):
    """Path and pin for the ledger, after checking the file still matches."""
    if (league, year) not in V1:
        raise LookupError(f"No approved scoreboard v1 file for {league} {year}")
    name, pin = V1[league, year]
    load_artifact(ROOT / name, pin, league, year)
    return ROOT / name, pin
