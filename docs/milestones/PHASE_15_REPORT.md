# Phase 15 · Security and CI/CD hardening

2026-12-18 · **FAIL · release blocked** · 6 of 7 acceptance checks met (86/100 rounded, equally weighted checklist only). Open critical and high findings remain blockers even when documentation requirements pass.

Objective · Reduce application and dependency risk, protect build inputs and verify automated checks on synthetic data. Branch `codex/phase-15-security-ci` · Phase 14 base `2550936bbfe427525c2da91662b558411b580788` · implementation `e883e6bfb80e54ae799418b4d2d0bb41625ae2bb` · [draft PR 7 and current checks](https://github.com/vranasinghe/RetailOps/pull/7/checks). No merge, real M5 processing or production changes.

## Implementation

- Added HTTP security middleware, seven security regression tests, a security policy, [permission matrix](../security/PERMISSIONS.md), [assessment](../security/SECURITY_ASSESSMENT.md), image finding exporter and [990-row ledger](../security/PHASE_15_IMAGE_FINDINGS.csv).
- Added checksum-verified scanner installation, Dependabot, a single reviewed Gitleaks fingerprint, guarded staging and separate private training workflows.
- Updated API configuration, identity, sessions, request handling, pipeline logs and deployment authorization. Updated MLflow publication and registry checks to verify source and artifact integrity before loading.
- Updated web dependencies, Python lock, ignore rules, Dockerfiles, Compose and CI/container workflows. Restricted context, runtime tools and workflow permissions. CI collects image identities and SBOMs.

## Local validation

The Windows workspace includes extra Phase 02 tests and earlier edits outside the PR. Results below describe that workspace. The broad synthetic Python run had 369 passes, one failure, one skip and two deselections. The viewer log test exposed a missing summary. Restored safe metadata, reran that test successfully and added regression coverage. The final focused run passed 27 tests including all seven Phase 15 tests. Runs overlap. Coverage was 95% across HTTP security, API dependencies and identity only (193 statements, nine missed). No full-project coverage claim.

Ruff lint and formatting passed (284 files formatted correctly), mypy passed locally on 154 files. TypeScript and 14 web tests passed. Dependency compatibility checks passed for 273 installed packages. Static unused dependency analysis was inconclusive due to indirect and CLI use. No removal based solely on those flags. Lifecycle support for all transitive packages remains unverified. Compose and worker overlay validation and all three builds passed. No new performance or real-data benchmark was measured. The synthetic smoke path is a functional check.

A subsequent expanded run had 365 passes, three failures, nine setup errors, one skip and two deselections. The governance test flagged a private dataset copy into the Actions checkout. Private training now uses a disposable clone in the runner temporary directory with no origin. The governance rerun passed. The other 11 tests passed together outside the sandbox, including the Prefect harness, local launcher and Windows link check. Total across this run and targeted reruns is 377 distinct passes. The skip and exclusions are separate. Git Bash syntax and refusal on a non-main branch passed. No private dataset was accessed.

## Remote evidence

The approved prerequisite commit `89ffd9553bf56afbe223e601f7cb9d6f5ca13220` added 12 Python files or updates, with no datasets, configuration or unrelated edits. [ci 50236568314](https://github.com/vranasinghe/RetailOps/actions/runs/50236568314) passed 253 Python tests with 87% coverage over the configured API and ML sources, lint, type checking, lock validation, the synthetic DVC job, two migrations, eight integrity/security checks, 14 web tests, four browser tests and frontend build. Security failed on the same four orjson advisories. [container 50236568313](https://github.com/vranasinghe/RetailOps/actions/runs/50236568313) passed Compose and all builds. Trivy blocked API and MLflow each at two critical and 75 high, and web at one critical and nine high. The historical missing-import issue below is resolved.

Initial immutable run at `81dfa50d0591b4bf95a165f531b9f6c74553f0ba`. The follow-up implementation restores log summaries, removes runtime uv and schedules tests even after type-check failure. Use the PR checks above for subsequent runs.

Workflow and job | Status | Observed evidence
---|---|---
[ci 50234032007](https://github.com/vranasinghe/RetailOps/actions/runs/50234032007) · python | FAIL | Six type errors in Phase 11/12 dependencies. Full tests skipped and coverage unavailable.
ci · frontend | PASS | Next build, 14 unit and four browser tests passed.
ci · synthetic | FAIL | Two migration and seven integrity/security tests passed. DVC fixture failed importing read_attestation_file.
ci · security | FAIL | Gitleaks, Bandit, Semgrep and npm audit passed. pip-audit found four orjson advisories.
[container 50234031946](https://github.com/vranasinghe/RetailOps/actions/runs/50234031946) | FAIL | Compose passed. All builds passed. Trivy blocked API (4 critical, 87 high), web (1, 9) and MLflow (2, 75). No test coverage applies.

## Acceptance

Requirement | Expected | Observed | Evidence | Status
---|---|---|---|---
Authentication and authorization | Allow only authorized actions | Focused local tests passed | Phase 06, 10 and 15 tests and permission matrix | PASS
Critical exposure | Explicitly block unresolved risk | Five local critical package matches blocked pending review | Image ledger and Trivy gate | PASS
High risk | Fix or formally document | 159 local high occurrences documented, four unknown-severity Python advisories blocked | Assessment and ledger | PASS
Secret scan | Zero unreviewed detections | Redacted history rescan clean | Gitleaks and ci security step | PASS
Remote CI | All required jobs green | Dependency and container scans failed | Linked Actions runs | FAIL
Container builds | All three images build | Three local and remote builds succeeded | Container run | PASS
Security regressions | All pass | Seven local passes | tests/test_phase15.py | PASS

## Remaining work

1. Verify the latest full Python test and coverage results on the PR after every change. Keep the synthetic DVC gate required.
2. Obtain patched orjson and supported base packages or document independently verified reachability decisions. Repeat all scans. No blanket exceptions. Maintain the release block.
3. Verify protected environments and branch rules before deployment. Run guarded staging and post-deployment checks after CI passes. Staging and private training remain unexecuted. Passive localhost ZAP covered only three requests. Distributed throttling, proxy enforcement and authenticated staging coverage remain operational work.
