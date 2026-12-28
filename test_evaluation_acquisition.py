"""Verify the acquisition ledger without a live provider."""
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import tempfile
from threading import Event
import unittest
from unittest.mock import Mock

import pandas as pd

import evaluation_acquisition as acquisition


class AcquisitionTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.ledger = Path(folder.name) / "attempt"
        self.approval = acquisition.approval_bytes()
        self.digest = acquisition.sha256(self.approval)

    def run_attempt(self, provider):
        return acquisition.attempt(self.ledger, self.approval, self.digest, provider)

    def read(self, name):
        return json.loads((self.ledger / name).read_text("utf8"))

    def test_approval_failures_do_not_call_provider_or_claim_slot(self):
        provider = Mock()
        base = json.loads(self.approval)
        variants = [None, {}, {**base, "authorized": False},
                    {**base, "scope": "real"}, {**base, "reviewer": ""},
                    {**base, "release": "different release"},
                    {**base, "request": {**base["request"], "end_exclusive": "2026-02-01"}},
                    {**base, "request": {**base["request"], "symbols": ["SPY"]}}]
        for variant in variants:
            with self.subTest(approval=variant):
                raw = acquisition.canonical_json(variant) if variant is not None else None
                digest = acquisition.sha256(raw) if raw is not None else None
                with self.assertRaises(PermissionError):
                    acquisition.attempt(self.ledger, raw, digest, provider)
        with self.assertRaises(PermissionError):
            acquisition.attempt(self.ledger, self.approval, "bad digest", provider)
        provider.assert_not_called()
        self.assertFalse(self.ledger.exists())

    def test_success_verifies_provenance_and_prevents_repeat(self):
        def provider(request):
            self.assertEqual(request, acquisition.REQUEST)
            self.assertEqual(self.read("attempt.json")["approval_sha256"], self.digest)
            self.assertFalse((self.ledger / "outcome.json").exists())
            return acquisition.synthetic_provider(request)

        provider = Mock(side_effect=provider)
        self.assertEqual(self.run_attempt(provider), self.ledger)
        receipt, outcome = self.read("receipt.json"), self.read("outcome.json")
        self.assertEqual(outcome["status"], "complete")
        self.assertEqual(outcome["report"]["third_benchmark"], "SPY")
        self.assertIsInstance(outcome["report"]["headline_delta_sharpe"], float)
        self.assertFalse(outcome["report"]["evaluation_authorized"])
        self.assertEqual(outcome["attempt_id"], self.read("attempt.json")["attempt_id"])
        for name, digest in (receipt["sha256"] | outcome["results_sha256"]).items():
            self.assertEqual(acquisition.sha256((self.ledger / name).read_bytes()), digest)
        alternate = acquisition.canonical_json({**json.loads(self.approval), "operator": "another operator"})
        with self.assertRaises(PermissionError):
            acquisition.attempt(self.ledger, alternate, acquisition.sha256(alternate), provider)
        provider.assert_called_once()

    def test_provider_failure_consumes_slot(self):
        provider = Mock(side_effect=RuntimeError("fixture provider failed"))
        with self.assertRaises(RuntimeError):
            self.run_attempt(provider)
        outcome = self.read("outcome.json")
        self.assertEqual(outcome["status"], "failed")
        self.assertEqual(outcome["phase"], "provider call")
        with self.assertRaises(PermissionError):
            self.run_attempt(provider)
        provider.assert_called_once()

    def test_empty_claim_from_interrupted_process_blocks_retry(self):
        self.ledger.mkdir()
        provider = Mock()
        with self.assertRaises(PermissionError):
            self.run_attempt(provider)
        provider.assert_not_called()

    def test_invalid_response_archived_without_evaluation(self):
        frozen, prices, quotes = acquisition.synthetic_provider(acquisition.REQUEST)
        prices.index = prices.index[:-1].append(pd.DatetimeIndex(["2026-01-01"]))
        provider = Mock(return_value=(frozen, prices, quotes))
        with self.assertRaisesRegex(ValueError, "outside the approved"):
            self.run_attempt(provider)
        self.assertTrue((self.ledger / "receipt.json").exists())
        self.assertEqual(self.read("outcome.json")["phase"], "validate and evaluate")
        self.assertFalse(list(self.ledger.glob("result-*")))
        with self.assertRaises(PermissionError):
            self.run_attempt(provider)
        provider.assert_called_once()

    def test_concurrent_call_cannot_acquire_during_first_call(self):
        entered, release = Event(), Event()

        def blocked_provider(_):
            entered.set()
            release.wait(timeout=5)
            raise RuntimeError("end fixture")

        second = Mock()
        with ThreadPoolExecutor(max_workers=2) as executor:
            running = executor.submit(self.run_attempt, blocked_provider)
            try:
                self.assertTrue(entered.wait(timeout=5))
                with self.assertRaises(PermissionError):
                    self.run_attempt(second)
                second.assert_not_called()
            finally:
                release.set()
            with self.assertRaises(RuntimeError):
                running.result(timeout=5)

