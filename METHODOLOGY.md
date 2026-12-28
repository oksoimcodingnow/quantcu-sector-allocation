# Theme A | Methodology freeze v1

Recorded 19 December 2026 UTC after inspecting training outcomes. This is a prospective lock for the next evaluation, not a preregistration of the training design. No held-out observations were used. This record supersedes the notebook's early open design prompts. It does not authorize evaluation.

## Decision

Carry **original C3** forward as the sole research candidate. Keep C3 with a 25% sector ceiling as a training sensitivity. An unconstrained sector concentration of 77.20% makes adoption a separate decision. No deployment recommendation follows from this ranking.

The original six crossed minimum variance and equal risk contribution with diagonal, sample and constant-correlation shrinkage covariance. Rank uninterrupted 10 bp portfolios with zero calendar-year breaches by full-period annualized net Sharpe. If exactly tied, prefer lower annual traded value, then lower numeric configuration ID. If none qualify, report no candidate. The tie-break is recorded now and did not determine the result. All six qualified. C3 scored 1.09112 against C1 at 1.08395. C3 did not lead any four-year block.

The cap was introduced after seeing training concentration. It bound in 141 of 144 C3 rebalances. Capped C3 scored 1.19833, but capped C2 gained even more from the same ceiling. Capped minus original C3 was +0.10721 with a pointwise paired bootstrap interval of [-0.02794, +0.23516]. Monthly ES worsened from 6.70% to 6.79%. The cap limits a target weight, not the calendar-year loss. A later binding sector mandate would require a documented amendment and a consistent eligibility review across strategies before accessing any held-out data. Never switch candidates based on held-out performance.

## What the comparison can answer

The investor's primary number is annualized net Sharpe of uninterrupted C3 minus the highest annualized net Sharpe among the three required uninterrupted benchmarks, all on identical holding dates. Report every benchmark separately. Positive spread and zero annual breaches are both necessary for a favorable historical assessment. Report a failed criterion honestly. A positive spread alone establishes neither statistical significance nor suitability.

The training mechanism prediction is that noisy pairwise estimates create unstable allocations and that shrinking them can reduce subsequent volatility. A genuine change in sector relationships can make the average misleading. C3 minus C2 and C6 minus C5 isolate shrinkage. C2 minus C1 and C5 minus C4 isolate sample correlation use. C3 minus capped C3 measures a constraint effect. A single held-out C3 run cannot establish the causal benefit of shrinkage. A report still needs the student's economic explanation, including who bears the exposures and why.

## Frozen implementation

- Use XLB, XLE, XLF, XLI, XLK, XLP, XLU, XLV and XLY in USD. Use month-end NYSE adjusted closes and simple returns. Training price history starts November 2004. Training scoring covers January 2010 through December 2021. Use the recorded CSV fingerprints and validate any new vendor vintage separately.
- Fit 60 returns from m-61 through m-2, trade at the month m-1 close, earn month m. Roll only as observations become available. Estimate constant-correlation shrinkage each month with the notebook's analytical intensity clipped to [0,1]. Preserve sample variances. Minimize variance with nonnegative weights summing to one. No leverage, sector ceiling or expected-return forecast.
- Count purchases and sales against drifted holdings. Charge 10 bp per dollar traded before each month's gross return, double to 20 bp for stress only. Start each portfolio from cash with initial turnover one and no final liquidation. No resets inside a run. Use the last strictly earlier ^IRX quote at most seven calendar days old and the notebook's discount conversion. Annualize mean monthly excess return divided by sample standard deviation of excess returns by multiplying by sqrt(12).
- Use monthly rebalanced 1/9 sector equal weight and 60% SPY / 40% AGG. Apply matching costs, funding and dates. Record the third investable benchmark, weights, source and schedule once confirmed. Recompute the best comparator, tracking error and fee crossover using all three. Do not choose the third after viewing held-out performance.
- Keep 12 training designs in the trial history, including three duplicate ERC paths. Report original, expanded and distinct-path DSR with dependence caveats. The six-month paired circular bootstrap, alternative block lengths, shifted cutoffs, fee scenarios, crisis slices and exit replays are diagnostics. Do not promote a diagnostic to a candidate.

## Risk and reporting

Count full calendar years with compounded net return strictly below -25%. Exactly -25% passes. Preserve monthly drawdown peaks across years. Use empirical lower inverse-CDF monthly VaR95 and fractional worst-5% ES. The fixed EW calibration from 2010–2014 gives monthly loss warnings of 5.1168% and 7.0254% (use full precision in training_reference.json). Warnings never liquidate. Use a separate 20% month-end drawdown trigger, inclusive. No guarantee of annual compliance.

Record the first signal at m, retain committed exposure through m+1, sell at that close and earn the first reserve return in m+2. No re-entry. Use a single fee for cash, two legs as a separate cost stress. The Treasury quote represents a cash proxy. Confirm eligibility before relying on this policy. Keep uninterrupted and stopped results separate. Count warning months, trigger date and first reserve month. Report portfolio and benchmark year returns, wealth, drawdown, turnover, VaR/ES, tracking error, and sector weights versus model and common-sample risk contributions at first holding and deepest drawdown.

## Sealed evaluation plan

Proposed calendar pending student confirmation: January 2022 through December 2025, four complete calendar years matching each training block. Use January–October 2022 as the brief's rate-shock window. February–March 2020 remains training evidence only. Start the evaluation with fresh wealth and peak of one, initial funding at the December 2021 close, and risk monitoring from the first holding. The first fit ends November 2021. Do not pull later observations to fill gaps or pending exits.

Before any access, confirm exact dates, reserve policy, solo eligibility, third benchmark, permitted configuration count and course rules on AI assistance. The default scope is one selected strategy plus required benchmarks. Check the historical sector cohort and classifications, clean installation and fresh bounded download path. No test runner is enabled by this record. Log any amendment with date, reason, new rule and data access status.
