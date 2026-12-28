# QuantCU · Training exhibits and handoff

Open index.html locally. The 14 sections follow the original plan IDs for pages 2–15. Thai captions accompany English technical figure labels. These are working exhibits. Write interpretation in manuscript.md and keep it separate from regenerated files.

## Offline build

From sector-allocation in the pinned Python environment run

    python -B paper/build_paper.py

Uses only the three fingerprinted training inputs required by run_training.py. No download mode. A temporary notebook cell runs export.py. The builder checks all reference metrics before copying the CSVs to build/ and rendering the paper gallery. The source notebook and frozen runner stay unchanged. For a layout-only refresh after a verified build run python -B paper/render.py. This shortcut assumes unchanged build files. Edit render.py for captions or styles. The manifest lists current output hashes. PDF timestamps can change between renders.

- figures/ contains F01–F06 and F08_train in vector PDF and SVG plus 320 dpi PNG. Prefer PDF for print and SVG for editing.
- tables/ holds UTF-8 CSVs. T01, T03, F01 and F02 describe the design. Other exhibits draw on the training replay. T08 combines fixed policy with estimated warning thresholds. F03 uses the short initial snapshot. F08_train contains rolling target weights only. Tiny differences between initial and rolling data vintages are possible.
- A04_drift gives orders in percentage points. A06_annual and A06_gross are percentages. A06_te reports annualized tracking error in percentage points from 144 monthly net C3 returns minus each available benchmark (sample standard deviation times √12 times 100). A07_grid uses common transaction costs in bp. A07_fixed holds the stronger available comparator at 10 bp. The T07 crossover algorithm reports the first crossing on a 0–500 bp search, or a status when behind at zero or still ahead. A08_monitor counts overlapping warnings.
- Training comparisons include SPY 100%. The real evaluation is pending. Original C3 is the only candidate. Capped variants and exit rules remain diagnostics. Read METHODOLOGY.md and HISTORICAL_AUDIT.md before drafting. Training ends December 2021. Keep the holdout sealed. The repository root contains the synthetic rehearsal and the sealed evaluation entry point.

## Scope

The included manuscript is a training draft. Word layout tools, local design files and the final submission PDF are outside this source candidate. A09_covid.csv covers the February and March 2020 training window.
