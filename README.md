# US sector allocation | QuantCU Theme A

[Master notebook](QuantCU_Theme_A.ipynb) · [Review guide](REVIEW.md) · [Bibliography](references.bib)

> **Pre-release candidate for offline review.** Solo work is permitted. AI-use rules and evaluation details remain open. The real holdout is sealed. This repository includes the training gallery and mock tests. The final Thai report, private vendor inputs and all rehearsal outputs are excluded.

I am the sole student researcher. I chose to study nine US sector ETFs and set a 25% target weight limit per sector before testing. I used AI tools to make the experiments easier to reproduce and the results easier to check.

Codex helped design the comparisons, wrote substantial parts of the portfolio and backtesting code (including sample covariance and Equal Risk Contribution, or ERC), ran and analyzed training experiments, and helped prepare tests, figures, tables and the Thai draft. Antigravity reviewed the methods, code, calculations and sources, and helped revise the solver and manuscript. I take responsibility for the research decisions and the work I submit. [Contribution details in Thai](PROJECT-QA-TH.md)

For a quick review without vendor files, run only section 16 from the repository root. For full replay use the three frozen inputs and the commands below. Section 17 calculates Appendix ช directly from the current run. The executed copy is in `build/executed.ipynb`. Fresh and paper builds skip the reference-only exhibits to keep vintages separate.

Open [the gallery](paper/index.html) locally after extraction. For the complete offline test suite, install the locked environment below and run `python -B -m unittest discover -v`. No market data is required for the suite.

[Methodology freeze v1](METHODOLOGY.md) records original uncapped C3 as the historical baseline from training. [Methodology amendment v2](METHODOLOGY_AMENDMENT_V2.md) (26 December 2026 UTC, pre-holdout) adopts **capped C3 (25% per-ETF target ceiling)** and the **`^IRX` USD cash reserve proxy (1 exit leg)** for the sealed evaluation.

[Historical and clean-run audit](HISTORICAL_AUDIT.md) documents the issuer checks, the two flagged differences and the post-freeze verification. The original freeze file remains unchanged.

Training-only research notebook. Nine sector ETFs, six original configurations, three benchmarks (EW, 60/40 and 100% SPY) and one exploratory 25% sector ceiling. January 2010 through December 2021 gives 144 scoring months. The reference record covers this training study only.

v9.0 combines the three v8.3 notebooks. Original design cell indices 0–105 are preserved. The historical freeze and audit records reference the original 01_design.ipynb and predate this master notebook. The training reference and input hashes are unchanged. Interactive downloads now require explicit download mode.

The three historical vendor inputs stay outside the archive. The authorized grader replay procedure is pending organizer clarification.

## v9.1.1 · Reproduce A revision 05

Use the [master notebook](QuantCU_Theme_A.ipynb) for the research and [review guide](REVIEW.md) for the seven course tasks. A05 is a training rehearsal. Appendix ฉ identifies v9.0 as the original research snapshot. This v9.1.1 package reproduces the training analysis and adds the grader workflow and Colab compatibility fixes. Its test-period examples are synthetic. These commands do not acquire or score the holdout.

Start in the extracted repository root with **Python 3.12**. Allow a few minutes per run. On Windows use a short path. Use a new environment even if Jupyter is already installed.

**Windows PowerShell**

~~~powershell
py -3.12 -m venv .venv-clean
$p = ".\.venv-clean\Scripts\python.exe"
& $p -m pip install -r requirements-win312.lock
& $p -m pip check
& $p -B -m unittest discover -v
& $p -B reproduce.py --fresh
~~~

If py cannot find 3.12, use the absolute path to python.exe preceded by & for the first line. For every later Python command in this README, use the environment executable (& $p in PowerShell).

**Linux**

~~~sh
python3.12 -m venv .venv-clean
p=.venv-clean/bin/python
"$p" -m pip install -r requirements.txt
"$p" -m pip check
"$p" -B -m unittest discover -v
"$p" -B reproduce.py --fresh
~~~

