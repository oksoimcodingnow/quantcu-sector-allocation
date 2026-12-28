import json
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import numpy as np
import pandas as pd

import archive_rehearsal as archive
import evaluation_acquisition as gate
import evaluation_runner as ev


class ArchiveTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch("socket.socket.connect", side_effect=AssertionError("offline")))
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.inputs = ev.fixture(ev.session_closes())

    def prepare(self, name="fixture", legs=1, inputs=None):
        raw = gate.approval_bytes(exit_cost_legs=legs)
        slot = self.root / name
        digest = gate.sha256(raw)
        gate.attempt(slot, raw, digest, lambda request: inputs or self.inputs, archive_only=True)
        return slot, digest, gate.sha256((slot / "outcome.json").read_bytes())

    def test_atomic_record_cleans_owned_temp(self):
        path = self.root / "record.json"
        with patch.object(gate.os, "fsync", side_effect=OSError("disk")):
            with self.assertRaises(OSError):
                gate.write_record(path, b"data")
        self.assertFalse(path.with_suffix(".tmp").exists())
        gate.write_record(path, b"data")
        self.assertEqual(path.read_bytes(), b"data")

    def test_single_use_report(self):
        args = self.prepare()
        with patch.object(gate, "synthetic_provider", side_effect=AssertionError("provider")):
            report = archive.score_archive(*args)
        status = json.loads((report / "status.json").read_bytes())
        self.assertEqual(status["third_benchmark"], "SPY")
        self.assertFalse(status["evaluation_authorized"])
        self.assertTrue(np.isfinite(status["headline_delta_sharpe"]))
        self.assertIn(status["decision"], ("favorable","unfavorable"))
        hashes = json.loads((report / "manifest.json").read_bytes())
        self.assertIn("F08.png", hashes)
        for name, digest in hashes.items():
            self.assertEqual(gate.sha256((report / name).read_bytes()), digest)
        digest = gate.sha256((report.parent / "outcome.json").read_bytes())
        self.assertEqual(archive.verify_report(report.parent, digest), report)
        with self.assertRaises(PermissionError):
            archive.verify_report(report.parent, "0" * 64)
        incomplete = report.parent / "report.incomplete"
        incomplete.mkdir()
        with self.assertRaises(PermissionError):
            archive.verify_report(report.parent, digest)
        incomplete.rmdir()
        claim = report.parent / "claim.json"
        saved = claim.read_bytes()
        claim.unlink()
        with self.assertRaises(PermissionError):
            archive.verify_report(report.parent, digest)
        claim.write_bytes(saved)
        table = pd.read_csv(report / "T09.csv")
        np.testing.assert_allclose(table["Max DD %"], -table["max_drawdown_depth %"])
        with self.assertRaises(PermissionError):
            archive.score_archive(*args)

    def test_tampering(self):
        args = self.prepare()
        for name in ("approval.json", "attempt.json", "receipt.json", "outcome.json", "fabricated-prices.csv",
                     "fabricated-training.csv", "fabricated-quotes.csv"):
            path = args[0] / name
            raw = path.read_bytes()
            path.write_bytes(raw + b" ")
            with self.assertRaises(PermissionError):
                archive.score_archive(*args)
            path.write_bytes(raw)
        self.assertFalse((args[0] / "scoring").exists())

    def test_interrupted_and_failed(self):
        args = self.prepare()
        with patch.object(archive, "render_exhibits", side_effect=RuntimeError("interruption")):
            with self.assertRaises(RuntimeError):
                archive.score_archive(*args)
        slot = args[0] / "scoring"
        self.assertFalse((slot / "report").exists())
        self.assertEqual(json.loads((slot / "failure.json").read_bytes())["status"], "failed")
        with self.assertRaises(PermissionError):
            archive.score_archive(*args)
        args = self.prepare("partial")
        (args[0] / "scoring").mkdir()
        (args[0] / "scoring" / "claim.json").write_bytes(b"{}")
        with self.assertRaises(PermissionError):
            archive.score_archive(*args)

    def test_quote_and_overlap_failures(self):
        history, prices, quotes = self.inputs
        stale = quotes.copy()
        stale.index = stale.index - pd.Timedelta(days=9)
        changed = prices.copy()
        changed.iloc[1, 0] *= 1.01
        for name, data in [("stale", (history, prices, stale)), ("overlap", (history, changed, quotes))]:
            with self.assertRaises(ValueError):
                self.prepare(name, inputs=data)
            slot = self.root / name
            with self.assertRaises(PermissionError):
                archive.score_archive(slot, gate.sha256(gate.approval_bytes()),
                                      gate.sha256((slot / "outcome.json").read_bytes()))

    def test_two_leg_stress(self):
        args = self.prepare(legs=2)
        _, record, inputs = archive.read_fixture(*args)
        base, _ = ev.evaluate(*self.inputs)
        stress, status = ev.evaluate(*inputs, exit_cost_legs=record["exit_cost_legs"])
        self.assertEqual(status["exit_cost_legs"], 2)
        first = status["stop_replay"]["first_reserve"]
        ratio = (1 + stress["net_returns"].loc[first, "C3 stopped"]) / (1 + base["net_returns"].loc[first, "C3 stopped"])
        self.assertAlmostEqual(ratio, .998 / .999)
        np.testing.assert_allclose(base["weights"], stress["weights"], atol=1e-12)
        with self.assertRaises(ValueError):
            ev.evaluate(*inputs, exit_cost_legs=True)
        with self.assertRaises(ValueError):
            ev.c3_fit(pd.DataFrame(np.zeros((60, 9))))

    def test_reject_other_approval_and_wrong_attempt(self):
        slot, digest, outcome = self.prepare()
        with self.assertRaises(PermissionError):
            archive.score_archive(slot, "wrong", outcome)
        with self.assertRaises(PermissionError):
            archive.score_archive(slot, digest, "wrong")
        claim = json.loads((slot / "attempt.json").read_bytes())
        claim["attempt_id"] = "other"
        (slot / "attempt.json").write_bytes(gate.canonical_json(claim))
        with self.assertRaises(PermissionError):
            archive.score_archive(slot, digest, outcome)
        self.assertFalse((slot / "scoring").exists())

    def test_future_price_change_and_rescaling(self):
        history, prices, quotes = self.inputs
        base = archive.score_archive(*self.prepare())
        same = archive.score_archive(*self.prepare("scaled", inputs=(history, prices * 2, quotes)))
        for name in ("result-weights.csv", "result-net_returns.csv", "T09.csv", "T10.csv", "T12.csv"):
            self.assertEqual((base / name).read_bytes(), (same / name).read_bytes(), name)
        changed = prices.copy()
        changed.iloc[-1] *= 1.2
        future = archive.score_archive(*self.prepare("future", inputs=(history, changed, quotes)))
        self.assertEqual((base / "result-weights.csv").read_bytes(),
                         (future / "result-weights.csv").read_bytes())
        before, after = [pd.read_csv(path / "result-net_returns.csv") for path in (base, future)]
        pd.testing.assert_frame_equal(before.iloc[:-1], after.iloc[:-1], check_exact=True)
        self.assertNotEqual(before.C3.iloc[-1], after.C3.iloc[-1])

    def test_report_preserves_loss_boundary_and_pending_exit(self):
        original = ev.portfolios

        def with_net_path(changes):
            def controlled(returns):
                gross, turnover, *rest = original(returns)
                net = pd.Series(0.0, index=gross.index)
                for month, value in changes.items():
                    net.loc[month] = value
                gross["C3"] = (1 + net) / (1 - .001 * turnover["C3"]) - 1
                return gross, turnover, *rest
            return controlled

        boundary = with_net_path({"2023-12": -.25, "2024-12": -.2501})
        with patch.object(ev, "portfolios", side_effect=boundary):
            report = archive.score_archive(*self.prepare("boundary"))
        t10 = pd.read_csv(report / "T10.csv").set_index(["Portfolio", "Year"]).loc["C3"]
        self.assertAlmostEqual(t10.loc[2023, "Net return %"], -25)
        self.assertAlmostEqual(t10.loc[2024, "Net return %"], -25.01)
        self.assertFalse(t10.loc[2023, "Loss limit breached"])
        self.assertTrue(t10.loc[2024, "Loss limit breached"])
        with patch.object(ev, "portfolios", side_effect=with_net_path({"2025-11": -.21})):
            report = archive.score_archive(*self.prepare("pending"))
        paths = pd.read_csv(report / "result-net_returns.csv")
        np.testing.assert_array_equal(paths["C3"], paths["C3 stopped"])
        stopped = pd.read_csv(report / "T12.csv", index_col="Portfolio").loc["C3 stopped"]
        self.assertEqual(stopped["Stop status"], "pending")
        self.assertEqual(stopped["Stop signal"], "2025-11")
        self.assertEqual(stopped["Stop scheduled_sale"], "2025-12")

    def test_concurrent_scoring_and_finalization_failure(self):
        args = self.prepare()
        claim_path = args[0] / "scoring"
        rendezvous = Barrier(2)
        load = archive.read_fixture
        write = gate.write_record

        def both_read(*args):
            result = load(*args)
            rendezvous.wait(timeout=15)
            return result

        def lose_completion(path, data):
            if path == claim_path / "outcome.json":
                raise OSError("simulated storage failure")
            return write(path, data)

        def run():
            try:
                archive.score_archive(*args)
            except (PermissionError, OSError) as exc:
                return type(exc)

        with patch.object(archive, "read_fixture", side_effect=both_read):
            with patch.object(gate, "write_record", side_effect=lose_completion):
                with ThreadPoolExecutor(max_workers=2) as pool:
                    self.assertCountEqual(pool.map(lambda _: run(), range(2)),
                                          [PermissionError, OSError])
        self.assertFalse((claim_path / "outcome.json").exists())
        self.assertFalse((claim_path / "report").exists())
        self.assertTrue((claim_path / "report.incomplete" / "manifest.json").is_file())
        self.assertEqual(json.loads((claim_path / "failure.json").read_bytes())["status"], "failed")
        with self.assertRaises(PermissionError):
            archive.score_archive(*args)

    def test_scorer_reports_two_leg_stop(self):
        report = archive.score_archive(*self.prepare(legs=2))
        status = json.loads((report / "status.json").read_bytes())
        self.assertEqual(status["exit_cost_legs"], 2)
        self.assertTrue(np.isfinite(status["headline_delta_sharpe"]))
        row = pd.read_csv(report / "T12.csv", index_col="Portfolio").loc["C3 stopped"]
        self.assertEqual(row["Stop first_reserve"], status["stop_replay"]["first_reserve"])
        results = pd.read_csv(report / "result-summary.csv", index_col="date")
        turns = pd.read_csv(report / "result-turnover.csv", index_col="date")
        sale = status["stop_replay"]["sale"]
        self.assertAlmostEqual(results.loc["C3 stopped", "turnover_per_year"],
                               (turns.C3.loc[:sale].sum() + 2) / 4)
        self.assertIn("2 exit leg(s)", (report / "README.md").read_text(encoding="utf-8"))

    def test_overlap_threshold_and_quote_timing(self):
        history, prices, quotes = self.inputs
        near = prices.copy()
        near.iloc[1, 0] += prices.iloc[0, 0] * 1e-6
        self.prepare("below", inputs=(history, near, quotes))
        outside = prices.copy()
        outside.iloc[1, 0] += prices.iloc[0, 0] * 3e-6
        with self.assertRaises(ev.OverlapMismatch):
            self.prepare("above", inputs=(history, outside, quotes))
        same_day = quotes.copy()
        same_day.index = same_day.index + pd.Timedelta(days=1)
        with self.assertRaisesRegex(ValueError, "strictly before"):
            self.prepare("same-day", inputs=(history, prices, same_day))

    def test_invalid_legs_and_risk_shares(self):
        for count in (0, 3):
            with self.assertRaises(ValueError):
                ev.evaluate(*self.inputs, exit_cost_legs=count)
        with self.assertRaisesRegex(ValueError, "zero portfolio variance"):
            ev.risk_shares(np.ones(2) / 2, np.zeros((2, 2)))
