"""Offline compiler and replay parity check for annual scoreboard-v1 artifacts."""

import argparse
import io
import json
from datetime import date
from pathlib import Path

import numpy as np
from threadpoolctl import threadpool_limits

import cricket
import scoreboard
from scoreboard_artifact import (
    LEAGUES,
    POINTS,
    SOURCES,
    canonical,
    design,
    load_artifact,
    sha,
)


def compile_year(matches, league, year, archive_hash, *, allow_year_gap=False):
    if (LEAGUES, POINTS) != (scoreboard.LEAGUES, scoreboard.POINTS):
        raise ValueError("Runtime schema drift")
    _, history, table, through = scoreboard.replay(matches, start=year, until=year)
    if not through or (
        not allow_year_gap and date.fromisoformat(through).year != year - 1
    ):
        raise ValueError(
            f"{league} {year}: expected prior-year data, through={through}"
        )
    scaler, logit = scoreboard.model(history)
    if logit.classes_.tolist() != [0, 1]:
        raise ValueError("Unexpected class order")
    return canonical(
        dict(
            schema=1,
            model="scoreboard-v1",
            league=league,
            year=year,
            through=through,
            archive_hash=archive_hash,
            table=table.tolist(),
            scaler_mean=scaler.mean_.tolist(),
            scaler_scale=scaler.scale_.tolist(),
            coef=logit.coef_[0].tolist(),
            intercept=float(logit.intercept_[0]),
            code={
                name: sha(Path(__file__).with_name(name).read_bytes())
                for name in SOURCES
            },
        )
    )


def build(league, year, out, verify=False, *, allow_year_gap=False):
    raw = Path(league + "_json.zip").read_bytes()
    matches = cricket.load(io.BytesIO(raw))
    archive_hash = sha(raw)
    references = {}
    if verify:
        rows = scoreboard.replay(matches)[0]
        saved = json.loads(
            (Path("scoreboard-results") / league / "predictions.json").read_text()
        )
        if rows != saved or not rows:
            raise ValueError(f"Saved replay mismatch: {league}")
        for row in rows:
            references.setdefault(row["year"], []).append(row)
    else:
        references[year] = []
    for season, batch in references.items():
        data = compile_year(
            matches,
            league,
            season,
            archive_hash,
            allow_year_gap=verify or allow_year_gap,
        )
        digest = sha(data)
        path = out / f"{league}-{season}.json"
        with path.open("xb") as f:
            f.write(data)
        artifact = load_artifact(path, digest, league, season)
        table = np.array(artifact.table)
        worst = 0.0
        for r in batch:
            state = r["state"]
            if r["through"] != artifact.through or not np.array_equal(
                design(state, artifact.table), scoreboard.design(state, table)
            ):
                raise ValueError("Feature or cutoff mismatch")
            worst = max(worst, abs(artifact.predict(state) - r["p"]))
        if worst > 1e-15:
            raise ValueError(f"Parity failed: {league} {season}: {worst}")
        print(path, digest, len(batch), worst, flush=True)
        yield path.name, dict(
            sha256=digest,
            checkpoints=len(batch),
            max_error=worst,
            through=artifact.through,
            year_gap=date.fromisoformat(artifact.through).year != season - 1,
        )


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--league", choices=LEAGUES)
    p.add_argument(
        "--allow-year-gap",
        action="store_true",
        help="Allow a reviewed missing prior calendar year for one league",
    )
    mode = p.add_mutually_exclusive_group(required=True)
    mode.add_argument("--year", type=int)
    mode.add_argument("--verify-history", action="store_true")
    args = p.parse_args()
    if args.allow_year_gap and (not args.league or args.verify_history):
        p.error("--allow-year-gap requires --league and --year")
    if args.year is not None and not 1 <= args.year <= 9999:
        p.error("Invalid year")
    args.out.mkdir(parents=True, exist_ok=False)
    report = {}
    with threadpool_limits(1):
        for league in [args.league] if args.league else LEAGUES:
            report.update(
                build(
                    league,
                    args.year,
                    args.out,
                    args.verify_history,
                    allow_year_gap=args.allow_year_gap,
                )
            )
    (args.out / "manifest.json").write_bytes(canonical(report))


if __name__ == "__main__":
    main()
