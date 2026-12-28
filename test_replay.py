"""Offline guard checks. No live inputs or Internet required."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import nbformat
import run_training as replay


class TrainingGuards(unittest.TestCase):
    def test_isolated_receipt_writer(self):
        import ast
        import hashlib
        from datetime import datetime, timezone
        from importlib.metadata import version
        import pandas as pd
        book = nbformat.read(replay.ROOT/"QuantCU_Theme_A.ipynb",4)
        source = next(c.source for c in book.cells if "def save_training_csv(" in c.source)
        writer = next(node for node in ast.parse(source).body
                      if isinstance(node, ast.FunctionDef) and node.name == "save_training_csv")
        scope = dict(datetime=datetime, timezone=timezone, hashlib=hashlib, json=json)
        exec(compile(ast.Module(body=[writer],type_ignores=[]), "receipt", "exec"),scope)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/"synthetic.csv"
            scope["save_training_csv"](pd.DataFrame({"synthetic":[1.0]}),path)
            log = json.loads(path.with_suffix(".receipt.json").read_text(encoding="utf8"))
            self.assertEqual(log["sha256"],hashlib.sha256(path.read_bytes()).hexdigest())
            self.assertEqual(log["yfinance"],version("yfinance"))
            self.assertIsNotNone(datetime.fromisoformat(log["retrieved_utc"]).tzinfo)

    def test_missing_or_changed_input_stops_before_kernel(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ref = "training_reference.json"
            (root/ref).write_bytes((replay.ROOT/ref).read_bytes())
            with patch.object(replay, "ROOT", root), patch("sys.argv", ["run_training.py"]), \
                    patch.object(replay, "NotebookClient") as client:
                with self.assertRaisesRegex(SystemExit, "Offline input missing"):
                    replay.main()
                fake = root/replay.FILES[0]
                fake.parent.mkdir(parents=True)
                fake.write_text("altered",encoding="utf8")
                with self.assertRaisesRegex(SystemExit, "Fingerprint mismatch"):
                    replay.main()
                client.assert_not_called()

    def test_reference_scope(self):
        ref = json.loads((replay.ROOT/"training_reference.json").read_text(encoding="utf8"))
        self.assertEqual(set(replay.FILES),{s["file"] for s in ref["sources"]})
        for s in ref["sources"]:
            self.assertLessEqual(s["last"],"2021-12-31")
            self.assertLessEqual(s["end_exclusive"],"2022-01-01")

    def test_notebook(self):
        book = nbformat.read(replay.ROOT/"QuantCU_Theme_A.ipynb",4)
        nbformat.validate(book)
        self.assertEqual(list(replay.ROOT.glob("*.ipynb")), [replay.ROOT/"QuantCU_Theme_A.ipynb"])
        exhibits = [c for c in book.cells if "reference-exhibit" in c.metadata.get("tags", [])]
        self.assertEqual(len(exhibits), 4)
        self.assertIn("monitor_original_c3(net8)", exhibits[-1].source)
        self.assertIn('get("QUANTCU_MODE") != "download"', book.cells[10].source)
        downloads = [c.source for c in book.cells if c.cell_type=="code" and "yf.download(" in c.source]
        self.assertEqual(len(downloads),3)
        for source in downloads:
            self.assertLess(source.index("require_download()"),source.index("yf.download("))
            self.assertTrue('end="2022-01-01"' in source or
                            ('end=stop' in source and '"2009-12-01"' in source))


if __name__ == "__main__":
    unittest.main()
