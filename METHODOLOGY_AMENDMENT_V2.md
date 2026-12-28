# Theme A | Methodology amendment v2

Recorded **26 December 2026 UTC** after inspecting training outcomes and **strictly before accessing any held-out observations**. This document records the student's pre-holdout amendment to [Methodology freeze v1](METHODOLOGY.md). The original `METHODOLOGY.md`, `freeze-v1.json`, `audit-v1.1.json`, `01_design.ipynb`, and `training_reference.json` remain unchanged as historical records. No held-out data were accessed and `evaluation_authorized` remains `false`.

## Summary of Active Evaluation Settings (v8)

| Setting | Active Value (v8) | Origin | Status |
|---|---|---|---|
| Candidate | **Capped C3 (25% per-ETF target ceiling, $0 \le w_i \le 0.25$)** | Student post-training amendment before holdout access | Locked in v8 solver & templates |
| Benchmarks | `EW` (1/9), `60/40` (`SPY`/`AGG`), **`SPY` 100%** (B3) | Original + student B3 selection (v7) | Locked in v8 solver & templates |
| Overlap policy | Inclusive **`0.02 bp`** (`0.000002` decimal) monthly ETF return tolerance | Student selection from training refreshes ([OVERLAP.md](OVERLAP.md)) | Locked in v8 solver & templates |
| Reserve & exit | **USD cash reserve proxy at `^IRX`**, **1 exit leg** (`10 bp` sale) | Student pre-holdout selection (2 legs = cost stress only) | Locked in v8 templates |
| Holdout & publish | **Sealed** (`evaluation_authorized = false`, empty release pins) | Safety gate | Pending organizer rulings & approvals |

---

## Amendment 1 — Capped C3 (25% Per-ETF Target Ceiling)

### Reason for Amending Freeze v1

Original uncapped `C3` exceeded `25%` in a single sector in **141 of 144** training rebalances (peak `77.20%` in `XLP` in November 2010; mean effective holdings $N_{\text{eff}} = 3.14$). The QuantCU Theme A brief (p. 3) warns against extreme sector concentration and recommends imposing weight caps where appropriate, without prescribing a specific numerical limit. The student adopts `25%` (`MAX_SECTOR_WEIGHT = 0.25`) before any holdout access — using the exact sensitivity already evaluated during training rather than searching for a new threshold — to require at least four funded sectors at each rebalance.

### Rule & Solver Optimality

- Add the per-sector target upper bound $0 \le w_i \le 0.25$ alongside full investment $\sum_{i=1}^9 w_i = 1$ in the monthly minimum-variance SLSQP optimization (`evaluation_runner.py`, `c3_fit`).
- Preserve the Ledoit–Wolf constant-correlation shrinkage covariance estimator on 60 lagged monthly returns ($m-61$ through $m-2$), with analytical intensity clipped to $[0, 1]$ and unchanged sample variances.
- Enforce bounded feasibility ($-10^{-12} \le w_i \le 0.25 + 10^{-12}$, $|\sum_i w_i - 1| \le 10^{-12}$) and the bounded KKT optimality condition matching `01_design.ipynb` cell 86:
  $$\max_{i:\, w_i > 10^{-7}} (\Sigma w)_i \;\le\; \min_{j:\, w_j < 0.25 - 10^{-7}} (\Sigma w)_j + 10^{-8}.$$
- This upper-bound extension aligns with the corrected proof note of Jagannathan, Ma, & Zhang (2019, *The Journal of Finance*, 74(5), 2689–2696; DOI `10.1111/jofi.12824`).
- Weights may drift above `25%` between monthly rebalances due to price movements; benchmarks (`EW`, `60/40`, `SPY`) retain their original definitions.

### Common Eligibility Review Across All Six Training Strategies (10 bp, 2010–2021)

Per the amendment rule stated in [Methodology freeze v1](METHODOLOGY.md), applying the same `25%` target ceiling consistently across all six training strategies leaves all six eligible (`0 / 12` calendar-year breaches below `−25%`). **`C3_cap25` ranks first** among capped strategies (`paper/tables/cap25.csv`):

| Strategy | Net Sharpe (10 bp) | Net Sharpe (20 bp) | CAGR (%) | Vol (%) | Max DD (%) | TO/yr | Breach Years | Note |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| **C3_cap25** | **1.19833** | **1.19150** | **14.23** | **11.25** | **−17.02** | **0.7384** | **0** | Selected candidate |
| C2_cap25 | 1.18613 | 1.17909 | 14.20 | 11.35 | −17.82 | 0.7862 | 0 | Sample corr + cap |
| C1_cap25 | 1.08332 | 1.07972 | 14.10 | 12.46 | −20.30 | 0.4279 | 0 | Diagonal + cap |
| C5_cap25 | 1.04724 | 1.04392 | 13.81 | 12.68 | −21.14 | 0.4022 | 0 | Never bound (identical to C5) |
| C6_cap25 | 1.04499 | 1.04177 | 13.93 | 12.82 | −21.29 | 0.3947 | 0 | Never bound (identical to C6) |
| C4_cap25 | 1.02890 | 1.02593 | 13.97 | 13.09 | −21.84 | 0.3704 | 0 | Never bound (identical to C4) |

