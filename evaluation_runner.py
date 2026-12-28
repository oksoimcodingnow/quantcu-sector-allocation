"""Rehearse the draft QuantCU evaluation with fabricated inputs."""
import argparse
from functools import lru_cache
from fractions import Fraction
import json
from pathlib import Path
import tempfile

import exchange_calendars as xc
import numpy as np
import pandas as pd
from scipy.optimize import brentq, minimize

ROOT = Path(__file__).resolve().parent
TRAIN_END = pd.Period("2021-12", freq="M")
HOLDINGS = pd.period_range("2022-01", "2025-12", freq="M")
HISTORY = pd.period_range("2016-11", TRAIN_END, freq="M")
CUTS = HISTORY.append(HOLDINGS)
SECTORS = ("XLB", "XLE", "XLF", "XLI", "XLK", "XLP", "XLU", "XLV", "XLY")
ASSETS = (*SECTORS, "SPY", "AGG")
BASELINES = ("EW", "60/40", "SPY")
# Register a third benchmark only when its portfolio and training coverage are implemented.
IMPLEMENTED_THIRD_BENCHMARKS = {"SPY": ("SPY",)}
LABEL = "Synthetic fixture | training-to-evaluation rehearsal"
DIAGNOSTIC_FEES_BP = (0, 10, 20)
EPS = 1e-12
CANDIDATE = "capped C3 (25%)"
MAX_SECTOR_WEIGHT = 0.25
# Student-selected pre-acquisition policy, only for monthly ETF return revisions.
OVERLAP_TOLERANCE_BP = 0.02


def session_closes():
    sessions = xc.get_calendar("XNYS", start="2016-11-01", end="2025-12-31").sessions
    sessions = sessions.tz_localize(None)
    return pd.Series(sessions, index=sessions.to_period("M")).groupby(level=0).last()


def fixture(closes, seed=873):
    rng = np.random.default_rng(seed)
    market = rng.normal(.007, .032, (len(closes), 1))
    changes = market + rng.normal(0, .024, (len(closes), len(ASSETS)))
    changes[:, -1] = rng.normal(.003, .013, len(closes))
    changes[closes.index.get_loc("2022-02"), :-1] -= .24
    prices = pd.DataFrame(100 * np.exp(changes.cumsum(axis=0)), index=closes, columns=ASSETS)
    frozen = prices.loc[closes.loc[HISTORY]].copy()
    # A different adjusted-close scale is safe when the overlap ratios agree.
    snapshot = prices * np.linspace(.8, 1.2, len(ASSETS))
    trades = closes.loc[HOLDINGS - 1]
    quotes = pd.Series(2.1, index=pd.DatetimeIndex(trades) - pd.Timedelta(days=1))
    return frozen, snapshot, quotes


class OverlapMismatch(ValueError):
    def __init__(self, symbol, month, difference):
        super().__init__("Overlap returns disagree with the frozen estimation history.")
        self.diagnostic = {"symbol": symbol, "month": str(month),
                           "max_absolute_difference_bp": float(difference) * 10_000,
                           "tolerance_bp": OVERLAP_TOLERANCE_BP}


