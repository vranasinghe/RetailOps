# Recovery decision and validation

Target RPO 24 hours and RTO four hours. These are objectives. A single local synthetic exercise cannot establish sustained compliance.

1. Operator records incident time in UTC, disables ingress and workers, preserves logs and stops writes. Confirm whether credentials must be rotated.
2. Identify the newest off-host backup predating the incident. Compare its start time with the incident timestamp. Escalate to the owner if the age exceeds 24 hours or integrity verification fails.
3. Provision an isolated clean target using the approved image revision. Follow [backup and restore](BACKUP_AND_RESTORE.md). Never restore untrusted dumps. Verify the Alembic version, expected business row counts, registry aliases, artifact digests and a known prediction. Test login, API permissions and health. Record time until all checks succeed.
4. Require owner approval for routing changes. Enable one writer only. Monitor errors, take a new backup and record actual data loss. On failure keep traffic disabled, preserve the failed target and repeat from an earlier verified backup.
5. Repeat the disposable local drill monthly and after database or image upgrades. Rehearse host replacement and secret recovery separately.
