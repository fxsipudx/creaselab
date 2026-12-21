# Portable scoreboard-v1 forecasts

This is an opt-in execution path, not a new forecast or a change to the
[prospective protocol](../INPLAY.md). Pre-match trees still need a dated
ratings replay. The annual key is the competition plus the scheduled
start's UTC calendar year, not the tournament season or issue date.
Before issuing around New Year, compare the venue's scheduled local date
with UTC. If years differ, flag a cutoff mismatch and withhold the pilot
comparison rather than silently switching artifacts. Melbourne Jan 1 at
18:15 AEDT is Jan 1 07:15 UTC; 09:00 AEDT is Dec 31 22:00 UTC.

## Offline build

From the repo root with pinned dependencies and the matching Cricsheet
archive, use a fresh output directory. Example for a historical year:

```sh
python compile_scoreboard.py --league ipl --year 2026 --out artifact-build-results
```

Omit `--league` for all five. The compiler replays only prior calendar
years for fitting. The archive hash covers the **entire** ZIP snapshot,
including any later records; `through` records the actual history cutoff.
An explicit build now requires a prior-year `through` by default. Only
use `--allow-year-gap` with an explicit `--league` and `--year` after
reviewing an actual gap. Historical verification allows gaps to reproduce
the saved panel. Check `through` and `year_gap` in the manifest, plus the
last expected fixtures: the guard cannot detect a partial year. Check
existing pins too; the build guard does not revoke them. Finish runtime
changes before pinning a release. An explicit year build
reports zero parity observations, not a successful historical validation.

For validation use all five ZIPs and the original `scoreboard-results`
predictions from the reproduction guide:

```sh
python compile_scoreboard.py --verify-history --out artifact-parity-results
```

This requires exact agreement of the pinned replay with saved records,
then checks each reloaded artifact's feature vector and cutoff exactly
and probability within 1e-15. A failed build can leave partial files;
the manifest is written last. Keep the reviewed build, source revision,
input ZIP and SHA-256 pins in a separately trusted release record. A
manifest downloaded alongside an untrusted file cannot authenticate it.
The encoding is compact sorted Python JSON, no newline, no NaN or pickle.
Use the exact runtime source pinned by the artifact. Rebuild and compare
before updating it. Different training environments may change parameters.

## Issue and time

Set `ARTIFACT`, `PIN`, `FIXTURE_ID` and `REQUEST` to the approved IPL file,
its independently trusted hex digest, fixture key and real checkpoint
request path. **Issue writes a permanent local ledger entry**; do not
use past fixtures or synthetic examples in the live ledger.

```sh
python -S ledger.py ipl "$FIXTURE_ID" issue "$REQUEST" --artifact "$ARTIFACT" --artifact-hash "$PIN"
```

Both flags are required together. No fallback on verification failure.
The ledger retains the archive hash, cutoff, code and input hashes, and
adds `artifact_hash`. Keep the repository source files available for
ledger code hashing. No archive or third-party package is needed to issue
from a compiled file. Omitting both flags retains the training-backed
path. Settlement is unchanged. No receipts are published by these tools.

For the read-only benchmark use the correct league/year for the file:

```sh
python -S benchmark_artifact.py "$ARTIFACT" "$PIN" ipl 2026
```

For repeated calls in one process use `load_artifact(path, pin, league,
year)` once and `artifact.predict(state)` per validated state. The
probability always refers to the side batting first. Timings exclude feed,
network, and ledger work. New process timings include interpreter startup
but not an intentionally cold OS page cache.

## Local validation

Python 3.11.5 arm64, historical years 2018-26: 43 artifacts and 16,434
observations (IPL 4,171; BBL 3,132; CPL 2,013; PSL 2,125; SMA 4,993).
Maximum absolute probability difference 3.33e-16. Rechecked with `-S`.
For the 27,500-byte IPL 2026 file, median / p95 milliseconds:
warm 0.0076 / 0.0083 (10,000 calls); verified reload and prediction
0.836 / 1.018 (200); new process 38.83 / 39.77 (30). These are local
measurements, not service-level guarantees. Generated JSON is ignored.
