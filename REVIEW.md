# How to audit the training study

The exhibit numbers below follow the Thai rehearsal. Its synthetic Figures 6–8 and Tables 8–11 are layout examples. B3 is 100% SPY. For the sealed held-out evaluation, [Methodology amendment v2](METHODOLOGY_AMENDMENT_V2.md) adopts **capped C3 (25%)** and the **`^IRX` USD cash reserve proxy (1 exit leg)**, while the frozen training exhibits below preserve the original uncapped baseline. The reference comparison covers January 2010 through December 2021.

## A revision 05 evidence map

Cap means C3* with a 25% target ceiling. C3 without the star is the original uncapped comparison. Use the generated tables from the current run. The gallery uses historical file numbers. The table below follows the PDF. The supplemental script compares 21 fields with a05_reference.json, a regression baseline taken from the frozen A05 reconstruction. That check is separate from the historical 135 metrics. Original reported values are rounded.

| Course task | Where to check | Limitation |
|---|---|---|
| 1. Question and thesis | Body pp. 1–2, figure F01, A05_summary Gap and interval vs 60/40 | Economic explanation and counterparties require judgment. A positive gap alone does not establish superiority. |
| 2. Data and dates | T02, run.json, issuer_checks, A09_covid | ETF adjusted closes and unadjusted ^IRX. Original download timestamps are unavailable. |
| 3. Walk-forward timing | Notebook rolling_targets, replay_shift and A05 timing, cap25_forecast last_fit | The 60-month fit ends at m−2. +1M and +2M are diagnostics. The real test remains sealed. |
| 4. Configurations | trial_log, T06, cap25, A05_fees and A05_blocks | Six original strategies, six capped variants, three benchmarks. No reselection from new data. |
| 5. Methods | Sample covariance and ERC notebook cells, method_checks and window_errors | Numerical agreement cannot prove student authorship. See AI disclosure in Appendix ฉ. |
| 6. Credibility | T05, A05_summary, A05_dsr row C3_cap25 column Twelve, A14_intervals | A05 compares shared fees and a comparator fixed at 10 bp. The basic paired interval uses seed 2032. |
| 7. Risk | risk, T08, cap25_forecast_summary, A05_annual, A05_attribution, A15_exit | Compare weights with risk contributions at inception and trough. Real limit breaches and stop outcomes are pending. |

## Archive rehearsal

In a new checkout run the following with the environment Python. The first command creates a fabricated example once. Retain the printed manifest digest separately before rebuilding.

~~~sh
python -B archive_rehearsal.py --synthetic
python -c "import hashlib,pathlib; print(hashlib.sha256(pathlib.Path('build/synthetic-archive-1/scoring/report/manifest.json').read_bytes()).hexdigest())"
python -B rebuild_report.py build/synthetic-archive-1/scoring/report REPLACE_WITH_DIGEST build/rebuilt
~~~

The third command checks the complete manifest and renders six CSVs and three figure sets from saved numerical outputs without fitting, scoring or market access. A checksum supplied by the same untrusted archive cannot authenticate it. For actual review, retain the trusted digest independently at evaluation time. This candidate rejects non-synthetic archives. Sharing permissions and course acceptance of report-only verification remain open.

## Original uncapped results

Open [Table 5](paper/tables/T06.csv) and find C3 in the Net Sharpe column. The annualized result after 10 bps is 1.09112 versus 0.96009 for EW, 1.19796 for 60/40 and 1.05058 for SPY. [Table 6](paper/tables/T07.csv) repeats this in SR 10. The 205.57 bp crossing against EW varies both fees. With [the best baseline fixed at 10 bps](paper/tables/A07_fixed.csv), C3 already trails 60/40 at zero cost.

## Follow a figure

Open the PNG links on GitHub or download the repository and open [the gallery](paper/index.html) locally. In the project environment, run section 16 of [QuantCU_Theme_A.ipynb](QuantCU_Theme_A.ipynb) from the repository root. It checks nine exported inputs against the [manifest](paper/manifest.sha256), compares Sharpe columns, checks monthly weights and recreates seven figures in temporary storage.

| Thai paper | CSV | Interpretation |
|---|---|---|
| [1](paper/figures/F01.png) | [F01](paper/tables/F01.csv) | Proposed mechanism |
| [2](paper/figures/F02.png) | [F02](paper/tables/F02.csv) | Estimation and trade calendar |
| [3](paper/figures/F04.png) | [F04](paper/tables/F04.csv) | Rolling 12-month risk and correlations |
| [4](paper/figures/F05.png) | [F05](paper/tables/F05.csv) | Paired differences and Holm adjustment |
| [5](paper/figures/F06.png) | [F06](paper/tables/F06.csv) | Maximum sector weight and cap sensitivity |
| [ค1](paper/figures/F08_train.png) | [F08_train](paper/tables/F08_train.csv) | C3 target weights in percent |
| [จ1](paper/figures/F03.png) | [F03](paper/tables/F03.csv) | First C1–C3 allocation |