def returns_and_cash(frozen, snapshot, quotes, closes, *, overlap_record=None):
    for prices, dates in ((frozen, closes.loc[HISTORY]), (snapshot, closes)):
        if (tuple(prices.columns) != ASSETS or not prices.index.equals(pd.DatetimeIndex(dates))
                or not np.isfinite(prices).to_numpy().all() or (prices <= 0).to_numpy().any()):
            raise ValueError("Expected positive, complete prices on the approved month-end sessions.")
    frozen_returns = frozen.pct_change().iloc[1:]
    snapshot_returns = snapshot.pct_change().iloc[1:]
    if not np.isfinite(OVERLAP_TOLERANCE_BP) or OVERLAP_TOLERANCE_BP < 0:
        raise ValueError("Invalid overlap tolerance.")
    # Exact ratios of the decimal representations of loaded prices avoid
    # subtracting nearly equal floats at the inclusive 0.02 bp boundary.
    def ratios(prices):
        levels = [Fraction(str(value)) for value in prices]
        return [b / a for a, b in zip(levels, levels[1:])]
    shared = snapshot.loc[frozen.index]
    gaps = ((abs(a - b), symbol, month.to_period("M"))
            for symbol in ASSETS
            for month, a, b in zip(frozen.index[1:], ratios(frozen[symbol]), ratios(shared[symbol])))
    delta, symbol, month = max(gaps, key=lambda item: item[0])
    worst = float(delta)
    if delta > Fraction(str(OVERLAP_TOLERANCE_BP)) / 10_000:
        raise OverlapMismatch(symbol, month, worst)
    if overlap_record is not None:
        overlap_record.update(symbol=symbol, month=str(month),
                              max_absolute_difference_bp=worst * 10_000,
                              tolerance_bp=OVERLAP_TOLERANCE_BP,
                              comparisons=int(frozen_returns.size))
    returns = pd.concat([frozen_returns, snapshot_returns.loc[closes.loc[HOLDINGS]]])
    returns.index = returns.index.to_period("M")
    if (not isinstance(quotes.index, pd.DatetimeIndex) or quotes.index.hasnans
            or not quotes.index.is_monotonic_increasing or not quotes.index.is_unique):
        raise ValueError("Expected ordered, unique Treasury quote dates.")
    trades = pd.DatetimeIndex(closes.loc[HOLDINGS - 1])
    quote_positions = quotes.index.searchsorted(trades, side="left") - 1
    if (quote_positions < 0).any():
        raise ValueError("Missing Treasury quote strictly before trade.")
    dates = quotes.index[quote_positions]
    if ((trades - dates).days > 7).any():
        raise ValueError("Stale Treasury quote.")
    price = 1 - 91 * quotes.iloc[quote_positions].to_numpy() / 36000
    if not np.isfinite(price).all() or (price <= 0).any():
        raise ValueError("Invalid Treasury discount quote.")
    days = (pd.DatetimeIndex(closes.loc[HOLDINGS]) - trades).days
    return returns, pd.Series(price ** (-days / 91) - 1, index=HOLDINGS), dates


def c3_fit(window):
    """Match the constant-correlation estimator and 25%-capped SLSQP fit in the frozen notebook."""
    if not window.shape == (60, len(SECTORS)):
        raise ValueError("C3 requires 60 complete sector returns.")
    x = (window - window.mean()).to_numpy()
    count, size = x.shape
    biased = x.T @ x / count
    vol = np.sqrt(np.diag(biased))
    if (vol <= 0).any():
        raise ValueError("Zero sector volatility in C3 fit.")
    products = np.outer(vol, vol)
    rho_bar = (biased / products)[np.triu_indices(size, 1)].mean()
    target = rho_bar * products
    np.fill_diagonal(target, vol**2)
    noise = (x**2).T @ (x**2) / count - biased**2
    theta = (x**3).T @ x / count - np.diag(biased)[:, None] * biased
    np.fill_diagonal(theta, 0)
    rho = np.trace(noise) + rho_bar * (theta * np.outer(1 / vol, vol)).sum()
    distance = ((biased - target)**2).sum()
    intensity = np.clip((noise.sum() - rho) / (count * distance), 0, 1) if distance else 0.
    sample = window.cov().to_numpy()
    covariance = (1 - intensity) * sample + intensity * target * count / (count - 1)
    scale = np.diag(covariance).mean()
    fit = minimize(lambda w: w @ covariance @ w / scale, np.full(size, 1 / size),
                   jac=lambda w: 2 * (covariance @ w) / scale, method="SLSQP",
                   bounds=[(0, MAX_SECTOR_WEIGHT)] * size,
                   constraints={"type": "eq", "fun": lambda w: w.sum() - 1,
                                "jac": lambda w: np.ones(size)},
                   options={"ftol": 1e-13, "maxiter": 500})
    if (not fit.success or (fit.x < -EPS).any() or (fit.x > MAX_SECTOR_WEIGHT + EPS).any()
            or not np.isclose(fit.x.sum(), 1, atol=EPS, rtol=0)):
        raise RuntimeError(f"C3 fit failed: {fit.message}")
    marginal = covariance @ fit.x
    funded = fit.x > 1e-7
    spare = fit.x < MAX_SECTOR_WEIGHT - 1e-7
    if not funded.any() or not spare.any() or marginal[funded].max() > marginal[spare].min() + 1e-8:
        raise RuntimeError("C3 fit failed the bounded optimality check.")
    return fit.x, covariance, sample, intensity


