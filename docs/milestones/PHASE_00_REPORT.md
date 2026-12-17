# Phase 00 • Baseline audit

**CONDITIONAL PASS • 80/100 for evidence collection**. Audit branch codex/phase-00-baseline. Initial evidence commit f618963df3f0c1b61c9afb4dcf4fe4a12d9bdbee. The original checkout was dirty at 062de40af695bf53470505b5394274ae1b05ab36. The two baseline runs finished after the initial documentation checkpoint.

Objective: establish what exists, what has changed and what remains unverified before modifying the application. Scoring uses ten points per evidence category below. This is an audit completeness score, not the final product score.

Requirement | Expected | Observed | Evidence | Status
---|---|---|---|---
Revision | Identify checkout and changes | SHA and 37 status entries | BASELINE_AUDIT.md | PASS
Environment | Record toolchain | Python and web versions | Environment section | PASS
Test baseline | Count outcomes and measure coverage | 281 passed, 2 failed, 9 errors, 3 skipped, 78%. All 11 failures/errors passed on separate retry | Verification supplement | PASS
Storage | Identify migrations and registry | Local 0002 vs 0003 and aliases v3 | SQLite read-only observations | PASS
Data | Check files and artifacts | Empty raw directory and synthetic version only | Local paths in audit | PASS
Measurements | Separate health from inference | Historical health only | Phase 09 report | PASS
Findings | Prioritize and map remediation | 31 grouped findings | LIMITATION_TRACEABILITY_MATRIX.md | PASS
Planning | Document checkpoints | Phases 00 and 11–20 | PRODUCTION_UPGRADE_ROADMAP.md | PASS
Runtime security | Current image inventory and vulnerability state | Engine unavailable, historical findings only | Phase 09 security audit | BLOCKED
CI | Confirm remote checks | No matching push or PR runs on baseline SHA | GitHub run lookup | BLOCKED

Created the audit, matrix, roadmap and this report. No application changes in this checkpoint. Frontend unit tests 12 passed. Two browser journeys listed only. No new load benchmark. Secret scanner found no high-confidence matches. Remaining work includes private real-data validation, current scans and remote verification. See [baseline](../audits/BASELINE_AUDIT.md) for commands and [roadmap](../planning/PRODUCTION_UPGRADE_ROADMAP.md) for next steps.
