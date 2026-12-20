# Validation boundaries

- The early smoke benchmark, Phase 12 experiment, seasonal replay and Phase 18 simulation use different synthetic protocols. No real M5 evaluation or real financial return is established. Sales may be censored by stockouts.
- Phase 12 used offline tuning. New-item performance, calibrated coverage on real stores and robustness to unseen promotions remain open. The live job endpoint returns points without intervals.
- Inventory decisions use operator-supplied assumptions. No supplier integration or automated purchase order placement exists. The 28-day comparison uses one store-item per run and optimistic terminal credit.
- Registry writes require trusted operators. The timed rollback used two versions pointing to the same artifact. Multi-worker alias synchronization, cross-system reconciliation and off-site restore remain unverified.
- [Phase 15](security/SECURITY_ASSESSMENT.md) documented unresolved dependency and image findings. Later image changes require fresh scans. The VM exercise used a legacy storage image and a shared database role. No public release is approved.
- Local Playwright and synthetic tests cannot establish deployed availability. Cloud execution, webhook delivery, real scheduled training, multi-node failover and sustained recovery objectives remain open.
- No public code license or dataset redistribution grant has been confirmed. Do not redistribute private files.

Priorities are to clear security gates, validate authorized data, compare against actual purchasing practice, then rehearse failure and restore on an isolated host.