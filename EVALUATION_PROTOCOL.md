# Theme A · single-use evaluation protocol

**DRAFT · SEALED · evaluation_authorized = false**

This planning document accompanies [v1](METHODOLOGY.md) and the pre-holdout [Amendment v2](METHODOLOGY_AMENDMENT_V2.md). It does not authorize data access or modify locked training artifacts. Dates and operational conventions below are proposed where the freeze leaves them open. The [audit](PRETEST_AUDIT.md) lists the blockers.

## Decision record to sign before any access

| Item | Working position | Status |
|---|---|---|
| Candidate | Capped C3 (25% per-ETF target ceiling, w_i ≤ 0.25), long-only and fully invested, 60 monthly returns, no return forecast | Student post-training amendment before holdout access ([v2](METHODOLOGY_AMENDMENT_V2.md)) |
| Baselines | EW 1/9 and monthly 60% SPY / 40% AGG. B3 is 100% SPY | Student selection before holdout access |
| Evaluation | Jan 2022–Dec 2025, 48 holdings, fresh start, full calendar years | Proposed |
| Crisis | Jan–Oct 2022 inclusive, specified in brief p. 2 | Proposed before observation |
| Costs | 10 bp per traded dollar, 20 bp diagnostic, common fee crossover | Confirm permitted diagnostics |
| Reserve | USD cash reserve proxy at the same ^IRX-derived discount quote, one exit leg (10 bp sale). Two legs only as a cost stress | Student pre-holdout selection ([v2](METHODOLOGY_AMENDMENT_V2.md)); subject to organizer override if another instrument is mandated |
| Scope | One candidate, three uninterrupted baselines, required stopped replay. No other models | Organizer clarification pending |
| Eligibility | Solo exception, allowed AI help, authorship/remediation, replay rules | Written confirmation pending |

Student decision and date ______ · organizer evidence ______ · release commit ______ · parameter digest ______ · reviewer ______ · explicit authorization ______

## Why use SPY

EW controls for the nine-fund universe. SPY/AGG answers the pension fund's asset-mix question. SPY alone asks whether sector optimization added value over a single broad US equity holding in the same currency. Sharing SPY with 60/40 helps interpret the effect of adding bonds. The benchmarks are correlated and the sector funds changed coverage, so SPY cannot isolate shrinkage. A Thai benchmark such as the brief's SET TRI example introduces geography and currency choices. Use a mandated comparator if specified. Do not select B3 by observed return.

The SPY implementation uses the existing SPY adjusted-close column, USD, 100% target monthly, same dates, funding, costs and risk-free convention. Initial traded fraction is 1. Subsequent turnover is zero for a single fully invested fund, apart from a separately modeled exit. No extra dividend credit or terminal liquidation. The training tables include SPY. Its one initial purchase is charged at the same fee as the other portfolios. Do not rerank C1–C6 based on this addition.

## Preflight without held-out observations

- Record all decisions above. Freeze the parameters, source versions, checksums, reviewer evidence and outputs to produce. Any change before access requires a dated amendment. Do not backdate the original training choices.
- Implement a separate entry point defaulting to refusal. Do not import a notebook that downloads on a cache miss. Test with fabricated prices and calendar fixtures only. No live metadata queries, previews, sample rows, missingness checks or automatic retry of the holdout.
- Rehearse 48 holdings and four calendar years, 60-return fits, no same-close input, one-time funding, carried drift, unchanged SPY weight, missing quote rejection, fees on both sides, −25% exactly passing and −25.01% failing, a 20% drawdown triggering, late signals and all risk shares summing to one. A future synthetic return change must leave earlier weights unchanged.
- The synthetic acquisition rehearsal in evaluation_acquisition.py checks missing or mismatched approval, incomplete fields, a widened request, interrupted claims, concurrent attempts and a failed provider. Its approval is tied to the current files and applies only to the fabricated fixture. The separate Yahoo chart adapter is mock-tested only. Provider permission and approvals are pending. The live gate refuses before private input or network access. See README for ledger scope.

## Authorized attempt only