For full reconstruction follow the [README](README.md). [QuantCU_Theme_A.ipynb](QuantCU_Theme_A.ipynb) calculates the training results. [export.py](paper/export.py) writes numerical tables. [render.py](paper/render.py) supplies the two design diagrams and plots. [build_paper.py](paper/build_paper.py) coordinates frozen replay. Exact reproduction requires three original input files matching [training_reference.json](training_reference.json). A fresh vintage uses [fresh_paper.py](fresh_paper.py) and its separate output labels. The original retrieval time is unknown. See [the historical audit](HISTORICAL_AUDIT.md) for dates, checks and limitations.

## Reproduce the risk exhibits

For A revision 05, start at the repository root with the three verified inputs listed in [the reference manifest](training_reference.json). Run `python -B run_training.py` without the download flag. The following paths are generated locally. They are separate from the seven gallery figures.

| Printed exhibit | Reproduction path | Check |
|---|---|---|
| Table 7 and Appendix ช | Section 17 of [the master notebook](QuantCU_Theme_A.ipynb) uses the current net8 returns directly. | Original uncapped C3 at 10 bps. The 60 EW months in 2010–2014 fix the warning levels before monitoring begins. |
| Table 7ก | Inspect `build/cap25_forecast_summary.csv` and its monthly detail in `build/cap25_forecast.csv` from [QuantCU_Theme_A.ipynb](QuantCU_Theme_A.ipynb). | C3 capped at 25%. Over 144 months the RMS monthly forecast is 3.29%, realized SD is 3.25%, and 5 losses exceed model VaR. |

For Appendix ช, sort EW losses in ascending order. VaR is observation 57 of 60 (5.1168%) and ES is the mean of the three largest losses (7.0254%). From January 2015 through December 2021, four months exceed VaR, including three above ES. The separate 20% month-end drawdown rule uses a continuous peak from inception and never triggers in this monitoring period. Table 7ก uses rolling forecasts through month m−2. Its five exceedances concern a different portfolio, risk measure and sample.

## Source register

[UTF-8 BibTeX bibliography](references.bib) · Six DOI articles, one correction, six historical filings, the course brief and the training data record.

The Trust describes the intended changes in its [2016 XLF and XLRE supplement](https://www.sec.gov/Archives/edgar/data/1064641/000119312516719418/R2.htm) and [2018 communication services supplement, item 2](https://www.sec.gov/Archives/edgar/data/1064641/000119312518196887/d578872d497.htm). The [correction to Jagannathan and Ma](https://afajof.org/wp-content/uploads/Risk-reduction-Jagannathan-erratum.pdf) addresses the proof when upper bounds also apply. The original lower-bound argument covers the long-only comparison. The 25% sensitivity is an empirical design choice.

| Method or claim | Primary article and scope |
|---|---|
| Covariance shrinkage | [Ledoit & Wolf (2004)](https://doi.org/10.3905/jpm.2004.110). Their tracking error and information ratio findings motivate testing our own net Sharpe. |
| Long-only constraints | [Jagannathan & Ma (2003)](https://doi.org/10.1111/1540-6261.00580). Constraints can mitigate estimation error. |
| Equal risk contribution | [Maillard, Roncalli & Teïletche (2010)](https://doi.org/10.3905/jpm.2010.36.4.060). Equal contributions depend on the estimated covariance. |
| Robustness | [Poddig & Unger (2012)](https://doi.org/10.1007/s11408-012-0190-5). Their ERC weights were relatively robust, while Markowitz approaches performed better on their risk–return comparison. |
| Selection bias | [Bailey & López de Prado (2014)](https://doi.org/10.3905/jpm.2014.40.5.094). Compare the [DSR variants](paper/tables/A05_dsr.csv) with the [trial log](paper/tables/trial_log.csv). |
| Paired Sharpe inference | [Ledoit & Wolf (2008)](https://doi.org/10.1016/j.jempfin.2008.03.002). The project uses its own paired block bootstrap and multiplicity settings. |

The [March 2004 Trust filing](https://www.sec.gov/Archives/edgar/data/1064641/000095013504002995/b50474stnvcsr.txt) lists the historical cohort. For issuer checks, locate the one-year market-value column for [XLF, FY2016, p. 16](https://www.sec.gov/Archives/edgar/data/1064641/000119312516786454/d235287dncsr.htm) and [XLU, FY2018, p. 31](https://www.sec.gov/Archives/edgar/data/1064641/000119312518342039/d623019dncsr.htm). The [2019 Barclays pricing supplement](https://www.sec.gov/Archives/edgar/data/312070/000095010319007691/dp108145_424b2-2333wfps.htm) provides a retrospective description of the 2016 and 2018 index changes. Search for “was reconstituted”.
