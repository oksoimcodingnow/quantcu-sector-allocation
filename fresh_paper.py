"""Build a new, isolated paper from a receipted training snapshot."""
import argparse
import asyncio
import csv
from datetime import datetime, timedelta
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import sys
import tempfile
from unittest.mock import patch

import pandas as pd

from run_training import FILES, ROOT
from paper.build_paper import execute_training

LABEL = "Fresh training data — different vendor vintage."
SYNTHETIC_LABEL = "Synthetic fixture"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def stage_inputs(inputs, work, sources):
    if [s["file"] for s in sources] != list(FILES):
        raise ValueError("Unexpected source list")
    # The original notebook puts request details in build/run.json and
    # the byte hash and retrieval time alongside the CSV.
    manifest = inputs / "build/run.json"
    records = {}
    if manifest.is_file():
        entries = json.loads(manifest.read_text("utf8"))["sources"]
        records = {entry["file"]: entry for entry in entries}
        if len(entries) != len(FILES) or set(records) != set(FILES):
            raise ValueError("Invalid training snapshot manifest")
    for source in sources:
        name = source["file"]
        path = work / name
        path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(inputs / name, path)
        sidecar = path.with_suffix(".receipt.json")
        shutil.copyfile((inputs / name).with_suffix(".receipt.json"), sidecar)
        receipt = json.loads(sidecar.read_text("utf8"))
        if records:
            provenance = records[name]
            if any(receipt.get(k) != provenance[k] for k in ("sha256", "retrieved_utc")):
                raise ValueError(f"Snapshot manifest disagrees with receipt: {name}")
            if any(receipt[k] != provenance[k] for k in receipt.keys() & provenance.keys()):
                raise ValueError(f"Conflicting receipt information: {name}")
            receipt = {**provenance, **receipt}
            sidecar.write_text(json.dumps(receipt, indent=2), encoding="utf8")
        for key in ("symbols", "request_start", "end_exclusive", "source", "fields"):
            if receipt.get(key) != source[key]:
                raise ValueError(f"Unexpected receipt {key}: {name}")
        if digest(path) != receipt["sha256"]:
            raise ValueError(f"Receipt hash mismatch: {name}")
        if datetime.fromisoformat(receipt["retrieved_utc"]).utcoffset() != timedelta(0):
            raise ValueError(f"UTC retrieval time required: {name}")
        data = pd.read_csv(path, index_col="Date")
        if list(data.columns) != source["symbols"]:
            raise ValueError(f"Unexpected symbols: {name}")
        dates = pd.to_datetime(data.index, format="%Y-%m-%d")
        start = pd.Timestamp(source["request_start"])
        end = pd.Timestamp(source["end_exclusive"])
        if (dates.empty or dates.hasnans or not dates.is_unique or
                not dates.is_monotonic_increasing or dates.min() < start or
                dates.max() >= end or end > pd.Timestamp("2022-01-01")):
            raise ValueError(f"Invalid training dates: {name}")


def run(work, ref):
    out = work / "exports"
    out.mkdir()
    with patch.dict(os.environ, QUANTCU_MODE="offline", QUANTCU_EXPORT=str(out),
                    MPLCONFIGDIR=str(work / "mpl"), IPYTHONDIR=str(work / "ipython"),
                    JUPYTER_RUNTIME_DIR=str(work / "runtime")):
        actual = execute_training(work, out, fresh=True)
    if actual["metrics"].keys() != ref["metrics"].keys():
        raise ValueError("Training metric schema changed")
    for expected, observed in zip(ref["sources"], actual["sources"], strict=True):
        for key in ("file", "source", "fields", "request_start", "end_exclusive"):
            if expected[key] != observed[key]:
                raise ValueError(f"Source mismatch: {key}")
        if expected["symbols"] != observed["symbols"]:
            raise ValueError("Source symbol mismatch")
        if digest(work / observed["file"]) != observed["sha256"]:
            raise ValueError("Input changed during execution")
    return actual