**Colab** — use a new CPU runtime with the source ZIP only. Do not upload original vendor inputs. In a new cell run the following after checking the ZIP is your trusted source copy. The project runs in a separate Python 3.12 environment. Each notebook launcher sets up a temporary IPython profile so the child kernel can start without Google-specific extensions.

~~~python
from google.colab import files
from pathlib import Path
import zipfile, tempfile, subprocess, sys, os
z, = files.upload()
work = Path(tempfile.mkdtemp())
with zipfile.ZipFile(z) as f:
    f.extractall(work)
root, = work.rglob("reproduce.py")
root = root.parent
subprocess.run([sys.executable,"-m","pip","install","uv"],check=True)
env = os.environ.copy()
env.pop("PYTHONPATH", None)
env.pop("JUPYTER_PATH", None)
env["OPENBLAS_NUM_THREADS"] = "1"
env["JUPYTER_NO_CONFIG"] = "1"
for key in ("IPYTHONDIR", "JUPYTER_CONFIG_DIR", "JUPYTER_DATA_DIR", "JUPYTER_RUNTIME_DIR"):
    env[key] = str(work / key)
def run(*args):
    subprocess.run(args, cwd=root, env=env, check=True)
run("uv","venv","--python","3.12",".venv-clean")
p = str(root/".venv-clean/bin/python")
run("uv","pip","install","--python",p,"-r","requirements.txt")
run("uv","pip","check","--python",p)
run(p,"-B","-m","unittest","discover","-v")
run(p,"-B","reproduce.py","--fresh")
~~~

**Read the results.** Each command prints its unique workspace under build/replay-*. Only a completed verified.json records a successful run. It reports input hashes, retrieval times, the 135 differences and whether the leading comparator or sign of the capped advantage changed. comparison.csv compares 21 additional A05 values. Fresh runs report differences even when small. Look in fresh/run-*/paper/index.html and comparison.md for the gallery and detailed changes. The appendix forecast and A05_* tables are under paper/tables in the fresh run. Two design diagrams use static content. The Thai manuscript is editorial, not auto-generated from fresh numbers.

