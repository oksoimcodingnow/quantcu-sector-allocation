"""Verify evaluation mechanics using fabricated observations only."""
import json
import subprocess
import sys
import unittest
from unittest.mock import patch

import numpy as np
import pandas as pd

import evaluation_runner as ev


class EvaluationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.closes = ev.session_closes()
        cls.frozen, cls.snapshot, cls.quotes = ev.fixture(cls.closes)
        cls.tables, cls.status = ev.evaluate(cls.frozen, cls.snapshot, cls.quotes)

    def test_sealed_command_refuses(self):
        for args in ([], ["--real"]):
            result = subprocess.run([sys.executable, "-B", str(ev.ROOT / "evaluation_runner.py"), *args],
                                    capture_output=True, text=True)
            self.assertEqual(result.returncode, 2)
            self.assertIn("Evaluation sealed", result.stderr)

    def test_calendar_and_timing(self):
        timing = self.tables["timing"]
        self.assertEqual(len(timing), 48)
        self.assertEqual(list(self.tables["annual_returns"].index), [2022, 2023, 2024, 2025])
        self.assertEqual(str(timing.fit_start.iloc[0]), "2016-12")
        self.assertEqual(str(timing.fit_end.iloc[0]), "2021-11")
        self.assertEqual(str(timing.fit_end.iloc[-1]), "2025-10")
        self.assertEqual(str(timing.trade_date.iloc[0].date()), "2021-12-31")
        self.assertTrue((timing.cash_quote_date < timing.trade_date).all())

    def test_funding_and_drift(self):
        turnover = self.tables["turnover"]
        np.testing.assert_allclose(turnover.iloc[0], 1)
        target = self.tables["weights"]
        prior = self.tables["drifted_weights"]
        np.testing.assert_allclose(target.sum(axis=1), 1)
        np.testing.assert_allclose(prior.sum(axis=1), 1)
        trade = (target.iloc[1] - prior.iloc[0]).abs().sum()
        self.assertAlmostEqual(turnover.C3.iloc[1], trade)
        gross = self.tables["gross_returns"]
        net = self.tables["net_returns"][gross.columns]
        np.testing.assert_allclose(net, (1 - .001 * turnover) * (1 + gross) - 1)

    def test_turnover_uses_the_evaluation_horizon(self):
        holdings = ev.HOLDINGS[:24]
        with patch.object(ev, "HOLDINGS", holdings):
            tables, status = ev.evaluate(self.frozen, self.snapshot, self.quotes)
        turnover = tables["turnover"]
        summary = tables["summary"]["turnover_per_year"]
        np.testing.assert_allclose(summary.loc[turnover.columns], turnover.sum() / 2)
        stop = status["stop_replay"]
        self.assertEqual(stop["status"], "executed")
        self.assertAlmostEqual(summary["C3 stopped"],
                               (turnover.C3.loc[:stop["sale"]].sum() + 1) / 2)

    def test_future_shock_cannot_change_early_weights(self):
        # Change one holding return without changing the frozen overlap.
        changed = self.snapshot.copy()
        changed.loc[self.closes["2023-02"]:, "XLB"] *= 1.25
        returns, _, _ = ev.returns_and_cash(self.frozen, changed, self.quotes, self.closes)
        _, _, weights, _, _, _ = ev.portfolios(returns)
        pd.testing.assert_frame_equal(weights["C3"].loc[:"2023-03"], self.tables["weights"].loc[:"2023-03"])
        self.assertFalse(np.allclose(weights["C3"].loc["2023-04"], self.tables["weights"].loc["2023-04"]))

    def test_monthly_overlap_inclusive_boundary(self):
        self.assertEqual(ev.OVERLAP_TOLERANCE_BP, 0.02)
        self.assertEqual(ev.EPS, 1e-12)
        frozen = self.frozen.copy()
        snapshot = self.snapshot.copy()
        frozen[:] = 100.
        snapshot[:] = 100.
        for sign in (-1, 1):
            for shift in (0.00019999, 0.0002, 0.00020001):
                with self.subTest(sign=sign, shift=shift):
                    snapshot.loc[frozen.index[-1], "XLB"] = round(100 + sign * shift, 8)
                    info = {}
                    args = (frozen, snapshot, self.quotes, self.closes)
                    if shift > 0.0002:
                        with self.assertRaises(ev.OverlapMismatch):
                            ev.returns_and_cash(*args)
                        continue
                    got, _, _ = ev.returns_and_cash(*args, overlap_record=info)
                    self.assertEqual(info["comparisons"], 671)
                    self.assertAlmostEqual(info["max_absolute_difference_bp"], shift * 100)
                    self.assertEqual(got.loc["2021-12", "XLB"], 0.)
                    self.assertAlmostEqual(got.loc["2022-01", "XLB"],
                                           100 / (100 + sign * shift) - 1)

    def test_bad_overlap_and_bad_quotes(self):
        changed = self.snapshot.copy()
        changed.loc[self.closes["2021-12"], "XLB"] *= 1.1
        with self.assertRaisesRegex(ValueError, "Overlap"):
            ev.returns_and_cash(self.frozen, changed, self.quotes, self.closes)
        with self.assertRaisesRegex(ValueError, "strictly before"):
            ev.returns_and_cash(self.frozen, self.snapshot, self.quotes.iloc[1:], self.closes)
        stale = self.quotes.copy()
        stale.index = stale.index - pd.Timedelta(days=8)
        with self.assertRaisesRegex(ValueError, "Stale"):
            ev.returns_and_cash(self.frozen, self.snapshot, stale, self.closes)
        with self.assertRaisesRegex(ValueError, "complete prices"):
            ev.returns_and_cash(self.frozen, self.snapshot.iloc[:-1], self.quotes, self.closes)

    def test_limits_and_exit_boundaries(self):
        self.assertEqual(ev.breaches(pd.Series([-.25, -.2501])).tolist(), [False, True])
        months = ev.HOLDINGS[:4]
        r = pd.Series([-.2, .1, .08, -.1], index=months)
        cash = pd.Series(0., index=months)
        stopped, record = ev.exit_path(r, cash, .2, .001)
        np.testing.assert_allclose(stopped, [-.2, .1, -.001, 0])
        self.assertEqual(record["first_reserve"], "2022-03")
        late, pending = ev.exit_path(r.iloc[:2], cash.iloc[:2], .2, .001)
        pd.testing.assert_series_equal(late, r.iloc[:2])
        self.assertEqual(pending["scheduled_sale"], "2022-02")
        self.assertEqual(pending["status"], "pending")
        self.assertNotIn("sale", pending)

    def test_risk_shares_and_spy_benchmark(self):
        attribution = self.tables["attribution"]
        for _, group in attribution.groupby("stage"):
            self.assertEqual(len(group), 9)
            np.testing.assert_allclose(group[["weight", "sample_share", "shrunk_share"]].sum(), 1)
        self.assertEqual(set(self.tables["benchmark_comparisons"].index), {"EW", "60/40", "SPY"})
        self.assertEqual(self.status["third_benchmark"], "SPY")
        scores = self.tables["fee_stress"][10]
        self.assertAlmostEqual(self.status["headline_delta_sharpe"], scores.C3 - scores[list(ev.BASELINES)].max())
        np.testing.assert_allclose(self.tables["turnover"]["SPY"], np.r_[1., np.zeros(47)])
        raw = self.snapshot.SPY.pct_change().iloc[-48:].to_numpy()
        raw[0] = (1 + raw[0]) * .999 - 1
        np.testing.assert_allclose(self.tables["net_returns"]["SPY"], raw)
        self.assertFalse(self.status["evaluation_authorized"])

    def test_spy_can_set_the_hurdle(self):
        values = pd.Series({"C3": 1.0, "EW": .9, "60/40": .8, "SPY": 1.1})
        result = ev.headline_comparison(values, {"SPY": 2.0}, ev.BASELINES, 0)
        self.assertEqual(result["strongest_benchmarks"], {"SPY": 2.0})
        self.assertAlmostEqual(result["headline_delta_sharpe"], -.1)
        self.assertEqual(result["decision"], "unfavorable")

    def test_headline_ties_and_undefined_sharpe(self):
        names = ("EW", "60/40", "mock B3")
        tracking = pd.Series([3.5, 5.5, 7.5], index=names)
        scores = pd.Series([1.25, 1.0, 1.0, 0.8], index=["C3", *names])
        result = ev.headline_comparison(scores, tracking, names, 0)
        self.assertEqual(result["headline_delta_sharpe"], 0.25)
        self.assertEqual(result["strongest_benchmarks"], {"EW": 3.5, "60/40": 5.5})
        self.assertEqual(result["decision"], "favorable")
        breach = ev.headline_comparison(scores, tracking, names, 1)
        self.assertEqual(breach["decision"], "unfavorable")
        tracking.loc["EW"] = float("inf")
        missing = ev.headline_comparison(scores, tracking, names, 0)
        self.assertIsNone(missing["strongest_benchmarks"]["EW"])
        json.dumps(missing, allow_nan=False)
        scores.loc["C3"] = 1.0
        self.assertEqual(ev.headline_comparison(scores, tracking, names, 0)["decision"], "unfavorable")
        scores.loc["C3"] = 0.75
        self.assertEqual(ev.headline_comparison(scores, tracking, names, 0)["headline_delta_sharpe"], -0.25)
        scores.loc["mock B3"] = float("nan")
        result = ev.headline_comparison(scores, tracking, names, 0)
        self.assertIsNone(result["headline_delta_sharpe"])
        self.assertEqual(result["decision"], "undefined Sharpe")
        self.assertEqual(result["strongest_benchmarks"], {})

    def test_c3_cap25_bounds_and_kkt(self):
        self.assertEqual(ev.CANDIDATE, "capped C3 (25%)")
        self.assertEqual(ev.MAX_SECTOR_WEIGHT, 0.25)
        self.assertEqual(self.status["candidate"], "capped C3 (25%)")
        self.assertEqual(self.status["max_sector_weight"], 0.25)
        weights = self.tables["weights"].loc[:, list(ev.SECTORS)]
        self.assertEqual(weights.shape, (48, 9))
        self.assertTrue((weights.to_numpy() >= -ev.EPS).all())
        self.assertTrue((weights.to_numpy() <= ev.MAX_SECTOR_WEIGHT + ev.EPS).all())
        np.testing.assert_allclose(weights.sum(axis=1), 1.0, atol=ev.EPS, rtol=0)
        self.assertGreaterEqual(weights.max().max(), ev.MAX_SECTOR_WEIGHT - 1e-7)
        returns, _, _ = ev.returns_and_cash(self.frozen, self.snapshot, self.quotes, self.closes)
        window = returns.loc[ev.HOLDINGS[0] - 61:ev.HOLDINGS[0] - 2, list(ev.SECTORS)]
        w, covariance, _, _ = ev.c3_fit(window)
        marginal = covariance @ w
        self.assertLessEqual(marginal[w > 1e-7].max(), marginal[w < ev.MAX_SECTOR_WEIGHT - 1e-7].min() + 1e-8)
        trough = self.tables["attribution"].query("stage == 'trough_entry' and weight >= 0.25 - 1e-7")
        self.assertFalse(trough.empty)
        self.assertTrue((trough["shrunk_share"] < trough["weight"]).all())

    def test_fee_crossings(self):
        self.assertEqual(ev.crossover(lambda bp: -1)["status"], "behind at zero")
        self.assertEqual(ev.crossover(lambda bp: -bp)["status"], "equal at zero")
        self.assertEqual(ev.crossover(lambda bp: 1)["status"], "ahead through 500 bp")
        self.assertAlmostEqual(ev.crossover(lambda bp: 22.8 - bp)["bp"], 22.8)