def conclusions(tables):
    def read(key):
        return pd.read_csv(tables / (key + ".csv"), index_col=0)

    scores = read("T06")
    candidates = scores.loc["C1":"C6"]
    eligible = candidates[candidates.Breaches == 0]
    sharpe = scores["Net Sharpe"]
    peaks = read("F06").Original
    summary = {
        "Original six by net Sharpe": candidates["Net Sharpe"].nlargest(6).index.tolist(),
        "Eligible leader (zero annual breaches)": eligible["Net Sharpe"].idxmax() if len(eligible) else "None",
        "Original six at 20 bp": candidates["20bp Sharpe"].nlargest(6).index.tolist(),
        "All portfolios including available benchmarks": sharpe.sort_values(ascending=False).index.tolist(),
        "Capped sensitivity ranking": read("cap25")["Net Sharpe"].nlargest(6).index.tolist(),
        "C3 beats EW": sharpe.C3 > sharpe.EW,
        "C3 beats SPY": sharpe.C3 > sharpe.SPY,
        "C3 beats 60/40": sharpe.C3 > sharpe["60/40"],
        "C3 turnover below C2": scores.loc["C3","TO/yr"] < scores.loc["C2","TO/yr"],
        "C3 annual loss breaches": scores.loc["C3","Breaches"],
        "C3 drawdown signal": read("A08_monitor").loc["C3","Signal"],
        "C3 target exceeds 25% (months)": int((peaks > 25.000001).sum()),
        "Capped C3 Sharpe exceeds C3": read("cap25").loc["C3","Net Sharpe"] > sharpe.C3,
    }
    for period, group in read("A06_periods").groupby(level=0):
        summary[f"{period} by net Sharpe"] = list(group.sort_values("Net Sharpe", ascending=False).Portfolio)
    for row in read("F05").reset_index().to_dict("records"):
        direction = "positive" if row["Gap"] > 0 else "negative" if row["Gap"] < 0 else "zero"
        summary[f'{row["Metric"]} {row["Pair"]}'] = (
            f'{direction}, Holm p < 0.05 = {row["Holm p"] < .05}')
    for key, row in read("A14_intervals").iterrows():
        summary[f"Capped C3 minus {key}, interval"] = (
            "above zero" if row.Low > 0 else "below zero" if row.High < 0 else "includes zero")
    return summary


def export_frame(path):
    # The legacy paired exhibit has a two-level index and only one index header.
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.reader(stream)
        header = next(reader)
        if path.stem == "A06_paired" and header[0] == "Contrast":
            header.insert(0, "Period")
        return pd.DataFrame(reader, columns=header)


def comparison(tables, paper, ref, actual):
    frozen = ROOT / "paper" / "tables"
    before, after = conclusions(frozen), conclusions(tables)
    lines = [f"# {LABEL}", "", "## Training conclusions", "",
             "Rankings are descriptive. Original C3 remains fixed.", "",
             "| Claim | Frozen | Fresh | Changed |", "|---|---|---|---|"]
    if actual["synthetic"]:
        lines.insert(1, f"**{SYNTHETIC_LABEL}**")
    for key, old in before.items():
        new = after[key]
        changed = "yes" if old != new else "no"
        if isinstance(old, list):
            old, new = " > ".join(old), " > ".join(new)
        lines.append(f"| {key} | {old} | {new} | {changed} |")

    # Match by identifying columns, including tables with repeated portfolio names.
    keys = {"A06_paired": 2, "A04_drift": 2, "A06_periods": 2, "F05": 2, "cap_exit": 3, "A15_exit": 3}
    changes = []
    lines.extend(["", "## Numerical examples from the Thai text", "",
                  "| Line | Claim | Frozen | Fresh |", "|---|---|---|---|"])
    for row in export_frame(tables / "prose.csv").itertuples():
        lines.append(f"| {row.Line} | {row.Claim} | {row.Frozen} | {row.Fresh} |")
    for path in sorted(frozen.glob("*.csv")):
        if path.stem in {"T01", "T03", "F01", "F02"}:
            continue
        def indexed(file):
            frame = export_frame(file)
            return frame.set_index(list(frame.columns[:keys.get(path.stem, 1)]), verify_integrity=True)

        left, right = indexed(path).align(indexed(tables / path.name))
        diff = left.fillna("[absent]").compare(right.fillna("[absent]"), keep_shape=True)
        for col in left.columns:
            for idx, row in diff[col].dropna(how="all").iterrows():
                changes.append([path.stem, str(idx), col, row["self"], row["other"]])
    for key, value in ref["metrics"].items():
        if value != actual["metrics"][key]:
            changes.append(["training_reference", key, "metric", value, actual["metrics"][key]])
    pd.DataFrame(changes, columns=["Exhibit", "Row", "Field", "Frozen", "Fresh"]).to_csv(
        tables / "changes.csv", index=False)
    lines.extend(["", "## Manuscript review", "",
                  f"[{len(changes)} changed fields](tables/changes.csv) including rounding differences.",
                  "Check pp. 4–7 against T02, issuer_checks and F03, pp. 8–9 against T04–T05 and A04,",
                  "pp. 10–12 against T06, A05–A06 and F04–F05, pp. 13–15 against T07–T08,",
                  "F06, risk, cap25 and A07–A15. Check appendices against method_checks and trial_log.",
                  "Derived prose and rounded numbers need manual review. The following inventory lists",
                  "frozen numerical passages by manuscript line, including dates and assumptions."])
    manuscript = (ROOT / "paper/manuscript.md").read_text("utf-8-sig")
    for number, line in enumerate(manuscript.splitlines(), 1):
        values = re.findall(r"(?<![A-Za-z])[−+-]?\d[\d,]*(?:\.\d+)?(?:e[+-]?\d+)?%?", line)
        if values:
            lines.append(f"- L{number} • " + " / ".join(values))
    (paper / "comparison.md").write_text("\n".join(lines) + "\n", encoding="utf8")


