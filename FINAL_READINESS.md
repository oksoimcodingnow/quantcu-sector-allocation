# Final evaluation readiness

**Hold.** Candidate is capped C3 (25% target ceiling), B3 is 100% SPY, reserve is the `^IRX` USD cash proxy (1 exit leg), and the real holdout is sealed. See [Methodology amendment v2](METHODOLOGY_AMENDMENT_V2.md) (historical [freeze v1](METHODOLOGY.md) kept original uncapped C3). The separate Word rehearsal (`QuantCU-CAP25-SYNTHETIC`) uses 18 of 20 body pages across 32 physical pages.

| Dependency | Owner | Closure evidence |
|---|---|---|
| Organizer Q1–Q6 | Student and organizers | Solo work was allowed in the LINE discussion. The student chose to disclose AI use in the repository, SPY 100% for B3, capped C3 (25%) for the candidate, and the `^IRX` USD cash reserve (1 exit leg). Eligibility of AI-assisted code under the two-method requirement, evaluation scope, and any organizer override on cap or reserve remain unconfirmed. |
| Benchmark and evaluation scope | Student and developer | SPY is implemented in the training and evaluation paths. Keep the frozen C1–C6 ranking. Test tracking error, fees, ties and the headline decision with three approved comparisons. |
| Acquisition contract and release | Custodian and independent reviewer | Verify data-use permission and provider requirements. Review the instrument metadata and strict training overlap policy, designate the custody machine, review the source revision and record authorized release pins. A failed request consumes the one attempt. The GitHub remote is a delivery dependency. |
| Private scoring and reporting | Developer and independent reviewer | Review the adapter and manifest-backed exhibits. Confirm the comparator, reserve and diagnostics scope, then review both approvals independently. |

## Production scoring handoff

The offline scoring entry point is production_scoring.py. A release must first satisfy the acquisition gate. The scoring pin in evaluation_release.py is separate. Both templates ship disabled. Review signature evidence independently before pinning bytes. The program validates digests, distinct identities and timestamps. Human reviewers authenticate signatures and verify the source commit.

The private scoring approval binds the exact acquisition approval, attempt ID, externally recorded outcome digest, source hashes and policy. The scorer checks the reconstructed archive, uses the verified frames directly and claims attempt/scoring exclusively. A failure after that claim consumes the slot. Accept outputs only with a completed outcome, matching claim and manifest hashes, and matching hashes for every report member. Preserve interrupted attempts for review.

The current scope supports a single registered instrument as third comparator, one exit leg and fee diagnostics at 0/10/20 bp. The registry contains SPY, the student-selected third benchmark. A different organizer decision requires revising the scope and tests. The mock comparator exists only within temporary tests.

Both approvals must agree on the reserve, exit legs, comparator, candidate and diagnostic fees. The provider sends an identifying User-Agent. Access rights, metadata and service acceptance still require confirmation. The signed source revision precedes the pin changes, so the reviewer checks the intervening changes and signature evidence independently.

T09 carries the unrounded headline gap and all tied leaders with tracking errors. T09_fixed_fee holds each comparator at 10 bp while varying the candidate fee. T10 includes the stopped path as a diagnostic. Exclude Total rows when aggregating T11 contributions. A path with zero drawdown has a null trough month and an empty drift table. A failed completion write triggers an attempt to quarantine the report as report.incomplete. Treat a missing completion record as a failed or interrupted run even if a report folder exists.

The offline verifier `archive_rehearsal.verify_report(scoring_slot, outcome_digest)` checks the independently retained outcome digest, the claim and approval binding, and every report member before returning the report path. Provider request receipts now record the sent headers.

## Manuscript and delivery

The separate Word rehearsal (`QuantCU-CAP25-SYNTHETIC.docx` / `.pdf`) fits 18 of 20 body pages across 32 physical pages. For the final report, update the cover, refresh the two-paragraph Thai summary, and replace the rehearsal pages with the authorized results. Retain adverse findings. Keep the completed SPY training comparisons and put detailed weights and secondary stress tables in Appendix ง. Refresh fields and verify the 20-page body limit after export.

If a provider response succeeds but storing the completion record fails, retain the consumed attempt directory and all its contents. It does not qualify for scoring. Seek independent review before selecting a recovery step.

See [the training overlap analysis](OVERLAP.md) for the selected return tolerance and its limits.
