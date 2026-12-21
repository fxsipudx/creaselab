import json
import subprocess
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

import benchmark_sidecar
import ledger
import receipts
from ledger import digest
from sportmonks_feed import legal_balls, request


class TimestampTest(unittest.TestCase):
    def test_real_signature_and_byte_binding(self):
        # Ephemeral local authority for interoperability, not external evidence.
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ca = root / "root.pem"

            def run(*args):
                return subprocess.run(
                    ["openssl", *args], cwd=root, capture_output=True, check=True
                ).stdout

            run(
                "req",
                "-x509",
                "-newkey",
                "rsa:2048",
                "-nodes",
                "-days",
                "1",
                "-subj",
                "/CN=Test root",
                "-addext",
                "basicConstraints=critical,CA:TRUE",
                "-keyout",
                "root.key",
                "-out",
                ca,
            )
            run(
                "req",
                "-new",
                "-newkey",
                "rsa:2048",
                "-nodes",
                "-subj",
                "/CN=Test TSA",
                "-keyout",
                "tsa.key",
                "-out",
                "tsa.csr",
            )
            (root / "extensions").write_text(
                "basicConstraints=critical,CA:FALSE\nkeyUsage=critical,digitalSignature\nextendedKeyUsage=critical,timeStamping\n"
            )
            run(
                "x509",
                "-req",
                "-in",
                "tsa.csr",
                "-CA",
                ca,
                "-CAkey",
                "root.key",
                "-set_serial",
                "2",
                "-days",
                "1",
                "-out",
                "tsa.pem",
                "-extfile",
                "extensions",
            )
            (root / "serial").write_text("01\n")
            (root / "tsa.cnf").write_text(
                """[tsa]
default_tsa=local
[local]
serial=serial
signer_cert=tsa.pem
certs=root.pem
signer_key=tsa.key
signer_digest=sha256
default_policy=1.2.3.4
digests=sha256
accuracy=secs:1
ordering=no
tsa_name=yes
ess_cert_id_chain=no
"""
            )

            def local(url, query):
                self.assertNotIn(b"private forecast", query)
                (root / "query").write_bytes(query)
                return run("ts", "-reply", "-config", "tsa.cnf", "-queryfile", "query")

            pin = digest(b"private forecast")
            prefix = root / "forecast"
            with patch("receipts.submit", side_effect=local):
                result = receipts.record(prefix, pin, "local", ca)
                self.assertEqual(result["sha256"], pin)
                self.assertEqual(result["accuracy_ms"], 1000)
                with self.assertRaises(FileExistsError):
                    receipts.record(prefix, pin, "local", ca)
            with self.assertRaises(ValueError):
                receipts.verify(prefix, digest(b"other"), ca)
            prefix.with_suffix(".tsq").write_bytes(
                receipts.ts("-query", "-sha256", "-digest", pin, "-cert")
            )
            with self.assertRaises(ValueError):
                receipts.verify(prefix, pin, ca)

    def test_both_deadlines_and_uncertainty(self):
        t = datetime(2026, 1, 1, tzinfo=timezone.utc)
        at = lambda n: t + timedelta(seconds=n)
        issue = dict(issued=t.isoformat())
        quote = dict(
            captured_utc=at(4).isoformat(),
            book=dict(quote_utc=at(3).isoformat(), ball_settled_utc=t.isoformat()),
        )
        proof = dict(
            next_ball_utc=at(8).isoformat(),
            confirmed_utc=at(9).isoformat(),
            source="test",
            in_window=True,
        )
        receipts.check_times(issue, quote, proof, at(1), at(5), 500)
        for first, second in ((2, 5), (1, 7), (1, 0)):
            with self.assertRaises(ValueError):
                receipts.check_times(issue, quote, proof, at(first), at(second), 500)


class FeedTest(unittest.TestCase):
    def setUp(self):
        self.now = datetime(2026, 12, 15, 10, tzinfo=timezone.utc)
        self.f = dict(
            id=100,
            league_id=5,
            type="T20",
            live=True,
            status="1st Innings",
            super_over=False,
            starting_at=(self.now - timedelta(hours=1)).isoformat(),
            localteam_id=1,
            visitorteam_id=2,
            localteam=dict(id=1, name="A"),
            visitorteam=dict(id=2, name="B"),
            runs=[
                dict(
                    fixture_id=100,
                    inning=1,
                    team_id=2,
                    score=48,
                    wickets=1,
                    overs=6,
                    updated_at=self.now.isoformat(),
                )
            ],
        )

    def draft(self):
        return request(
            json.dumps({"data": self.f}).encode(),
            100,
            5,
            "Australia/Melbourne",
            self.now,
            10,
        )

    def test_preview_to_paired_receipt_audit(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            directory = root / "ledger/bbl/demo"
            side = root / "benchmarks/bbl/demo"
            args = (directory, side, "first6")
            at = lambda seconds: self.now + timedelta(seconds=seconds)
            ledger.append(
                directory / "first6.jsonl",
                dict(
                    league="bbl",
                    id="demo",
                    point="first6",
                    team="B",
                    model="scoreboard-v1",
                    input=self.draft(),
                    issued=at(1).isoformat(),
                    p=0.6,
                ),
            )
            book = dict(
                provider="synthetic",
                market_id="test",
                source="test",
                team="B",
                rules=benchmark_sidecar.RULES,
                bid=0.4,
                ask=0.5,
                bid_size=2,
                ask_size=4,
                ball_settled_utc=at(-1).isoformat(),
                quote_utc=at(6).isoformat(),
            )
            with patch("benchmark_sidecar.datetime", wraps=datetime) as clock:
                clock.now.return_value = at(7)
                quote = benchmark_sidecar.capture(*args, book)
                clock.now.return_value = at(15)
                benchmark_sidecar.confirm(*args, at(14).isoformat(), "synthetic")
            with patch("receipts.verify", side_effect=[(at(2), 1000), (at(8), 1000)]):
                report = receipts.audit(
                    directory, side, root / "receipts", "first6", None, None, 1000
                )
            self.assertEqual(report["ledger_sha256"], quote["ledger_sha256"])
            self.assertTrue(report["deadlines_met"])
            with patch("receipts.verify", side_effect=[(at(2), 1000), (at(8), 1000)]):
                with self.assertRaisesRegex(ValueError, "signed accuracy"):
                    receipts.audit(
                        directory, side, root / "receipts", "first6", None, None, 500
                    )

    def test_regulation_and_batting_order(self):
        self.assertEqual(self.draft()["state"]["point"], "first6")
        self.f["status"] = "Innings Break"
        self.f["runs"][0].update(overs=17.5, wickets=10, score=156)
        self.assertEqual(self.draft()["state"]["target"], 157)
        self.f["status"] = "2nd Innings"
        self.f["runs"].insert(
            0,
            dict(
                self.f["runs"][0], inning=2, team_id=1, score=80, wickets=2, overs=10.0
            ),
        )
        self.assertEqual(
            self.draft()["state"],
            dict(
                first="B", point="chase10", score=80, wickets=2, limit=120, target=157
            ),
        )

    def test_refuses_stale_partial_and_adjusted(self):
        self.assertEqual(legal_balls(9.5), 59)
        for change in (
            dict(overs=6.1),
            dict(overs=5.6),
            dict(updated_at="2026-12-15T09:59:49Z"),
        ):
            with patch.dict(self.f["runs"][0], change), self.assertRaises(ValueError):
                self.draft()
        for change in (
            dict(status="Finished"),
            dict(rpc_target=101),
            dict(super_over=True),
        ):
            with patch.dict(self.f, change), self.assertRaises(ValueError):
                self.draft()