### Trade-offs, Uncertainty & Trial History (`cap25.csv`, `A14_intervals.csv`, `A05_dsr.csv`)

- **C3_cap25 vs. uncapped C3:** Annualized net Sharpe rises from `1.09112` to `1.19833` (`+0.10721`), but the 95% paired circular block bootstrap CI is **`[−0.02794, +0.23516]`** (crosses zero). CAGR `14.23%` vs. `12.94%`; Vol `11.25%` vs. `11.31%`; Max DD `−17.02%` vs. `−17.90%`; turnover `0.7384` vs. `1.0318`; mean effective holdings `4.65` vs. `3.14`. **Adverse tail trade-offs:** monthly `ES95` **worsened from `6.70%` to `6.79%`** and worst calendar year worsened from `−3.09%` to `−3.26%`.
- **C3_cap25 vs. C2_cap25:** Sharpe gap **`+0.01220`**, 95% CI **`[−0.03321, +0.06537]`** (crosses zero). The ceiling improved `C2` (`+0.11475`) slightly more than `C3` (`+0.10721`).
- **C3_cap25 vs. training benchmarks (`10 bp`):**
  - `EW` (`0.96009`): gap **`+0.23824`**, TE `6.04 pp`
  - `SPY` (`1.05058`): gap **`+0.14775`**, TE `6.15 pp`
  - `60/40` (`1.19796`): gap **`+0.00037`**, 95% CI **`[−0.21364, +0.19689]`** (crosses zero), TE `4.95 pp`
- **Trial history & DSR:** All **12 training designs** (**9 unique return paths**, because `C4–C6` never bound) remain recorded in `trial_log.csv`. For `C3_cap25`, `A05_dsr.csv` reports `DSR = 0.999704` (12 trials) and `0.999714` (9 unique paths). Because trial returns are strongly correlated, high DSR does not establish superiority over `C2_cap25` or `60/40`.
- **Non-guarantee:** A `25%` per-sector target cap limits single-sector concentration only; correlated equity drawdowns can still breach the separate `−25%` calendar-year loss limit.

---

## Amendment 2 — USD Cash Reserve Proxy (`^IRX`, 1 Exit Leg)

### Rule

- Monitor month-end drawdown depth $1 - V_m / H_m$ continuously from holding month 1 (cumulative peak $H_m \ge 1$, not reset across calendar years).
- On the first month-end $m$ with depth $\ge 20\%$ (inclusive), retain the committed exposure through month $m+1$, liquidate all ETFs at the $m+1$ close with a **single `10 bp` sale fee (`exit_cost_legs = 1`)**, and hold 100% USD cash from month $m+2$ onward with **no re-entry**.
- Model the USD cash reserve return using the last strictly earlier `^IRX` discount quote at most 7 calendar days old: $P = 1 - 91y/36000$, $r_{\text{cash}} = P^{-d/91} - 1$. The first reserve month net return is $(1 - 0.001)(1 + r_{\text{cash}}) - 1$.
- Keep uninterrupted and stopped paths separate; the headline decision uses the uninterrupted `C3_cap25` path versus the three uninterrupted benchmarks.

### Caveats & Training Evidence

- **`^IRX` is a proxy, not an investable fund:** Actual USD cash-account yields may be lower than the 13-week Treasury-bill discount conversion. The two-leg cost stress (`exit_cost_legs = 2`) remains a secondary diagnostic only and does not simulate a purchased bond/T-bill ETF.
- **No training trigger on C3:** Neither uncapped `C3` (`−17.90%`) nor capped `C3` (`−17.02%`) reached the `20%` stop threshold in 2010–2021. On `EW` (triggered March 2020, exited April 2020, cash from May 2020), terminal wealth fell from `$466.35` (continued) to `$283.20` (1 leg) and `$282.92` (2 legs), illustrating the opportunity cost of missing a recovery.
- **No annual-loss guarantee:** Because monitoring is month-end and liquidation is delayed by one month, a `20%` cumulative drawdown stop does not guarantee avoiding a calendar-year loss worse than `−25%`.
- **Organizer override:** If QuantCU organizers later mandate a specific reserve instrument or disallow `^IRX` as a cash proxy, the reserve rule and approval templates must be revised before any holdout acquisition.

---

## Governance & Holdout Seal

- No held-out market data were accessed, queried, or inspected to make these choices.
- `evaluation_release.py` pins (`COMMIT`, `APPROVED_DIGEST`, `SCORING_DIGEST`) remain `None`.
- Both `approval.template.json` and `scoring-approval.template.json` remain `"authorized": false` and pin both `METHODOLOGY.md` (historical v1) and `METHODOLOGY_AMENDMENT_V2.md` (active v2 amendment), plus `OVERLAP.md`.
- Nothing is published to GitHub from this amendment.
