import json
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np

import ledger
import scoreboard
from compile_scoreboard import compile_year
from scoreboard_artifact import POINTS, canonical, design, load_artifact, sha
from test_resource import match


class ArtifactTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.path = self.root / "fixture.json"
        self.now = datetime.now(timezone.utc) - timedelta(minutes=1)
        self.year = self.now.year
        self.matches = []
        for i, winner in enumerate(("X", "Y", "X")):
            m = match()
            m["info"].update(
                dates=[f"{self.year-2+i}-01-01"], outcome={"winner": winner}
            )
            self.matches.append((str(i), m))
        self.data = compile_year(self.matches, "ipl", self.year, "a" * 64)
        self.path.write_bytes(self.data)
        self.pin = sha(self.data)
        self.request = dict(
            teams=["X", "Y"],
            start=self.now.isoformat(),
            cutoff=self.now.isoformat(),
            source="synthetic",
            state=dict(
                first="X", point="break", score=0, wickets=0, target=152, limit=120
            ),
        )

    def test_missing_prior_year_requires_explicit_override(self):
        prior = self.matches[:-1]
        with self.assertRaisesRegex(ValueError, "expected prior-year"):
            compile_year(prior, "sma", self.year + 1, "a" * 64)
        raw = compile_year(prior, "sma", self.year + 1, "a" * 64, allow_year_gap=True)
        self.assertEqual(json.loads(raw)["through"], f"{self.year-1}-01-01")

    def test_prior_only_and_reduced_limits(self):
        self.assertEqual(
            self.data, compile_year(self.matches[:-1], "ipl", self.year, "a" * 64)
        )
        a = load_artifact(self.path, self.pin, "ipl", self.year)
        self.assertEqual((a.mean[0], a.scale[0]), (1.0, 1.0))
        _, history, table, _ = scoreboard.replay(
            self.matches, start=self.year, until=self.year
        )
        model = scoreboard.model(history)
        for point in POINTS:
            state = dict(
                point=point,
                score=0 if point == "break" else 83,
                wickets=0 if point == "break" else 4,
                limit=96,
                target=None if point.startswith("first") else 124,
            )
            x = scoreboard.design(state, table)
            np.testing.assert_array_equal(x, design(state, a.table))
            self.assertLessEqual(
                abs(a.predict(state) - model.predict_proba([x])[0, 1]), 1e-15
            )
        with self.assertRaises(ValueError):
            a.predict(dict(state, target=state["score"]))

    def test_rejects_tampering_and_invalid_payloads(self):
        for pin, league, year in [
            ("0" * 64, "ipl", self.year),
            (self.pin, "psl", self.year),
            (self.pin, "ipl", self.year + 1),
        ]:
            with self.assertRaises(ValueError):
                load_artifact(self.path, pin, league, year)
        for change in (
            dict(through=f"{self.year}-01-01"),
            dict(coef=[1.0]),
            dict(scaler_scale=[0.0] * 80),
            dict(table=[]),
            dict(model="pre-trees-v1"),
        ):
            raw = canonical(dict(json.loads(self.data), **change))
            self.path.write_bytes(raw)
            with self.assertRaises(ValueError):
                load_artifact(self.path, sha(raw), "ipl", self.year)

    def test_offline_cli_and_settlement(self):
        request = self.root / "input.json"
        request.write_bytes(canonical(self.request))
        cmd = [
            sys.executable,
            "-S",
            str(Path(ledger.__file__).resolve()),
            "--root",
            str(self.root),
            "ipl",
            "demo",
            "issue",
            str(request),
            "--artifact",
            str(self.path),
            "--artifact-hash",
            self.pin,
        ]
        row = json.loads(subprocess.check_output(cmd, cwd=self.root))
        self.assertEqual(row["through"], f"{self.year-1}-01-01")
        self.assertEqual(row["artifact_hash"], self.pin)
        self.assertEqual(row["archive_hash"], "a" * 64)
        self.assertEqual(row["model"], "scoreboard-v1")
        self.assertEqual(row["team"], "X")
        self.assertIn(
            "break", ledger.settle(self.root, "ipl", "demo", "X", "test")["scores"]
        )

    def test_fail_closed_before_append(self):
        for state, pin in [
            (None, self.pin),
            (self.request["state"], None),
            (self.request["state"], "a" * 64),
        ]:
            with self.assertRaises(ValueError):
                ledger.issue(
                    self.root,
                    "ipl",
                    "demo",
                    dict(self.request, state=state),
                    artifact=self.path,
                    artifact_hash=pin,
                )
        self.assertFalse((self.root / "ipl").exists())
