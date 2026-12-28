# Monthly ETF return overlap | student-selected policy for v6.1

The v6.1 candidate allows an absolute difference of at most 0.02 basis points (0.000002 in decimal returns) for each of 671 monthly ETF comparisons. The student selected this limit before evaluation. Ratios use the decimal representations of loaded prices for this comparison only, so equality passes. The live release remains disabled. v5 used 1e-12 in decimal returns. The numerical EPS, exact training fingerprints, investment rules and one-attempt procedure are unchanged.

## Evidence from archived training downloads

Compare the frozen panels with two yfinance 1.9.0 downloads on 19 December 2026 at 14:33 and 14:36 UTC. All six panel hashes matched their respective records. Session dates, missingness and Treasury quotes agreed. For 11 ETFs, take the 62 common NYSE month-end adjusted closes from November 2016 to December 2021 and calculate 61 successive simple returns within each snapshot. Multiply absolute return differences by 10,000. Each row compares 671 returns.

| Pair | Median bp | 99th percentile bp | Maximum bp | Largest difference | Above 0.01 bp | Above 0.02 bp |
|---|---:|---:|---:|---|---:|---:|
| Frozen vs 14:33 | 0.001848 | 0.008256 | 0.012104 | AGG May 2017 | 2 | 0 |
| Frozen vs 14:36 | 0.001812 | 0.008417 | 0.012542 | XLY April 2017 | 2 | 0 |
| 14:33 vs 14:36 | 0.001841 | 0.007816 | 0.009329 | AGG May 2017 | 0 | 0 |

The earlier 0.017094 bp figure covered a longer panel. For the worst shared month the refreshed/frozen XLY price ratio moved from 1.000000667 to 0.999999442. A constant adjustment factor would cancel. These differences are consistent with small changes in adjusted levels. The observed files cannot identify the vendor's cause.

For each snapshot refit uncapped C3 independently over the 144 training decisions. The largest absolute single-sector weight changes versus frozen were 0.133246 and 0.126686 bp of capital. For the first 60-return fit ending November 2021 they were 0.008373 and 0.014803 bp. This sensitivity analysis never replaces a frozen input.

## Choice and limits

0.02 bp is the smallest whole hundredth of a basis point covering all observed gaps. It limits each difference to two parts per million of unit capital. This engineering margin does not estimate a confidence bound. The refreshes were minutes apart and used a different access method from the planned chart adapter. No estimate of future rejection probability follows. No holding-period observations or performance entered the choice.

Preserve the maximum difference, instrument and month on acceptance or mismatch. Compute past estimation returns from frozen prices and the boundary holding return entirely within the new snapshot. Reject any excess, missing or invalid observations under the existing policy. Preserve a failed claim. Do not adapt the tolerance after seeing evaluation data. B3, provider access and independent authorization remain pending.
