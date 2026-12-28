"""Offline fixtures use only synthetic prices on the training calendar."""
import asyncio
import hashlib
import sys
import json
from pathlib import Path
import tempfile
import unittest

import exchange_calendars as xc
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent
REFERENCE = json.loads((ROOT / "training_reference.json").read_text("utf8"))


def setUpModule():
    if sys.platform == "win32":
        unittest.addModuleCleanup(asyncio.set_event_loop_policy, asyncio.get_event_loop_policy())
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())


def fixture(folder):
    dates = xc.get_calendar("XNYS", start="2004-11-01", end="2021-12-31").sessions
    rng = np.random.default_rng(987)
    returns = rng.normal(.00025, .007, (len(dates), 11))
    returns[:, :9] += rng.normal(0, .006, (len(dates), 1))
    names = REFERENCE["sources"][0]["symbols"] + ["SPY", "AGG"]
    prices = pd.DataFrame(100 * (1 + returns).cumprod(axis=0), index=dates, columns=names)
    prices["^IRX"] = 1.5
    for source in REFERENCE["sources"]:
        path = folder / source["file"]
        path.parent.mkdir(parents=True, exist_ok=True)
        prices.loc[source["first"]:source["last"], source["symbols"]].to_csv(path, index_label="Date")
        receipt(path)


def receipt(path):
    record = {"retrieved_utc": "2026-01-01T00:00:00+00:00",
              "sha256": hashlib.sha256(path.read_bytes()).hexdigest(), "yfinance": "synthetic"}
    source = next(s for s in REFERENCE["sources"] if Path(s["file"]).name == path.name)
    for key in ("symbols", "source", "fields", "request_start", "end_exclusive"):
        record[key] = source[key]
    path.with_suffix(".receipt.json").write_text(json.dumps(record), encoding="utf8")


class FreshTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.inputs = Path(self.folder.name) / "inputs"
        fixture(self.inputs)

    def validate(self):
        from fresh_paper import stage_inputs
        with tempfile.TemporaryDirectory() as work:
            stage_inputs(self.inputs, Path(work), REFERENCE["sources"])

    def test_revisions_and_missing(self):
        self.validate()
        path = self.inputs / REFERENCE["sources"][2]["file"]
        data = pd.read_csv(path)
        data.loc[0, "AGG"] += .01
        data.to_csv(path, index=False)
        with self.assertRaisesRegex(ValueError, "hash mismatch"):
            self.validate()
        receipt(path)
        self.validate()
        path.with_suffix(".receipt.json").unlink()
        with self.assertRaises(FileNotFoundError):
            self.validate()
        path.unlink()
        with self.assertRaises(FileNotFoundError):
            self.validate()

    def test_original_receipts_with_request_manifest(self):
        entries = []
        for source in REFERENCE["sources"]:
            path = (self.inputs / source["file"]).with_suffix(".receipt.json")
            record = json.loads(path.read_text())
            entries.append(dict(record, file=source["file"]))
            path.write_text(json.dumps({k: record[k] for k in ("sha256", "retrieved_utc", "yfinance")}))
        with self.assertRaisesRegex(ValueError, "symbols"):
            self.validate()
        manifest = self.inputs / "build/run.json"
        manifest.parent.mkdir()
        manifest.write_text(json.dumps({"sources": entries}))
        self.validate()
        entries[0]["request_start"] = "2004-10-01"
        manifest.write_text(json.dumps({"sources": entries}))
        with self.assertRaisesRegex(ValueError, "request_start"):
            self.validate()

    def test_bounds_and_allowlists(self):
        for source in REFERENCE["sources"]:
            path = self.inputs / source["file"]
            original = path.read_bytes()
            data = pd.read_csv(path)
            for index, date in [(0, "2004-10-31"), (len(data)-1, source["end_exclusive"])]:
                with self.subTest(file=path.name, date=date):
                    changed = data.copy()
                    changed.loc[index,"Date"] = date
                    changed.to_csv(path, index=False)
                    receipt(path)
                    with self.assertRaisesRegex(ValueError, "dates"):
                        self.validate()
            data.assign(OTHER=1).to_csv(path, index=False)
            receipt(path)
            with self.assertRaisesRegex(ValueError, "symbols"):
                self.validate()
            path.write_bytes(original)
            receipt(path)
            sidecar = path.with_suffix(".receipt.json")
            record = json.loads(sidecar.read_text())
            record["end_exclusive"] = "2022-01-02"
            sidecar.write_text(json.dumps(record))
            with self.assertRaisesRegex(ValueError, "end_exclusive"):
                self.validate()
            receipt(path)

    def test_frozen_paper_rejects_alternate_bytes(self):
        from unittest.mock import patch
        from paper import build_paper
        (self.inputs / "training_reference.json").write_text(json.dumps(REFERENCE))
        with patch.object(build_paper, "ROOT", self.inputs), patch.object(
                build_paper, "execute_training") as execute:
            with self.assertRaises(AssertionError):
                build_paper.build()
            (self.inputs / REFERENCE["sources"][0]["file"]).unlink()
            with self.assertRaises(FileNotFoundError):
                build_paper.build()
            execute.assert_not_called()

    def test_full_paper(self):
        from unittest.mock import patch
        import fresh_paper as fresh

        def protected():
            files = [ROOT / "training_reference.json", ROOT / "QuantCU_Theme_A.ipynb"]
            files.extend(path for path in (ROOT / "paper").rglob("*")
                         if path.is_file() and "__pycache__" not in path.parts)
            for source in REFERENCE["sources"]:
                path = ROOT / source["file"]
                files.extend(candidate for candidate in (path, path.with_suffix(".receipt.json"))
                             if candidate.is_file())
            return {path: fresh.digest(path) for path in files}

        before = protected()
        sandbox = Path(self.folder.name)
        # Use a disposable output directory and the real frozen comparison tables.
        import shutil
        shutil.copytree(ROOT / "paper", sandbox / "paper")
        shutil.copyfile(ROOT / "training_reference.json", sandbox / "training_reference.json")
        with patch.object(fresh, "ROOT", sandbox):
            result = fresh.build(self.inputs)
        self.assertEqual(before, protected())
        paper = result / "paper"
        run = json.loads((paper / "run.json").read_text("utf8"))
        self.assertEqual(run["vintage"], fresh.LABEL)
        self.assertEqual(len(run["metrics"]), 135)
        for source in run["sources"]:
            self.assertEqual(source["sha256"], fresh.digest(self.inputs / source["file"]))
            self.assertLessEqual(source["last"], "2021-12-31")
        for name, expected in run["artifacts"].items():
            self.assertEqual(fresh.digest(result / name), expected)
        for path in (paper / "tables").glob("*.csv"):
            table = pd.read_csv(path)
            self.assertTrue(table.Vintage.eq(fresh.LABEL).all(), path)
            self.assertTrue(table["Data source"].eq("Synthetic fixture").all(), path)
        self.assertEqual(len(list((paper / "figures").glob("*"))), 21)
        for path in (paper / "figures").glob("*.svg"):
            svg = path.read_text("utf8")
            self.assertIn(fresh.LABEL, svg)
            self.assertIn("Synthetic fixture", svg)
            from PIL import Image
            with Image.open(path.with_suffix(".png")) as image:
                self.assertIn("Synthetic fixture", image.info["Title"])
            pdf = path.with_suffix(".pdf").read_bytes()
            self.assertIn("Synthetic fixture".encode("utf-16-be"), pdf)
        gallery = (paper / "index.html").read_text("utf8")
        self.assertIn(fresh.LABEL, gallery)
        self.assertIn("Synthetic fixture", gallery)
        self.assertTrue(run["synthetic"])
        prose = pd.read_csv(paper / "tables/prose.csv")
        numeric = prose.loc[prose.Line != 322, "Fresh"].astype(float)
        self.assertTrue(np.isfinite(numeric).all())
        scores = pd.read_csv(paper / "tables/T06.csv", index_col=0)
        self.assertIn(f"C3 {scores.loc['C3','Net Sharpe']:.5f}", gallery)
        report = (paper / "comparison.md").read_text("utf8")
        self.assertIn("Synthetic fixture", report)
        self.assertIn("C3 beats 60/40 | False | True | yes", report)
        self.assertIn("C3 annual loss breaches | 0 | 1 | yes", report)
