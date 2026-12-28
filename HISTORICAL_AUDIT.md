# Historical ETF and environment audit

19 December 2026 UTC | Training through December 2021 | Verification amendment v1.1

**Decision.** Retain the original series and original C3. Two issuer comparisons warrant disclosure. No strategy rules, ranking criteria, reference prices or evaluation permissions changed. [The amendment record](audit-v1.1.json) preserves the new notebook digest, fresh download metadata and comparison results alongside [the original freeze](freeze-v1.json). The original notebook hash is intentionally historical.

## Historical membership

The Select Sector SPDR Trust's [March 2004 report, section “Nine Select Sector SPDR Funds”](https://www.sec.gov/Archives/edgar/data/1064641/000095013504002995/b50474stnvcsr.txt) identifies all nine original tickers as exchange traded before the November 2004 warm-up. This supports selecting the full historical family. It does not verify the absence of survivorship bias across every possible fund universe.

The [2016 policy supplement](https://www.sec.gov/Archives/edgar/data/1064641/000119312516719418/R2.htm) and [September 2016 distribution account](https://www.sec.gov/Archives/edgar/data/831001/000095010316018467/dp70757_424b2-1705.htm) document a substantial shift of real estate exposure from XLF to XLRE. The [2018 index changes](https://www.sec.gov/Archives/edgar/data/312070/000095010319007691/dp108145_424b2-2333wfps.htm) affected technology and consumer discretionary exposure. The fixed cohort tracks funds as they evolved. Neither XLRE nor XLC is backfilled. A 60-month rolling fit can therefore span exposure changes, and the funds cease to cover every sector.

## Independent checkpoints

Notebook cells 97–99 (zero-based) compare fiscal years ending September 30. Each benchmark is the Trust's one-year **market-value** total return, read from the relevant fund performance summary, not the NAV or index column. Use the last available exchange close at both endpoints. A positive gap means the cached adjusted-close return was higher. Ten basis points is an investigative flag chosen after inspection, not an accuracy guarantee.

| Report | Coverage | Largest absolute gap | Flagged rows |
|---|---|---:|---|
| [FY2016](https://www.sec.gov/Archives/edgar/data/1064641/000119312516786454/d235287dncsr.htm) | XLF redistribution year | 37.20 bp | XLF 7.0480% vs 7.42% |
| [FY2018](https://www.sec.gov/Archives/edgar/data/1064641/000119312518342039/d623019dncsr.htm) | All nine, including XLK and XLY | 12.20 bp | XLU 2.7680% vs 2.89% |
| [FY2020](https://www.sec.gov/Archives/edgar/data/1064641/000119312520311479/d13580dncsr.htm) | XLE stress year | 5.59 bp | None |

Both flags persist with newly downloaded Yahoo data. The annual summaries alone do not reconcile the exact distribution reinvestment or pricing conventions. Do not substitute fiscal-year returns into monthly observations. The audit is a spot check, not a reconstruction of every constituent or corporate action.

### Direct filing verification

An AI-assisted review checked the arithmetic and full reports and recalculated the gaps directly from the first and last adjusted closes. Page numbers below refer to the printed report, excluding the filing cover. In each performance summary, read the one-year row under cumulative total return, moving from NAV to market value to sector index.

| Fund | Cached close dates | NAV | Market value | Sector index | Cache minus market |
|---|---|---:|---:|---:|---:|
| [XLF, FY2016, p. 16](https://www.sec.gov/Archives/edgar/data/1064641/000119312516786454/d235287dncsr.htm) | 2015-09-30 to 2016-09-30 | 7.36% | 7.42% | 7.44% | −37.1952 bp |
| [XLU, FY2018, p. 31](https://www.sec.gov/Archives/edgar/data/1064641/000119312518342039/d623019dncsr.htm) | 2017-09-29 to 2018-09-28 | 2.89% | 2.89% | 2.93% | −12.1986 bp |

Both the [2016 XLF summary, p. 16](https://www.sec.gov/Archives/edgar/data/1064641/000119312516786454/d235287dncsr.htm) and [2018 performance notes, p. 1](https://www.sec.gov/Archives/edgar/data/1064641/000119312518342039/d623019dncsr.htm) use the exchange bid–ask midpoint at NAV calculation time. They reinvest dividends and capital gains at NAV and exclude brokerage commissions. The cached comparison uses Yahoo adjusted closes before portfolio fees. Both XLU endpoints fall on the last Friday because September 30 was a weekend in each year.

The market-value column and both signed differences are confirmed. The records do not isolate how much of either gap comes from market-price conventions, distribution handling or another vendor difference. Keep the two flags and the original inputs. These figures compare data sources, not portfolio trading costs.

## Reproduction evidence

Windows, CPython 3.12.4. A clean virtual environment with system packages disabled resolved 66 packages from requirements.txt. Dependency checks passed. The installed versions are pinned in requirements-win312.lock. The launcher could not discover a registered Python installation, so setup used the installed interpreter directly. Isolated staging directories had no local calendar fallback. All four offline guard tests passed.

- **Cached replay.** All three original CSV hashes matched. All 135 values were within the runner's absolute tolerance of 1e-7. The maximum absolute numerical discrepancy was below 6e-13.
- **Empty-cache run.** The download command completed using only the bounded training requests. Three new hashes differed. Session dates, missing-value masks and Treasury quotes matched. Maximum absolute monthly ETF return differences were 0.0150 bp in the first window, 0.0171 bp in the rolling panel and 0.0117 bp for SPY/AGG. C3 remained first at 1.091121 versus 1.091120. All six passed the annual screen. No new vendor snapshot replaced the original.
- **Interpretation.** A new download verifies the pipeline. Exact reproduction depends on the original vintage. The default runner deliberately rejects any other fingerprints. Rerun with the download flag to inspect a different vintage without changing the reference.

See [README](README.md) for setup. The runner writes the individual comparisons to build/issuer_checks.csv.