1. Record a unique attempt ID and UTC start in an exclusive, persistent ledger **before** acquisition. Record operator, commit, settings and input bounds. Refuse a repeat. Acquire only approved symbols, once, ending no later than Dec 31, 2025 if dates are confirmed. Preserve private raw receipts, time zones, adjustments, source versions and hashes. No implicit fetch during computation.
2. Validate dates and coverage before producing results. Use common last NYSE trading sessions, positive finite adjusted closes, no ETF fills, no duplicate dates. Use only the last ^IRX quote strictly earlier than each trade and at most seven calendar days old. Apply the training discount conversion using actual holding days. At the join, compute the first holding return from Dec 2021 and Jan 2022 adjusted closes of the same vintage. Preserve frozen training returns for estimation. Compare monthly ETF returns across the shared history. The student-selected policy in OVERLAP.md stops acquisition above 0.02 bp (0.000002 decimal) for any monthly ETF return. Record the maximum even on acceptance. Frozen input hashes remain exact. For an OverlapMismatch the private outcome.json records training_overlap with the symbol, month, maximum difference and tolerance in basis points. Preserve the claim and seek review. A failed attempt consumes the slot. Never divide unlike vintages.
3. Start NAV and peak at 100. For holding month m use 60 returns m−61 through m−2, decide before the m−1 close, trade at that close and earn m. First fit Dec 2016–Nov 2021 requires a Nov 2016 price base. First trade Dec 2021 close. Final fit ends Oct 2025. Use previously observed months sequentially without retuning. Re-estimate constant-correlation intensity monthly, preserve individual variances and solve bounded long-only minimum variance (0 ≤ w_i ≤ 0.25, sum = 1) with the bounded KKT check. No C1/C2/C4–C6, cap search or look-ahead shift on test.
4. Apply Q = sum of absolute target minus drifted weights, including buys and sales. Initial Q = 1 for each portfolio. Net return = (1 − cQ)(1 + gross) − 1. Carry drift across all months and years. No final liquidation. Compute approved stresses from saved gross and turnover arrays in this attempt. Never optimize a new portfolio based on observed performance.
5. If acquisition or validation fails, log status and any exposure, stop, preserve artifacts and seek instructions before any recovery. No automatic second attempt. Archive the signed result, date, input and output hashes, exception log and unchanged methodology. Separate authorized fixed-input reproduction by graders from strategy development.

## Outcomes fixed in advance

- **Primary.** Annualized net Sharpe = √12 × mean(monthly net minus risk-free) / sample SD of that same excess series. Compute C3 minus the maximum of the three uninterrupted 10 bp benchmark Sharpes from identical dates, without rounding. Show all three gaps. For a tie report every tied comparator and its TE. If a denominator is zero, report undefined and withhold the ranking.
- **Decision.** A favorable historical comparison requires both ΔSR > 0 and no C3 net calendar year below −25%. Equality at −25% passes. A tie on Sharpe does not pass. Do not substitute stopped results, remove a benchmark that breaches or replace C3 after failure. This is descriptive evidence, not a deployment guarantee.
- **Risk.** Annual return = product of monthly net growth factors minus one. Count breaches separately by path, period and calendar year. Drawdown depth = 1 − NAV / running peak including inception. Monitor from month one. Count monthly losses strictly above each full-precision warning in [T08](paper/tables/T08.csv), including overlap. Count months at or above 20% drawdown separately from the first stop signal. VaR and ES follow the frozen empirical and fractional definitions. No recalibration.
- **Exit.** On first month-end depth ≥20% at m, keep the committed m+1 exposure, sell at its close, and earn reserve in m+2 with a one-time exit charge as in notebook cell 79. Never re-enter. Missing signal gives identical paths. If the first reserve month lies outside the horizon, mark pending under the training convention, record only observable dates and do not extend the series. Report reserve assumptions and leg count. Compare C3 uninterrupted and stopped with the uninterrupted baselines. Retain baseline breach counts.
- **Fees.** If approved, report Sharpe at 0/10/20 bp. Fix the strongest 10 bp benchmark identity within each period before varying the common fee on both paths. Apply the existing first-crossing rule over 0–500 bp. Distinguish behind at zero, equality, crossing and ahead through the grid. Show every comparator for clarity. Fixed-benchmark-fee analysis is secondary.
- **Tracking error.** Report 100√12 × sample SD of monthly net C3 minus benchmark returns, in annual percentage points, for all three. Highlight the best by unrounded baseline Sharpe in the same period.
- **Risk attribution.** At first entry and the earliest deepest uninterrupted month-end drawdown, cross-reference dates and portfolio NAV. Report all nine funds' entering weights and actual trough drifted weights separately. For each weight vector use the corresponding pre-trade shrunk covariance and show qᵢ = wᵢ(Σw)ᵢ/(wᵀΣw), plus common sample-covariance shares. Verify sums of 100%, handle zero variance explicitly. Do not fit using the trough month's return for a pre-trade forecast.
- **Crisis.** Compare cumulative net return and maximum drawdown for each path during the preselected rate-shock window. It probes the bond allocation and correlated equity risk. Keep continuous NAV/peaks, give exact dates and include any ongoing stopped state. Separate training COVID evidence.

## Report deliverables

| Destination | Produce once from archived arrays |
|---|---|
| p. 15 · Figure 6 / Table 8 (F07 / T09) | Wealth paths, Sharpe and gaps, CAGR, volatility, DD, turnover, TE, cost stress and crossover status |
| p. 16 · Table 9 (T10) | Full-year returns and breach counts for the candidate and baselines. Include the stopped path as an evaluation diagnostic. |
| p. 16 · Figure 7 / Table 10 (F08 / T11) | Nine-sector weights over time, initial and trough contributions, drift reconciliation |
| p. 17 · Figure 8 / Table 11 (F09 / T12) | Crisis and complete period, continued versus stopped, counts and signal, sale and reserve dates |
| pp. 1 and 18 | Two-paragraph summary, main number, decision, limitations, conditions for stopping and signed exceptions |

No result cells are populated in this protocol.