def portfolios(returns):
    scores = returns.loc[HOLDINGS]
    weights = {k: pd.DataFrame(0., index=HOLDINGS, columns=ASSETS)
               for k in ("C3", *BASELINES)}
    weights["EW"].loc[:, list(SECTORS)] = 1 / len(SECTORS)
    weights["60/40"][["SPY", "AGG"]] = [.6, .4]
    if len(BASELINES) == 3:
        # Single-instrument comparator only. SPY is the configured third benchmark.
        assets = IMPLEMENTED_THIRD_BENCHMARKS.get(BASELINES[2], ())
        if len(assets) != 1 or assets[0] not in ASSETS:
            raise ValueError("Third benchmark requires a reviewed single-instrument allocation.")
        weights[BASELINES[2]].loc[:, assets[0]] = 1.0
    covariances = {}
    intensities = {}
    for month in HOLDINGS:
        window = returns.loc[month - 61:month - 2, list(SECTORS)]
        target, shrunk, sample, intensity = c3_fit(window)
        weights["C3"].loc[month, list(SECTORS)] = target
        covariances[month] = shrunk, sample
        intensities[month] = intensity
    gross, turnover, drift = {}, {}, {}
    for name, target in weights.items():
        marked = target * (1 + scores)
        total = marked.sum(axis=1)
        drift[name] = marked.div(total, axis=0)
        turnover[name] = (target - drift[name].shift(fill_value=0)).abs().sum(axis=1)
        gross[name] = total - 1
    return pd.DataFrame(gross), pd.DataFrame(turnover), weights, drift, covariances, intensities


def depth(returns):
    nav = (1 + returns).cumprod()
    return 1 - nav / nav.cummax().clip(lower=1)


def exit_path(returns, cash, threshold, fee):
    triggers = depth(returns) >= threshold - EPS
    if not triggers.any():
        return returns.copy(), {"status": "no signal"}
    signal = triggers.idxmax()
    sale, reserve = signal + 1, signal + 2
    record = {"status": "pending", "signal": str(signal)}
    if sale in returns.index:
        record["scheduled_sale"] = str(sale)
    if reserve not in returns.index:
        return returns.copy(), record
    stopped = returns.copy()
    stopped.loc[reserve:] = cash.loc[reserve:]
    stopped.loc[reserve] = (1 - fee) * (1 + cash[reserve]) - 1
    return stopped, {"status": "executed", "signal": str(signal),
                     "sale": str(sale), "first_reserve": str(reserve)}


def sharpe(returns, cash):
    excess = returns.sub(cash, axis=0)
    volatility = excess.std()
    return np.sqrt(12) * excess.mean() / volatility.where(volatility > EPS)


def headline_comparison(scores, tracking_errors, benchmark_names, c3_breaches):
    """Summarize the primary comparison only when all three baselines are available."""
    result = {"headline_delta_sharpe": None, "strongest_benchmarks": {},
              "decision": "pending third benchmark"}
    if len(benchmark_names) != 3 or len(set(benchmark_names)) != 3:
        return result
    selected = scores.reindex(["C3", *benchmark_names])
    if not np.isfinite(selected.to_numpy(dtype=float)).all():
        return {**result, "decision": "undefined Sharpe"}
    baseline_scores = selected.loc[list(benchmark_names)]
    best = baseline_scores.max()
    gap = float(selected["C3"] - best)
    tied = {}
    for name in benchmark_names:
        if baseline_scores.loc[name] == best:
            error = tracking_errors.get(name)
            tied[name] = float(error) if error is not None and np.isfinite(error) else None
    return {"headline_delta_sharpe": gap, "strongest_benchmarks": tied,
            "decision": "favorable" if gap > 0 and c3_breaches == 0 else "unfavorable"}


