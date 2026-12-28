"""Build a pages 17–20 rehearsal directly from fabricated evaluation inputs."""
import argparse
import json
from pathlib import Path

import pandas as pd

import evaluation_runner as ev
from paper.render import plt, axis, save, sector_weights


def wealth_for_plot(wealth):
    inception = pd.DataFrame(100.0, index=pd.PeriodIndex([wealth.index[0] - 1]), columns=wealth.columns)
    path = pd.concat([inception, wealth])
    path.index = path.index.to_timestamp(how="end").normalize()
    return path


def label_holding_months(ax):
    ticks = ev.HOLDINGS[::6].append(ev.HOLDINGS[-1:])
    ax.set_xticks(ticks.to_timestamp(how="end").normalize(), ticks.astype(str), fontsize=8)


def build(output):
    tables, status = ev.evaluate(*ev.fixture(ev.session_closes()))
    return render_exhibits(output, tables, status)


def render_exhibits(output, tables, status):
    if status["data"] != ev.LABEL or status["evaluation_authorized"] is not False:
        raise ValueError("Only synthetic rehearsals are supported.")
    return _render(output, tables, status, ev.LABEL)


def _render(output, tables, status, figure_label):
    output.mkdir(parents=True)
    wealth = wealth_for_plot(tables["wealth"])
    for key, columns in (("F07", ["C3", *ev.BASELINES]), ("F09", ["C3", "C3 stopped"])):
        fig, ax = plt.subplots(figsize=(8, 4))
        for name in columns:
            ax.plot(wealth.index, wealth[name], label=name, linestyle="--" if name == "C3 stopped" else "-")
        ax.set_ylabel("Net wealth (initial value 100)")
        ax.set_title("Portfolio wealth" if key == "F07" else "C3 with and without the stop rule")
        if key == "F09":
            ax.axvspan(pd.Period(status["crisis_start"]).start_time,
                       pd.Period(status["crisis_end"]).end_time.normalize(), alpha=.16, color="gray",
                       label=f"Crisis window ({status['crisis_start']} to {status['crisis_end']})")
        if key == "F07" and status["third_benchmark"] == "pending":
            ax.set_title("Portfolio wealth | B3 pending")
        axis(ax)
        label_holding_months(ax)
        ax.legend()
        save(fig, key, output, figure_label)

    fig, ax = plt.subplots(figsize=(8, 4))
    sector_weights(ax, tables["weights"].loc[:, list(ev.SECTORS)], month_end=True)
    label_holding_months(ax)
    ax.set_title("C3 target sector weights")
    save(fig, "F08", output, figure_label)

    main_paths = ["C3", *ev.BASELINES]
    metrics = tables["summary"].loc[main_paths].join(tables["fee_stress"].add_prefix("Sharpe at bp "))
    metrics = metrics.join(tables["benchmark_comparisons"])
    metrics["Third benchmark"] = status["third_benchmark"]
    metrics["Headline decision"] = status["decision"]
    metrics["headline_delta_sharpe"] = status["headline_delta_sharpe"]
    metrics["strongest_benchmarks"] = json.dumps(status["strongest_benchmarks"], allow_nan=False)
    metrics.index.name = "Portfolio"
    for column in ("CAGR", "volatility", "max_drawdown_depth", "VaR95", "ES95"):
        metrics[column + " %"] = metrics.pop(column) * 100
    metrics["Max DD %"] = -metrics["max_drawdown_depth %"]
    annual = (tables["annual_returns"].stack() * 100).rename("Net return %").to_frame()
    annual.index.names = ["Year", "Portfolio"]
    annual["Loss limit breached"] = tables["annual_breaches"].stack()
    annual["Breach years total"] = annual["Loss limit breached"].groupby(level="Portfolio").transform("sum")
    crisis = (tables["crisis"] * 100).rename(columns={
        "cumulative_return": "Crisis_Cumulative net return %",
        "max_drawdown_depth": "Crisis_Max drawdown depth %",
    })
    summary = tables["summary"]
    crisis["Full_Cumulative net return %"] = (tables["wealth"].iloc[-1] / 100 - 1) * 100
    crisis["Full_CAGR %"] = summary["CAGR"] * 100
    crisis["Full_Sharpe"] = summary["Sharpe"]
    crisis["Full_Max drawdown depth %"] = summary["max_drawdown_depth"] * 100
    for column in ("warn_var_months", "warn_es_months", "dd_trigger_months", "breach_years"):
        crisis["Full_" + column] = summary[column]
    crisis.index.name = "Portfolio"
    for key, value in status["stop_replay"].items():
        crisis.loc["C3 stopped", f"Stop {key}"] = str(value)
    attribution = tables["attribution"]
    totals = attribution.groupby("stage", sort=False)[["weight", "shrunk_share", "sample_share"]].sum()
    attribution = pd.concat([attribution, totals.reset_index().assign(ETF="Total")], ignore_index=True)
    entry = attribution.loc[attribution.stage != "trough_drift"]
    fixed = tables["fixed_benchmark_fee"].rename_axis("Portfolio").assign(benchmark_fee_bp=10)
    exports = {"T09_fixed_fee": fixed, "T09": metrics, "T10": annual, "T11": entry, "T12": crisis,
               "T11_trough_drift": attribution.loc[attribution.stage == "trough_drift"]}
    for key, frame in exports.items():
        frame.assign(Data=status["data"]).to_csv(output / f"{key}.csv", index=not key.startswith("T11"))
    (output / "README.md").write_text(
        f"# {status['data']}\n\nThird benchmark — {status['third_benchmark']}. T10 covers evaluation years only. "
        f"T09_fixed_fee holds each comparator at 10 bp. C3 trough month — {status['trough_month'] or 'no drawdown'}. "
        "The real training-year appendix stays separate. T11_trough_drift contains the appendix rows. T09 Max DD % is signed as in T06. Depth columns show positive losses. "
        f"T12 uses {status['exit_cost_legs']} exit leg(s) at the base rate.\n",
        encoding="utf-8")
    return output


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--synthetic", action="store_true", required=True)
    parser.add_argument("--output", type=Path, required=True, help="New output directory")
    args = parser.parse_args()
    print(build(args.output))
