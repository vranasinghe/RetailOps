# Release security review

**FAIL.** Prior [assessment](../security/SECURITY_ASSESSMENT.md) and [image inventory](../security/PHASE_15_IMAGE_FINDINGS.csv) recorded five critical package occurrences across three images. Phase 15 also recorded four orjson advisories. These are historical scanner results. The current image has changed and current exposure is unresolved. No exploitability conclusion or exception is inferred.

Phase 20 secret pattern scan returned no high-confidence matches. Targeted tests cover expiry, transport, roles, input handling, redaction, model binding and promotion failure. These checks cannot clear a dependency gate. [Remote run](https://github.com/vranasinghe/RetailOps/actions/runs/50237283884) failed its security job on a prior SHA.

1. Security owner should regenerate dependency and image inventories for the exact release digests, update affected components, rerun blocking checks and retain results with reachability decisions.
2. Infrastructure owner should replace legacy storage, separate database privileges and test TLS, network restrictions and restore credentials in isolation.
3. Maintainer should require exact-SHA green checks, verify secret rotation and review model writer privileges before enabling deployment. No public rollout while gates remain unresolved.