def annual(returns):
    return (1 + returns).groupby(returns.index.year).prod() - 1


def breaches(yearly):
    return yearly < -.25 - EPS


def tail(returns):
    losses = np.sort(-returns)[::-1]
    mass = len(losses) / 20
    whole = int(mass)
    return losses[whole], (losses[:whole].sum() + (mass - whole) * losses[whole]) / mass


def crossover(gap):
    values = [gap(bp) for bp in range(501)]
    if not np.isfinite(values).all():
        return {"status": "undefined"}
    if values[0] < -EPS:
        return {"status": "behind at zero"}
    if abs(values[0]) <= EPS:
        return {"status": "equal at zero", "bp": 0}
    for bp in range(1, len(values)):
        if values[bp] <= 0:
            return {"status": "first crossing", "bp": brentq(gap, bp - 1, bp)}
    return {"status": "ahead through 500 bp"}


def risk_shares(w, covariance):
    contributions = w * (covariance @ w)
    variance = contributions.sum()
    if variance <= 0:
        raise ValueError("Risk shares undefined for zero portfolio variance.")
    return contributions / variance


def evaluate(frozen, snapshot, quotes, *, exit_cost_legs=1):
    if type(exit_cost_legs) is not int or exit_cost_legs not in (1, 2):
        raise ValueError("Expected one or two exit legs.")
    closes = session_closes()
    returns, cash, quote_dates = returns_and_cash(frozen, snapshot, quotes, closes)
    gross, turnover, weights, drift, covariances, intensities = portfolios(returns)
    def net(bp):
        return (1 - bp / 10000 * turnover) * (1 + gross) - 1

    limits = json.loads((ROOT / "training_reference.json").read_text("utf8"))["metrics"]
    continued = net(10)
    paths = continued.copy()
    paths["C3 stopped"], exit_record = exit_path(continued.C3, cash, limits["stop_dd"], .001 * exit_cost_legs)
    nav = 100 * (1 + paths).cumprod()
    dd = paths.apply(depth)
    yearly = annual(paths)
    violations = breaches(yearly)
    summary = pd.DataFrame({"Sharpe": sharpe(paths, cash),
                            "CAGR": (nav.iloc[-1] / 100) ** (12 / len(paths)) - 1,
                            "volatility": np.sqrt(12) * paths.std(),
                            "max_drawdown_depth": dd.max(),
                            "breach_years": violations.sum(),
                            "warn_var_months": (paths < -limits["warn_var"]).sum(),
                            "warn_es_months": (paths < -limits["warn_es"]).sum(),
                            "dd_trigger_months": (dd >= limits["stop_dd"] - EPS).sum()})
    summary[["VaR95", "ES95"]] = pd.DataFrame({k: tail(paths[k]) for k in paths},
                                               index=["VaR95", "ES95"]).T
    years_held = len(paths) / 12
    summary["turnover_per_year"] = turnover.sum() / years_held
    if exit_record["status"] == "executed":
        last = pd.Period(exit_record["sale"])
        summary.loc["C3 stopped", "turnover_per_year"] = (
            turnover.C3.loc[:last].sum() + exit_cost_legs
        ) / years_held
    else:
        summary.loc["C3 stopped", "turnover_per_year"] = summary.loc["C3", "turnover_per_year"]
    crisis = slice("2022-01", "2022-10")
    crisis_table = pd.DataFrame({"cumulative_return": (1 + paths.loc[crisis]).prod() - 1,
                                 "max_drawdown_depth": dd.loc[crisis].max()})
    fees = pd.DataFrame({bp: sharpe(net(bp), cash) for bp in DIAGNOSTIC_FEES_BP})
    comparisons = pd.DataFrame({
        "C3_sharpe_gap": fees.loc["C3", 10] - fees.loc[list(BASELINES), 10],
        "tracking_error_annual_pct": 100 * np.sqrt(12) * continued[list(BASELINES)].sub(continued.C3, axis=0).std(),
    })
    @lru_cache(maxsize=600)
    def fee_scores(bp):
        return sharpe(net(bp), cash)

    fixed_fee = {}
    statuses = {}
    for benchmark in BASELINES:
        def gap(bp):
            scores = fee_scores(bp)
            return scores.C3 - scores[benchmark]
        statuses[benchmark] = crossover(gap)
        fixed_fee[benchmark] = crossover(lambda bp: fee_scores(bp).C3 - fees.loc[benchmark, 10])
    comparisons["fee_status"] = [statuses[k]["status"] for k in BASELINES]
    comparisons["crossover_bp"] = [statuses[k].get("bp") for k in BASELINES]

    trough = dd.C3.idxmax() if dd.C3.max() > EPS else None
    attribution = []
    stages = [("first_entry", HOLDINGS[0], weights["C3"].iloc[0])]
    if trough is not None:
        stages.extend([("trough_entry", trough, weights["C3"].loc[trough]),
                       ("trough_drift", trough, drift["C3"].loc[trough])])
    for label, month, vector in stages:
        w = vector.loc[list(SECTORS)].to_numpy()
        shrunk, sample = covariances[month]
        attribution.append(pd.DataFrame({"stage": label, "holding": str(month), "ETF": SECTORS,
                                         "trade_date": closes[month - 1], "month_close": closes[month],
                                         "close_NAV": nav.C3[month], "weight": w,
                                         "shrunk_share": risk_shares(w, shrunk),
                                         "sample_share": risk_shares(w, sample)}))
    timing = pd.DataFrame({"fit_start": HOLDINGS - 61, "fit_end": HOLDINGS - 2,
                           "trade_date": closes.loc[HOLDINGS - 1].to_numpy(),
                           "holding_close": closes.loc[HOLDINGS].to_numpy(),
                           "cash_quote_date": quote_dates, "cash_return": cash,
                           "shrinkage_intensity": pd.Series(intensities)}, index=HOLDINGS)
    tables = {"summary": summary, "wealth": nav, "drawdown": dd, "annual_returns": yearly,
              "annual_breaches": violations, "net_returns": paths, "gross_returns": gross,
              "turnover": turnover, "weights": weights["C3"], "drifted_weights": drift["C3"],
              "attribution": pd.concat(attribution, ignore_index=True), "timing": timing,
              "fixed_benchmark_fee": pd.DataFrame.from_dict(fixed_fee, orient="index"),
              "crisis": crisis_table, "fee_stress": fees, "benchmark_comparisons": comparisons}
    decision = {"data": LABEL, "evaluation_authorized": False,
                "candidate": CANDIDATE, "max_sector_weight": MAX_SECTOR_WEIGHT,
                "third_benchmark": BASELINES[2] if len(BASELINES)==3 else "pending",
                **headline_comparison(fees[10], comparisons["tracking_error_annual_pct"], BASELINES,
                                      int(violations["C3"].sum())),
                "trough_month": str(trough) if trough is not None else None,
                "stop_replay": exit_record, "exit_cost_legs": exit_cost_legs,
                "reserve": "synthetic Treasury discount quote proxy",
                "crisis_start": "2022-01", "crisis_end": "2022-10"}
    return tables, decision


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--synthetic", action="store_true", help="Generate and evaluate a fabricated scenario.")
    modes.add_argument("--real", action="store_true", help="Check the sealed status.")
    args = parser.parse_args()
    if not args.synthetic:
        parser.exit(2, "Evaluation sealed. Authorization remains pending.\n")
    tables, record = evaluate(*fixture(session_closes()))
    dest = ROOT / "build"
    dest.mkdir(exist_ok=True)
    output = Path(tempfile.mkdtemp(prefix="evaluation-synthetic-", dir=dest))
    for name, table in tables.items():
        table.assign(Data=LABEL).to_csv(output / f"{name}.csv", index_label="period_or_path")
    (output / "status.json").write_text(json.dumps(record, indent=2, allow_nan=False) + "\n", encoding="utf8")
    print(output)


if __name__ == "__main__":
    main()