- **New training download** uses reproduce.py --fresh in empty staging. It downloads three bounded series via yfinance, then validates receipts and rebuilds offline. The latest permitted observation is 2021-12-31. If access fails, retain the error. A synthetic fixture is never a replacement for market data.
- **Repeat a permitted fresh snapshot** using reproduce.py --snapshot PATH_TO_RUN where the directory contains data/ and complete sidecar receipts. Use this to isolate platform differences from changes in prices.
- **Exact frozen replay** uses reproduce.py --frozen --inputs PATH_TO_ROOT where the root contains the three original data/ paths below. Omit --inputs if they are in this checkout. This is offline. The files are excluded from Git, and their original download dates are unknown. Only matching SHA-256 inputs are accepted. The command checks 135 original metrics, regenerates all 35 gallery tables in a disposable copy and compares the capped outputs between two notebook passes. See build/replay-*/build/A05_*.csv and the printed gallery. Never substitute revised data to satisfy a frozen test.
- **Archive rehearsal** uses [the offline instructions](REVIEW.md#archive-rehearsal). No real scoring is enabled.

## Benchmark decision

The student selected 100% SPY before evaluating its standalone results. A single USD equity fund gives the pension investor a simple alternative. It shares equity exposure with 60/40. Use C3 vs C2 for the effect of shrinkage. We reuse the SPY adjusted closes without adding dividends again. A 100% weight cannot drift, so only initial funding trades. No terminal sale is assumed. The original 135 checks exclude the new benchmark. SPY is checked separately. Historical freeze and audit records predate this amendment.

## Offline verification with this handoff

Use the configured Python 3.12 environment from the repository root. The ZIP contains all exhibits and the reference manifest. It omits the three vendor CSVs. Exact replay is unavailable until you restore the original bytes. Run both test modules with

```sh
python -B -m unittest -v test_replay test_fresh
```

The tests create deterministic synthetic ETF prices and Treasury quotes on the training calendar. They run the notebook and fresh gallery in temporary directories, check receipt, date and symbol failures, and verify that alternate bytes fail the frozen checks. Synthetic results are disposable engineering checks.

## Exact cached replay

Restore all three originals to their paths below. Run

```sh
python -B run_training.py
python -B paper/build_paper.py
```

Both commands check the reference SHA-256 hashes before and after execution and compare 135 metrics at absolute tolerance 1e-7. Missing or mismatched inputs stop execution. The runner writes to `build/`. The paper command regenerates `paper/index.html`, figures and tables using its own notebook run. The Thai text stays in `paper/manuscript.md`.

## Fresh training paper from a separate snapshot

Use a separate directory such as `../fresh-inputs/`. Place the three new CSVs under its `data/` tree with the same relative paths as below. Include each matching `.receipt.json` beside the CSV (replace the `.csv` suffix). A snapshot produced by the existing training runner in a separate checkout also needs its matching `build/run.json` for the request metadata. The legacy `run_training.py --download` uses its checkout's cache. Keep that command away from the frozen checkout.

For a standalone snapshot, each receipt must provide `sha256`, `retrieved_utc` (ISO 8601 with UTC offset), `source`, `fields`, `symbols`, `request_start` and `end_exclusive`. Use the recorded request details. The last five fields must match the corresponding training_reference.json entry. The CSV header is Date followed by the listed symbols in order. Each source has its own inclusive start and exclusive end. January 1, 2022 is valid only as an exclusive end. The first-window source ends exclusively on December 1, 2009.

```sh
python -B fresh_paper.py --inputs ../fresh-inputs
```

This command runs offline. It copies and validates the snapshot, runs the same notebook in isolation and prints the completed gallery path. Each success creates a unique `fresh/run-…/` directory. To repeat a run, pass that directory as `--inputs`. Failed builds discard the staging directory.

- `data/` contains the snapshot and receipts for repeat runs.
- `paper/index.html` shows the new scores and seven figures with captions. The PNG, SVG and PDF files are in `paper/figures/`.
- `paper/run.json` records input provenance, runtime versions, metrics and artifact hashes relative to the run directory.
- `paper/comparison.md` compares rankings, annual breaches and statistical conclusions with the bundled exhibits. `paper/tables/changes.csv` lists changed cells and metrics, including precision differences. `prose.csv` compares selected worked examples by manuscript line. Review derived statements manually before revising Thai text.
- Fresh results carry “Fresh training data — different vendor vintage.” CSVs include a Vintage column. Synthetic runs also mark each CSV in a Data source column and label every figure, the gallery and the comparison report “Synthetic fixture”. The ranking is descriptive and C3 stays fixed.

## Synthetic evaluation rehearsal

```sh
python -B evaluation_runner.py --synthetic
python -B -m unittest -v test_evaluation test_replay
```

The runner generates a deterministic fixture and writes labeled CSVs and status.json to a new directory under build/. It exercises the draft 48-month calendar, **capped C3 (25% per-ETF target ceiling)**, equal weight, 60/40, SPY, trading costs, the delayed `^IRX` USD cash reserve rule (1 exit leg), and risk reporting. The headline compares capped C3 with the highest unrounded net Sharpe of all three. Synthetic results are for rehearsal only.

The default entry point and --real return a sealed status before loading any inputs. Real evaluation still requires the signed decisions and the controlled acquisition and attempt ledger specified in [the draft protocol](EVALUATION_PROTOCOL.md). Synthetic files are rehearsal artifacts for checking the reporting pipeline.

## Single-attempt acquisition rehearsal

```sh
python -B evaluation_acquisition.py --synthetic
python -B -m unittest -v test_evaluation_acquisition test_evaluation test_replay
```

The command uses the persistent slot build/synthetic-acquisition/attempt/. It validates the rehearsal approval and digest against the current code, frozen reference and bounded request. It claims the slot before calling the fixture provider. Keep that directory as the rehearsal record. A second invocation returns a refusal, including when the first call failed or left an incomplete claim. The tests use independent temporary ledgers.

The attempt contains the approval, UTC attempt record, response CSVs with a provenance receipt, and an outcome record. Successful runs include labeled evaluation tables. Failed validation retains any archived response for inspection and consumes the attempt. An incomplete ledger without an outcome requires review.

The approval and source used here are fabricated. The separate provider remains locked pending signed decisions. See [the evaluation protocol](EVALUATION_PROTOCOL.md).

## Data provenance

Daily Yahoo Finance via yfinance with auto_adjust disabled. Use ETF Adj Close once for distributions and splits. Use the unadjusted ^IRX Close as a discount quote. No raw prices, timezone cache, credentials or virtual environment belong in Git.

| Input relative to data/ | Inclusive dates | Reference rows | Use |
|---|---|---:|---|
| first_window/adjusted_200411_200911.csv | 2004-11-01 to 2009-11-30 | 1,280 | First allocation example |
| training/daily_200411_202112.csv | 2004-11-01 to 2021-12-31 | 4,323 | Nine sector funds and ^IRX |
| training/spy_agg_200912_202112.csv | 2009-12-01 to 2021-12-31 | 3,043 | SPY/AGG benchmark |

Yahoo end dates are exclusive. New CSVs get UTC retrieval receipts. Original download timestamps are unknown. Each reference file's symbols, request bounds, missing counts, digest and the analysis package versions are in training_reference.json. The exchange_calendars XNYS sessions matched the previous NYSE calendar on all 4,323 dates. The notebook also supports the original local .venv/calendar fallback.

Select the final trading session of each month. Never fill ETF prices. For holding month m, fit 60 simple returns through m-2, trade at the m-1 close, and use a Treasury quote strictly before the trade (at most seven calendar days old). Two-way trading costs include initial funding. Check the overlapping first-window returns and largest absolute monthly moves. Vendor adjustments, changes to sector definitions, the history of the original cohort and overlap between SPY and 60/40 limit interpretation. File hashes alone cannot establish point-in-time availability.

## Review the results

The runner leaves the source notebook alone. The ignored build/ directory contains

- executed.ipynb with plots, assumptions, equations and diagnostic outputs.
- run.json with input fingerprints, package versions and risk and performance regression values.
- method_checks.csv and window_errors.csv for numerical validation across every rebalance.
- issuer_checks.csv for 11 fiscal-year return comparisons with the Trust's market-value figures.
- original.csv, cap25.csv, trial_log.csv and benchmark_sharpe.csv for comparisons.
- risk.csv, annual.csv, exit.csv and cap_exit.csv for risk policy review.
- monthly_net.csv and cap_monthly_net.csv for monthly net returns.

Annual and monthly series are decimal returns. Columns marked % use percent units. Sharpe is annualized. TO/yr is traded value divided by capital per year. [Methodology amendment v2](METHODOLOGY_AMENDMENT_V2.md) records the student's pre-holdout selection of the 25% target ceiling and the `^IRX` USD cash reserve proxy (1 exit leg); organizer confirmation remains pending.

In VS Code open QuantCU_Theme_A.ipynb with the Python and Jupyter extensions and select the matching environment. For an offline iPad rehearsal export the executed notebook to HTML, print to PDF and check the saved copy in airplane mode. The older design PDF is an initial snapshot only.

## Locked provider and private review

Run the full offline suite with `python -B -m unittest discover`. Discovery includes the training replay guards, fresh and synthetic exhibits, evaluation, acquisition, provider and archive rehearsal tests. See [Final evaluation readiness](FINAL_READINESS.md) for the current release blockers. The provider tests fabricate chart JSON and use temporary ledgers. `python -B evaluation_acquisition.py --live` refuses in this release. No live probe has validated Yahoo access, instrument metadata, timezone or schema. This direct HTTPS adapter differs from training via yfinance. Confirm data rights and the metadata contract independently before any release. A chart envelope can contain incidental metadata outside the requested dates. Keep raw bodies private and exclude metadata from analysis.

[approval.template.json](approval.template.json) is an unsigned checklist. Leave the distributed copy disabled. A later reviewed release must first review the selected SPY baseline, revisit request coverage, freeze the candidate and refresh the template from live_provider.template(). The current contract includes only the existing eleven ETFs and ^IRX. A new symbol requires an amended contract and tests. Use a private signed evidence record for every decision, independent reviewer and operator, UTC signing time and reviewed source commit. Store only evidence references in private-evaluation/approval.json. Keep secrets out. Use two commits. First review and record the source commit with empty release pins. The approval references that source commit. After verifying the evidence, identities, Git revision and source bytes, a separate unlock commit changes only evaluation_release.py to pin the reviewed source commit and approval digest. The program compares the recorded commit to the pin. The custodian verifies the checkout and that the unlock commit changes only the pin file. Hash checks detect changes to the listed files. They cannot authenticate signatures or protect against someone rewriting local code. The historical audit uses LF-normalized hashes in its sha256_lf field. The approval template uses raw disk bytes. Line ending conversions change approval hashes and cause a refusal. Review and generate the approval using the exact checkout bytes intended for release. Frozen training inputs also require exact vendor CSV bytes.

Only the private acquisition path uses private-evaluation/attempt, outside disposable build outputs. The fixed local claim precedes HTTPS. One attempt allows one sequential GET per approved symbol, no redirects or retry. Receipts cover completed responses with an 8 MiB plus one byte archive limit. Interrupted reads can leave only a request record. Preserve the entire directory on failure or interruption and seek review. Never reset it or use another checkout. Use one controlled machine and an independent custody log since a local directory cannot enforce uniqueness across copies. Frozen training CSV hashes are checked before claiming. The evaluator validates ETF prices on scheduled month-end sessions. Daily observations between those sessions are archived and excluded from estimation and scoring. The strict overlap check can reject even small vendor revisions. If the overlap differs, the failed outcome records the largest absolute monthly return difference in basis points, its ETF and its month from the training overlap. There is no automatic tolerance adjustment. The headline requires a strictly positive Sharpe gap and zero C3 loss-limit breaches. Benchmark ties use equality of unrounded Sharpe values. Undefined tracking error is represented by JSON null. Successful acquisition ends at validated private inputs. Scoring and publication remain separately locked.

## Offline archive rehearsal

Run `python -B archive_rehearsal.py --synthetic` for a fabricated acquisition followed by an offline scoring pass. An optional `--exit-cost-legs 2` runs a separate fabricated stress with two traded legs at 10 bp each. The default is one leg. Each rehearsal has its own single-use directory under build/synthetic-archive-1 or build/synthetic-archive-2. Repeated attempts refuse. Run `python -B -m unittest test_archive_rehearsal` for isolated temporary runs.

The scorer verifies synthetic approval and outcome digests, validates the receipt and three CSV hashes, and checks dates, overlap and quotes before optimization. The exclusive scoring directory records the claim. Use results only with a completed scoring/outcome.json and matching manifest. A crash after the claim consumes the slot. T09 includes signed Max DD % for comparison with T06. Depth fields use positive loss magnitudes.

This exercise uses local fabricated approvals and an in-process outcome digest. The separate production_scoring.py adapter uses scoring-approval.template.json and a distinct SCORING_DIGEST pin. Its --score-approved-archive mode is sealed in this release. After an independently reviewed acquisition, the custodian binds the scoring approval to that outcome and attempt, the acquisition approval and the reviewed release. The scorer reads the verified archive offline and stages private T09–T12, T11 drift, F07–F09, result CSVs, status and a manifest beneath the attempt. See [the scoring handoff](FINAL_READINESS.md) for release and completion checks. Run only the offline tests for rehearsal. Mock reports exist solely in temporary test directories.


The provider archive verifier requires the release gate and an independently retained acquisition outcome digest. It checks the claim, approved request, per-symbol raw payloads and receipts, then rebuilds both CSVs and validates the training overlap. It returns only the attempt identifier. The offline tests exercise this path with mocked responses. Scoring requires its own authorization.

Synthetic archives include the hash of the complete acquisition claim. Older rehearsal archives without that binding are refused. An interrupted scoring run can leave a claim alone or a failure.json record. Treat any report lacking a matching completed outcome and manifest as incomplete.
