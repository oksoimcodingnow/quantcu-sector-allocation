"""Check the evaluation exhibit rehearsal using fabricated inputs."""
from pathlib import Path
import tempfile
import unittest

import pandas as pd

from evaluation_runner import SECTORS
from synthetic_exhibits import build, wealth_for_plot


class ExhibitTests(unittest.TestCase):
    def test_synthetic_exhibits(self):
        with tempfile.TemporaryDirectory() as directory:
            output = build(Path(directory) / "exhibits")
            for number in range(7, 10):
                svg = (output / f"F{number:02}.svg").read_text(encoding="utf-8")
                self.assertIn("Synthetic fixture", svg)
            for number in range(9, 13):
                frame = pd.read_csv(output / f"T{number:02}.csv")
                self.assertFalse(frame.empty)
                self.assertTrue(frame.Data.str.contains("Synthetic fixture").all())
            summary = pd.read_csv(output / "T09.csv")
            self.assertEqual(set(summary["Third benchmark"]), {"SPY"})

            self.assertEqual(set(summary["Portfolio"]), {"C3", "EW", "60/40", "SPY"})
            chart = (output / "F08.svg").read_text(encoding="utf-8")
            for sector in SECTORS:
                self.assertIn(f"<!-- {sector} -->", chart)
            for benchmark_asset in ("SPY", "AGG"):
                self.assertNotIn(f"<!-- {benchmark_asset} -->", chart)
            annual = pd.read_csv(output / "T10.csv")
            self.assertTrue(annual.groupby("Portfolio")["Breach years total"]
                            .first().eq(annual.groupby("Portfolio")["Loss limit breached"].sum()).all())
            entry = pd.read_csv(output / "T11.csv")
            self.assertEqual(set(entry.stage), {"first_entry", "trough_entry"})
            self.assertEqual(len(entry.query("ETF != 'Total'")), 18)
            totals = entry.query("ETF == 'Total'")[["weight", "shrunk_share", "sample_share"]]
            self.assertEqual(len(totals), 2)
            self.assertTrue((totals - 1).abs().lt(1e-10).all().all())
            drift = pd.read_csv(output / "T11_trough_drift.csv")
            self.assertEqual(set(drift.stage), {"trough_drift"})
            for column in ("weight", "shrunk_share", "sample_share"):
                self.assertAlmostEqual(drift.loc[drift.ETF == "Total", column].item(), 1)
            self.assertIn("C3 stopped", annual.Portfolio.values)
            fixed = pd.read_csv(output / "T09_fixed_fee.csv")
            self.assertTrue(fixed.benchmark_fee_bp.eq(10).all())
            crisis = pd.read_csv(output / "T12.csv")
            fields = {"Crisis_Cumulative net return %", "Full_CAGR %", "Full_Sharpe",
                      "Full_Cumulative net return %", "Full_dd_trigger_months"}
            self.assertTrue(fields.issubset(crisis.columns))
            self.assertIn("C3 stopped", set(crisis["Portfolio"]))

    def test_weight_ticks(self):
        from paper.render import plt, sector_weights
        from synthetic_exhibits import label_holding_months
        from evaluation_runner import HOLDINGS
        fig, ax = plt.subplots()
        self.addCleanup(plt.close, fig)
        sector_weights(ax, pd.DataFrame({"XLB": 1.0}, index=HOLDINGS), month_end=True)
        label_holding_months(ax)
        self.assertEqual(tuple(ax.dataLim.intervalx), tuple(ax.get_xticks()[[0, -1]]))

    def test_wealth_starts_at_inception_and_uses_month_ends(self):
        source = pd.DataFrame({"C3": [101.0, 102.0]},
                              index=pd.period_range("2022-01", periods=2, freq="M"))
        plot = wealth_for_plot(source)
        self.assertEqual(list(plot.index.strftime("%Y-%m-%d")),
                         ["2021-12-31", "2022-01-31", "2022-02-28"])
        self.assertEqual(list(plot["C3"]), [100.0, 101.0, 102.0])
