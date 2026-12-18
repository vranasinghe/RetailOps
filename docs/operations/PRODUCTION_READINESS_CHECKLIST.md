# Production readiness checklist

**Release blocked.** A checked box records local evidence only. Attach the revision, timestamp, environment and result for each open item to the release record. Stop on any failed mandatory item.

- [x] Engineering reviewed [synthetic evaluation](../reports/FINAL_MODEL_EVALUATION.md), [business sensitivity](../reports/FINAL_BUSINESS_EVALUATION.md) and [route thresholds](../reports/FINAL_PERFORMANCE_BENCHMARK.md).
- [x] API image built locally and imported without network access. Secret pattern scan completed.
- [ ] Security clears [dependency and image findings](../reports/FINAL_SECURITY_REPORT.md) for exact digests and verifies least privilege and protected credentials.
- [ ] CI owner obtains green checks for the exact candidate from a clean checkout including workflow, browser, migration and security suites.
- [ ] Data owner approves private M5 access and confirms original hashes, 30,490 series, price alignment, holdout seal and two matching DVC runs.
- [ ] ML owner verifies temporal feature availability, sparse and new-item cohorts, interval calibration and predeclared baseline gates on locked real outcomes.
- [ ] Operations validates receipts, lead times, budgets, service targets and shadow policy results before permitting purchasing decisions.
- [ ] Platform demonstrates sustained target concurrency, TLS, restricted ingress, independent worker recovery and scheduler execution in staging.
- [ ] On-call receives and acknowledges a controlled alert. Verify retained history after restart and recovery from an absent artifact.
- [ ] Platform restores an off-host backup to an empty host within four hours with at most 24 hours of data loss and records integrity checks.
- [ ] ML owner rehearses rollback between distinct artifacts, verifies predictions and aliases across workers and reconciles audit records.
- [ ] Release owner reviews [all blockers](../audits/LIMITATION_TRACEABILITY_MATRIX.md), records sign-off and verifies licensing before any public distribution.

On a failed rollout, stop new promotions and order exports, retain logs, follow the [rollback runbook](../MODEL_ROLLBACK_RUNBOOK.md) and verify service health before resuming.