def publish_local(work, result, ref, actual):
    from paper.render import figures

    tables = work / "exports"
    synthetic = any(json.loads((work / name).with_suffix(".receipt.json").read_text("utf8"))
                    .get("yfinance") == "synthetic" for name in FILES)
    actual["synthetic"] = synthetic
    paper = result / "paper"
    images = paper / "figures"
    images.mkdir(parents=True, exist_ok=True)
    for name in ("F01.csv", "F02.csv", "T01.csv", "T03.csv"):
        shutil.copyfile(ROOT / "paper/tables" / name, tables / name)
    comparison(tables, paper, ref, actual)
    figure_label = f"{SYNTHETIC_LABEL}\n{LABEL}" if synthetic else LABEL
    figures(tables, images, figure_label)

    def read(key):
        return pd.read_csv(tables / (key + ".csv"), index_col=0)

    scores = read("T06")
    rolling = read("F04")
    peaks = read("F06")
    gap = read("F05").query("Metric == 'Sharpe' and Pair == 'C3 - C2'").iloc[0]
    captions = {
        "F01": f"Net Sharpe after costs · C2 {scores.loc['C2','Net Sharpe']:.5f}, C3 {scores.loc['C3','Net Sharpe']:.5f}",
        "F02": f"{len(peaks)} holding months · {peaks.index[0]} to {peaks.index[-1]}",
        "F03": f"First C3 target · XLP {read('F03').loc['XLP','C3']:.2f}%",
        "F04": f"Highest trailing C3 volatility · {rolling.C3.max():.2f}% in {rolling.C3.idxmax()}",
        "F05": f"C3 minus C2 Sharpe · {gap.Gap:.5f}, 95% interval [{gap.Low:.5f}, {gap.High:.5f}]",
        "F08_train": "C3 target sector weights across the training period",
        "F06": f"C3 maximum sector weight · {peaks.Original.max():.2f}% in {peaks.Original.idxmax()}",
    }
    html = ['<!doctype html><meta charset="utf-8">', f"<title>{LABEL}</title>",
            "<style>body{font:17px system-ui;max-width:900px;margin:auto;padding:2rem}"
            "img{max-width:100%}figure{margin:2rem 0}a{color:#006455}</style>",
            f"<h1>{LABEL}</h1>", '<a href="comparison.md">Frozen comparison</a> · '
            '<a href="run.json">Run provenance</a>', scores.to_html()]
    if synthetic:
        html.insert(4, f"<p><strong>{SYNTHETIC_LABEL} for offline verification.</strong></p>")
    for key, caption in captions.items():
        html.append(f'<figure><img src="figures/{key}.png" alt="{caption}">'
                    f'<figcaption>{caption} · <a href="figures/{key}.pdf">PDF</a> · '
                    f'<a href="figures/{key}.svg">SVG</a></figcaption></figure>')
    (paper / "tables").mkdir()
    for path in sorted(tables.glob("*.csv")):
        frame = export_frame(path)
        frame["Vintage"] = LABEL
        if synthetic:
            frame["Data source"] = SYNTHETIC_LABEL
        frame.to_csv(paper / "tables" / path.name, index=False, encoding="utf-8-sig")
        html.append(f'<p><a href="tables/{path.name}">{path.stem}</a></p>')
    (paper / "index.html").write_text("\n".join(html), encoding="utf8")
    shutil.move(work / "data", result / "data")
    actual["vintage"] = LABEL
    actual["artifacts"] = {p.relative_to(result).as_posix(): digest(p)
                           for p in result.rglob("*") if p.is_file()}
    (paper / "run.json").write_text(json.dumps(actual, ensure_ascii=False, indent=2), encoding="utf8")


def build(inputs):
    inputs = inputs.resolve()
    if inputs == ROOT:
        raise ValueError("Supply a separate snapshot directory")
    if not __debug__ or os.getenv("PYTHONOPTIMIZE"):
        raise RuntimeError("Enable assertions")
    ref = json.loads((ROOT / "training_reference.json").read_text("utf8"))
    base = ROOT / "fresh"
    base.mkdir(exist_ok=True)
    if base.resolve() != base:
        raise ValueError("Fresh output directory cannot be redirected")
    with tempfile.TemporaryDirectory(dir=base) as tmp:
        work = Path(tmp)
        stage_inputs(inputs, work, ref["sources"])
        actual = run(work, ref)
        with patch.dict(os.environ, MPLCONFIGDIR=str(work / "mpl"), SOURCE_DATE_EPOCH="0"):
            publish_local(work, work / "result", ref, actual)
        destination = base / ("run-" + work.name)
        (work / "result").rename(destination)
    return destination


if __name__ == "__main__":
    if sys.platform == "win32":
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--inputs", type=Path, required=True, help="Snapshot root containing data/")
    print(build(parser.parse_args().inputs) / "paper/index.html")
