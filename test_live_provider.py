"""Offline provider contract tests. No external traffic or project ledger."""
import json
from pathlib import Path
import tempfile
import subprocess
import sys
from threading import Event
from concurrent.futures import ThreadPoolExecutor
import unittest
from unittest.mock import Mock, patch

import pandas as pd

import live_provider as p


class ProviderTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch("socket.socket.connect", side_effect=AssertionError("network forbidden")))
        self.http = self.enterContext(patch.object(p, "HTTPSConnection"))
        self.folder = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.repo = p.ROOT
        for name in ("production_scoring.py", "archive_rehearsal.py", "synthetic_exhibits.py", "paper/render.py"):
            dest = self.folder / name
            dest.parent.mkdir(exist_ok=True)
            dest.write_bytes((self.repo / name).read_bytes())
        for name in p.template()["release"]:
            (self.folder / name).write_bytes((self.repo / name).read_bytes())
        self.enterContext(patch.object(p, "ROOT", self.folder))
        self.private = self.folder / "private-evaluation"
        self.slot = self.private / "attempt"

    def test_release_is_sealed_before_file_access(self):
        self.assertEqual(json.loads((self.repo / "approval.template.json").read_bytes()), p.template())
        with patch.object(Path, "read_bytes", side_effect=AssertionError("read")):
            with self.assertRaises(PermissionError):
                p.acquire()
        self.http.assert_not_called()

    def prepare(self, mock_history=True):
        self.enterContext(patch.object(p, "BENCHMARK", "mock-only"))
        self.enterContext(patch.object(p.ev, "BASELINES", (*p.ev.BASELINES[:2], "mock-only")))
        self.enterContext(patch.object(p.ev, "IMPLEMENTED_THIRD_BENCHMARKS", {"mock-only": ("SPY",)}))
        self.enterContext(patch.object(p, "COMMIT", "fake"))
        self.private.mkdir()
        self.record = dict(p.template(), authorized=True, operator="mock", reviewer="fixture",
                           signed_utc="2020-01-01T00:00:00Z", commit="fake",
                           evidence=dict.fromkeys(p.EVIDENCE, "fixture"))
        self.sign()
        history, self.prices, self.quotes = p.ev.fixture(p.ev.session_closes())
        if mock_history:
            self.history = self.enterContext(patch.object(p, "frozen_history", return_value=history))
        else:
            sources = []
            for name, columns in (("daily_200411_202112.csv", p.ev.SECTORS),
                                  ("spy_agg_200912_202112.csv", ("SPY", "AGG"))):
                path = Path("data/training") / name
                file = self.folder / path
                file.parent.mkdir(parents=True, exist_ok=True)
                history.loc[:, list(columns)].to_csv(file, index_label="Date")
                sources.append({"file": path.as_posix(), "sha256": p.gate.sha256(file.read_bytes())})
            (self.folder / "training_reference.json").write_text(json.dumps({"sources": sources}))
            self.record["release"] = p.template()["release"]
            self.sign()
        self.http.return_value.getresponse.side_effect = self.answer

    def sign(self):
        raw = p.gate.canonical_json(self.record)
        (self.private / "approval.json").write_bytes(raw)
        self.enterContext(patch.object(p, "APPROVED_DIGEST", p.gate.sha256(raw)))

    def body(self, symbol):
        treasury = symbol == "^IRX"
        data = self.quotes if treasury else self.prices[symbol]
        group, key = ("quote", "close") if treasury else ("adjclose", "adjclose")
        times = data.index.tz_localize(p.ZONE) + pd.Timedelta(hours=10)
        item = dict(meta=dict(symbol=symbol, exchangeTimezoneName=p.ZONE, currency="USD",
                              dataGranularity="1d"),
                    timestamp=[int(t.timestamp()) for t in times],
                    indicators={group: [{key: data.tolist()}]})
        return json.dumps(dict(chart=dict(error=None, result=[item]))).encode()

    def answer(self):
        self.assertTrue((self.slot / "attempt.json").exists())
        symbol = p.gate.SYMBOLS[self.http.call_count - 1]
        method, path = self.http.return_value.request.call_args.args
        self.assertEqual(method, "GET")
        self.assertEqual(self.http.return_value.request.call_args.kwargs["headers"]["User-Agent"],
                         "QuantCU-Allocation/1.0")
        self.assertIn("/" + ("%5EIRX" if symbol == "^IRX" else symbol) + "?", path)
        self.assertIn("period1=1477972800&period2=1767243600&interval=1d", path)
        response = Mock(status=200)
        response.read.return_value = self.body(symbol)
        return response

    def test_complete_archive_without_scoring(self):
        self.prepare()
        with patch.object(p.ev, "evaluate", side_effect=AssertionError("scoring")):
            self.assertEqual(p.acquire(), self.slot)
        self.assertEqual(self.http.call_count, 12)
        self.assertEqual(len(list(self.slot.glob("*.receipt.json"))), 12)
        self.assertEqual(json.loads((self.slot / "outcome.json").read_bytes())["status"],
                         "validated inputs only")
        with self.assertRaises(PermissionError):
            p.acquire()
        self.assertEqual(self.http.call_count, 12)

    def test_archive_verification_without_network_or_scoring(self):
        self.prepare()
        p.acquire()
        outcome = (self.slot / "outcome.json").read_bytes()
        digest = p.gate.sha256(outcome)
        with patch.object(p.ev, "evaluate", side_effect=AssertionError("scoring")):
            self.assertEqual(p.verify_archive(digest), json.loads(outcome)["attempt_id"])
            with self.assertRaises(PermissionError):
                p.verify_archive("different")
            for name in ("attempt.json", "approval.json", "XLB.raw", "XLB.receipt.json",
                         "XLB.request.json", "prices.csv", "quotes.csv"):
                path = self.slot / name
                saved = path.read_bytes()
                path.write_bytes(saved + b" ")
                with self.assertRaises(PermissionError, msg=name):
                    p.verify_archive(digest)
                path.write_bytes(saved)
        self.assertEqual(self.http.call_count, 12)

    def test_production_scoring_sealed(self):
        import production_scoring as scoring
        self.assertIsNone(scoring.SCORING_DIGEST)
        self.assertEqual(json.loads((self.repo / "scoring-approval.template.json").read_bytes()), scoring.template())
        self.cli_refuses(scoring)
        with patch.object(Path, "read_bytes", side_effect=AssertionError("private read")):
            with self.assertRaises(PermissionError):
                scoring.score()
        self.prepare()
        with self.assertRaisesRegex(PermissionError, "Separate scoring"):
            scoring.score()

        with patch.object(scoring, "SCORING_DIGEST", p.APPROVED_DIGEST):
            with self.assertRaisesRegex(PermissionError, "Separate scoring"):
                scoring.score()

    def cli_refuses(self, scoring):
        with patch("sys.stderr"), self.assertRaises(SystemExit) as error:
            scoring.main(["--score-approved-archive"])
        self.assertEqual(error.exception.code, 2)

    def scoring_fixture(self):
        import production_scoring as scoring
        self.prepare()
        p.acquire()
        self.http.reset_mock()
        self.http.side_effect = AssertionError("scoring must be offline")
        outcome = (self.slot / "outcome.json").read_bytes()
        approval = dict(scoring.template(), authorized=True, operator="mock", reviewer="review",
                        commit="fake", signed_utc=p.gate.utc_now(), signature_evidence="fixture",
                        attempt_id=json.loads(outcome)["attempt_id"], outcome_sha256=p.gate.sha256(outcome),
                        acquisition_approval_sha256=p.APPROVED_DIGEST)

        def sign(**changes):
            raw = p.gate.canonical_json(dict(approval, **changes))
            (self.private / "scoring-approval.json").write_bytes(raw)
            self.enterContext(patch.object(scoring, "SCORING_DIGEST", p.gate.sha256(raw)))
        sign()
        return scoring, sign

    def test_scoring_cli_invalid_or_missing(self):
        scoring, sign = self.scoring_fixture()
        for args in (dict(attempt_id="invalid"), dict(signed_utc="bad-date"),
                     dict(signed_utc="2020-01-01"), dict(diagnostic_fees_bp=[10])):
            sign(**args)
            self.cli_refuses(scoring)
        (self.private / "scoring-approval.json").unlink()
        self.cli_refuses(scoring)
        self.assertFalse((self.slot / "scoring").exists())

    def test_scoring_missing_archive_members_refuse(self):
        scoring, _ = self.scoring_fixture()
        for name in ("outcome.json", "XLB.raw"):
            file = self.slot / name
            raw = file.read_bytes()
            file.unlink()
            self.cli_refuses(scoring)
            file.write_bytes(raw)
        self.assertFalse((self.slot / "scoring").exists())

    def test_cross_check_approval(self):
        scoring, _ = self.scoring_fixture()
        digest = p.gate.sha256((self.slot / "outcome.json").read_bytes())
        attempt, finished, inputs, policy = p.verified_inputs(digest)
        for changes in (dict(fees_bp=[10]), dict(exit_cost_legs=2),
                        dict(candidate="uncapped C3"), dict(max_sector_weight=1.0)):
            stale = (attempt, finished, inputs, dict(policy, **changes))
            with patch.object(p, "verified_inputs", return_value=stale), self.assertRaises(PermissionError):
                scoring.score()
        self.assertFalse((self.slot / "scoring").exists())

    def test_concurrent_private_scoring(self):
        scoring, sign = self.scoring_fixture()
        sign(signed_utc=json.loads((self.slot / "outcome.json").read_bytes())["finished_utc"])
        def run():
            try:
                scoring.score()
                return "completed"
            except PermissionError as exc:
                return str(exc)
        with ThreadPoolExecutor(max_workers=2) as pool:
            futures = [pool.submit(run) for _ in range(2)]
            self.assertCountEqual([f.result() for f in futures], ["completed", "Scoring already claimed."])

    def controlled_report(self, undefined=False):
        scoring, _ = self.scoring_fixture()
        original = p.ev.portfolios
        def controlled(returns):
            gross, turnover, *rest = original(returns)
            for name in p.ev.BASELINES:
                gross[name] = gross.EW.copy()
                turnover[name] = turnover.EW.copy()
            if undefined:
                gross["C3"] = .01
                turnover["C3"] = 0.
            else:
                gross.loc["2022-01", "C3"] = -.9
            return gross, turnover, *rest
        original_sharpe = p.ev.sharpe
        def scores(returns, cash):
            values = original_sharpe(returns, cash)
            values["C3"] = float("nan") if undefined else 100.
            return values
        with patch.object(p.ev, "portfolios", controlled), patch.object(p.ev, "sharpe", scores):
            report = scoring.score()
        status = json.loads((report / "status.json").read_bytes())
        table = pd.read_csv(report / "T09.csv", index_col="Portfolio")
        self.assertEqual(json.loads(table.loc["C3", "strongest_benchmarks"]), status["strongest_benchmarks"])
        if undefined:
            self.assertTrue(pd.read_csv(report / "T11_trough_drift.csv").empty)
            self.assertEqual(len(pd.read_csv(report / "T11.csv")), 10)
        return status, table

    def test_tied_benchmarks_and_breach(self):
        status, table = self.controlled_report()
        self.assertEqual(set(status["strongest_benchmarks"]), set(p.ev.BASELINES))
        self.assertAlmostEqual(table.loc["C3", "headline_delta_sharpe"], status["headline_delta_sharpe"])
        self.assertGreater(status["headline_delta_sharpe"], 0)
        self.assertGreater(table.loc["C3", "breach_years"], 0)
        self.assertEqual(status["decision"], "unfavorable")

    def test_undefined_score_and_no_drawdown(self):
        status, table = self.controlled_report(undefined=True)
        self.assertIsNone(status["trough_month"])
        self.assertIsNone(status["headline_delta_sharpe"])
        self.assertTrue(table.headline_delta_sharpe.isna().all())
        self.assertEqual(status["decision"], "undefined Sharpe")

    def test_private_report_from_mock_provider(self):
        scoring, _ = self.scoring_fixture()
        report = scoring.score()
        result = json.loads((report.parent / "outcome.json").read_bytes())
        manifest = (report / "manifest.json").read_bytes()
        self.assertEqual(result["status"], "completed")
        outcome_digest = p.gate.sha256((report.parent / "outcome.json").read_bytes())
        verify = scoring.archive_rehearsal.verify_report
        self.assertEqual(verify(report.parent, outcome_digest), report)
        member = report / "T09.csv"
        before = member.read_bytes()
        member.write_bytes(before + b" ")
        with self.assertRaises(PermissionError):
            verify(report.parent, outcome_digest)
        member.write_bytes(before)
        self.assertEqual(result["manifest_sha256"], p.gate.sha256(manifest))
        self.assertEqual(json.loads(manifest), {f.name: p.gate.sha256(f.read_bytes())
                         for f in report.iterdir() if f.name != "manifest.json"})
        status = json.loads((report / "status.json").read_bytes())
        self.assertEqual(status["third_benchmark"], "mock-only")
        self.assertEqual(status["candidate"], "capped C3 (25%)")
        self.assertEqual(status["max_sector_weight"], 0.25)
        self.assertEqual(status["acquisition_approval_sha256"], p.APPROVED_DIGEST)
        self.assertEqual(status["commit"], p.COMMIT)
        self.assertIsNotNone(status["headline_delta_sharpe"])
        for code in ("T09", "T10", "T11", "T12", "T11_trough_drift"):
            frame = pd.read_csv(report / (code + ".csv"))
            self.assertTrue(frame.Data.eq(scoring.LABEL).all())
            if not code.startswith("T11"):
                self.assertIn("mock-only", frame.Portfolio.values)
        for code in ("F07", "F08", "F09"):
            self.assertNotIn("Synthetic fixture", (report / (code + ".svg")).read_text("utf8"))
        with self.assertRaisesRegex(PermissionError, "already claimed"):
            scoring.score()
        self.http.assert_not_called()

    def test_scoring_refuses_changed_scope_and_archive(self):
        scoring, sign = self.scoring_fixture()
        for change in (dict(authorized=False), dict(reviewer=" MOCK "), dict(exit_cost_legs=2),
                       dict(outcome_sha256="0"*64), dict(commit="other"), dict(release={}),
                       dict(signed_utc="2000-01-01T00:00:00Z"), dict(third_benchmark="pending"),
                       dict(attempt_id="00000000-0000-0000-0000-000000000000")):
            sign(**change)
            with self.assertRaises(PermissionError, msg=change):
                scoring.score()
        sign()
        (self.slot / "prices.csv").write_bytes(b"changed")
        with self.assertRaises(PermissionError):
            scoring.score()
        self.assertFalse((self.slot / "scoring").exists())

    def test_private_report_failure_consumes_claim(self):
        scoring, _ = self.scoring_fixture()
        with patch.object(scoring.synthetic_exhibits, "_render", side_effect=OSError("disk")):
            with self.assertRaises(OSError):
                scoring.score()
        slot = self.slot / "scoring"
        self.assertTrue((slot / "failure.json").is_file())
        self.assertFalse((slot / "report").exists())
        with self.assertRaisesRegex(PermissionError, "already claimed"):
            scoring.score()

    def test_live_cli_malformed_or_missing(self):
        self.prepare()
        for raw in (b"{", p.gate.canonical_json(dict(self.record, signed_utc="bad-date")), None):
            path = self.private / "approval.json"
            if raw is None:
                path.unlink()
            else:
                path.write_bytes(raw)
            with patch.object(p, "APPROVED_DIGEST", p.gate.sha256(raw or b"")), patch("sys.stderr"):
                with self.assertRaises(SystemExit) as error:
                    p.gate.main(["--live"])
            self.assertEqual(error.exception.code, 2)
        self.assertFalse(self.slot.exists())
        self.http.assert_not_called()

    def test_acquisition_claim_and_outcome_failure(self):
        self.prepare()
        write = p.gate.write_record
        def fail(path, raw):
            if path.name == "attempt.json":
                raise OSError("claim storage failed")
            if path.name == "outcome.json":
                raise OSError("outcome storage failed")
            return write(path, raw)

        with patch.object(p.gate, "write_record", side_effect=fail):
            with self.assertRaisesRegex(OSError, "claim storage failed") as error:
                p.acquire()
        self.assertIn("outcome storage failed", str(error.exception.__notes__))
        with self.assertRaises(PermissionError):
            p.acquire()
        self.http.assert_not_called()

    def test_archive_gate_precedes_reads(self):
        with patch.object(Path, "read_bytes", side_effect=AssertionError("read")):
            with self.assertRaises(PermissionError):
                p.verify_archive("unapproved")

    def test_release_or_approval_changes(self):
        self.prepare()
        (self.private / "approval.json").write_bytes(b"{}")
        with self.assertRaises(PermissionError):
            p.acquire()
        for field, value in (("authorized", False), ("third_benchmark", "pending"),
                             ("reviewer", " MOCK "), ("commit", "other"),
                             ("signed_utc", "2099-01-01T00:00:00Z"),
                             ("signed_utc", "2020-01-01"),
                             ("evidence", dict.fromkeys(p.EVIDENCE, "tbd")),
                             ("request", dict(p.gate.REQUEST, start="1900-01-01"))):
            with patch.dict(self.record, {field: value}):
                self.sign()
                with self.assertRaises(PermissionError):
                    p.acquire()
        self.sign()
        (self.folder / "requirements-win312.lock").write_bytes(b"changed")
        with self.assertRaises(PermissionError):
            p.acquire()
        self.history.assert_not_called()
        self.http.assert_not_called()
        self.assertFalse(self.slot.exists())

    def test_partial_failure_consumes_attempt(self):
        self.prepare()
        def partial():
            if self.http.call_count == 6:
                raise TimeoutError()
            return self.answer()
        self.http.return_value.getresponse.side_effect = partial
        with self.assertRaises(TimeoutError):
            p.acquire()
        with self.assertRaises(PermissionError):
            p.acquire()
        self.assertEqual(self.http.call_count, 6)
        self.assertEqual(len(list(self.slot.glob("*.raw"))), 5)
        self.assertFalse((self.slot / "prices.csv").exists())

    def test_redirect_archived_and_refused(self):
        self.prepare()
        response = Mock(status=302)
        response.read.return_value = b"mock redirect"
        self.http.return_value.getresponse.side_effect = [response]
        with self.assertRaises(ValueError):
            p.acquire()
        self.assertEqual(self.http.call_count, 1)
        self.assertEqual((self.slot / "XLB.raw").read_bytes(), b"mock redirect")

    def test_response_scope(self):
        self.prepare()
        with self.assertRaises(ValueError):
            p.decode("XLB", self.body("XLE"))
        for t in (0, 1767243600):
            raw = json.loads(self.body("XLB"))
            raw["chart"]["result"][0]["timestamp"][0 if t == 0 else -1] = t
            with self.assertRaises(ValueError):
                p.decode("XLB", json.dumps(raw))


    def test_missing_b3_coverage_refuses_before_reading(self):
        self.prepare()
        with patch.object(p.ev, "IMPLEMENTED_THIRD_BENCHMARKS", {"mock-only": ("UNKNOWN",)}):
            with patch.object(Path, "read_bytes", side_effect=AssertionError("private read")):
                with self.assertRaises(PermissionError):
                    p.acquire()
        self.http.assert_not_called()

    def test_frozen_reference_checked_before_claim(self):
        self.prepare(mock_history=False)
        self.assertEqual(p.frozen_history().shape, (len(p.ev.HISTORY), 11))
        file = self.folder / "data/training/daily_200411_202112.csv"
        file.write_bytes(file.read_bytes() + b" ")
        with self.assertRaisesRegex(PermissionError, "hash mismatch"):
            p.acquire()
        self.assertFalse(self.slot.exists())
        self.http.assert_not_called()

    def test_oversized_response(self):
        self.prepare()
        response = Mock(status=200)
        response.read.return_value = b"x" * 9
        self.http.return_value.getresponse.side_effect = [response]
        with patch.object(p, "LIMIT", 8):
            with self.assertRaisesRegex(ValueError, "oversized"):
                p.acquire()
        with self.assertRaises(PermissionError):
            p.acquire()
        self.http.assert_called_once()
        receipt = json.loads((self.slot / "XLB.receipt.json").read_bytes())
        self.assertTrue(receipt["over_limit"])
        self.assertFalse((self.slot / "prices.csv").exists())

    def test_changed_overlap_record_rejected(self):
        self.prepare()
        p.acquire()
        path = self.slot / "outcome.json"
        record = json.loads(path.read_bytes())
        self.assertEqual(record["training_overlap"]["comparisons"], 671)
        record["training_overlap"]["max_absolute_difference_bp"] = 99
        path.write_bytes(p.gate.canonical_json(record))
        with self.assertRaisesRegex(PermissionError, "overlap diagnostic"):
            p.verify_archive(p.gate.sha256(path.read_bytes()))

    def test_overlap_drift_consumes_attempt(self):
        self.prepare()
        self.prices.loc[self.prices.index[1], "XLB"] *= 1 + 1e-5
        with self.assertRaisesRegex(ValueError, "Overlap"):
            p.acquire()
        outcome = json.loads((self.slot / "outcome.json").read_bytes())
        self.assertEqual(outcome["phase"], "join")
        diagnostic = outcome["training_overlap"]
        self.assertEqual(diagnostic["symbol"], "XLB")
        self.assertIn(diagnostic["month"], ("2016-12", "2017-01"))
        self.assertGreater(diagnostic["max_absolute_difference_bp"], diagnostic["tolerance_bp"])
        with self.assertRaises(PermissionError):
            p.acquire()
        self.assertFalse((self.slot / "prices.csv").exists())
        self.assertEqual(self.http.call_count, 12)

    def test_concurrent_attempt_refuses_while_first_is_running(self):
        self.prepare()
        entered, release = Event(), Event()

        def pause():
            if self.http.call_count == 1:
                entered.set()
                if not release.wait(5):
                    raise TimeoutError("test synchronization")
            return self.answer()

        self.http.return_value.getresponse.side_effect = pause
        with ThreadPoolExecutor(max_workers=1) as pool:
            first = pool.submit(p.acquire)
            try:
                self.assertTrue(entered.wait(5))
                with self.assertRaises(PermissionError):
                    p.acquire()
                self.assertEqual(self.http.call_count, 1)
            finally:
                release.set()
            self.assertEqual(first.result(timeout=10), self.slot)
        self.assertEqual(self.http.call_count, 12)

    def test_nonstandard_json_in_envelope(self):
        raw = b'{"chart": {"error": NaN}}'
        with self.assertRaisesRegex(ValueError, "Invalid JSON constant"):
            p.decode("XLB", raw)


    def test_http_throttling_and_chart_errors_consume_slot(self):
        self.prepare()
        for index, (status, payload) in enumerate((
            (403, b"forbidden"), (429, b"rate limited"),
            (200, b'{"chart": {"error": {"code": "Not Found"}}}'),
        )):
            with self.subTest(status=status):
                private = self.folder / f"case-{index}" / "private-evaluation"
                private.mkdir(parents=True)
                for name in self.record["release"]:
                    (private.parent / name).write_bytes((self.folder / name).read_bytes())
                (private / "approval.json").write_bytes((self.private / "approval.json").read_bytes())
                response = Mock(status=status)
                response.read.return_value = payload
                self.http.reset_mock()
                self.http.return_value.getresponse.side_effect = [response]
                with patch.object(p, "ROOT", private.parent):
                    with self.assertRaises(ValueError):
                        p.acquire()
                    with self.assertRaises(PermissionError):
                        p.acquire()
                slot = private / "attempt"
                self.assertEqual((slot / "XLB.raw").read_bytes(), payload)
                self.assertEqual(json.loads((slot / "XLB.receipt.json").read_bytes())["status"], status)
                self.assertFalse((slot / "prices.csv").exists())
                self.http.assert_called_once()

    def test_stale_pretrade_quote(self):
        self.prepare()
        dates = self.quotes.index.to_list()
        dates[0] -= pd.Timedelta(days=8)
        self.quotes.index = dates
        with self.assertRaisesRegex(ValueError, "Stale Treasury"):
            p.acquire()
        outcome = json.loads((self.slot / "outcome.json").read_bytes())
        self.assertEqual(outcome["phase"], "join")
        self.assertFalse((self.slot / "prices.csv").exists())

    def test_unconfirmed_treasury_metadata_and_missing_month_end(self):
        self.prepare()
        for field, value in (("exchangeTimezoneName", "America/Chicago"), ("currency", None)):
            body = json.loads(self.body("^IRX"))
            body["chart"]["result"][0]["meta"][field] = value
            with self.assertRaisesRegex(ValueError, "Unexpected instrument or calendar"):
                p.decode("^IRX", json.dumps(body))
        self.prices = self.prices.iloc[1:]
        with self.assertRaisesRegex(ValueError, "missing or nonpositive month-end"):
            p.decode("XLB", self.body("XLB"))

    def test_frozen_history_rejects_post_cutoff_synthetic_row(self):
        self.prepare(mock_history=False)
        path = self.folder / "data/training/daily_200411_202112.csv"
        frame = pd.read_csv(path, index_col="Date")
        frame.loc["2022-01-01"] = frame.iloc[-1]
        frame.to_csv(path, index_label="Date")
        ref = self.folder / "training_reference.json"
        manifest = json.loads(ref.read_bytes())
        manifest["sources"][0]["sha256"] = p.gate.sha256(path.read_bytes())
        ref.write_text(json.dumps(manifest))
        self.record["release"] = p.template()["release"]
        self.sign()
        with self.assertRaisesRegex(PermissionError, "Invalid frozen dates"):
            p.acquire()
        self.assertFalse(self.slot.exists())
        self.http.assert_not_called()

    def test_atomic_claim_race(self):
        self.prepare()
        with patch.object(Path, "mkdir", side_effect=FileExistsError):
            with self.assertRaisesRegex(PermissionError, "already claimed"):
                p.acquire()
        self.http.assert_not_called()

    def test_live_cli_reports_sealed(self):
        result = subprocess.run([sys.executable, "-B", "evaluation_acquisition.py", "--live"],
                                cwd=self.repo, capture_output=True, text=True, timeout=30)
        self.assertEqual(result.returncode, 2)
        self.assertIn("Sealed.", result.stderr)
