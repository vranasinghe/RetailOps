# Small deployment snapshots

Requires the environment and dc shell function in [environment configuration](../deployment/ENVIRONMENT_CONFIGURATION.md). Use a private encrypted destination mounted separately from the VM. Keep the Fernet key in a separate vault. The snapshot includes custom pg_dump files for retailops, mlflow and prefect, plus current object bytes. It excludes historical object versions, API volume files, secrets, optional monitoring state and local datasets. Keep independent backups for those. The bucket retains noncurrent versions for 90 days. The archive is assembled in memory. Budget several times the snapshot size in free RAM. Switch to streaming backups before larger workloads.

Set a cron entry on Linux after validating paths and a successful manual run

```cron
15 1 * * * cd /srv/retailops && bash infrastructure/nightly.sh /secure/staging.env /mnt/private-backups
```

The job locks the directory, stops web, API and MLflow, verifies authenticated encryption and dump catalogs, then restarts services. Use only for the stated core stack. Stop any extra writers separately. Configure DAILY, WEEKLY and MONTHLY as positive counts in the environment file. Defaults retain the latest snapshot in seven distinct UTC days, four ISO weeks and three months. Use a dedicated directory per deployment. Monitor nonzero exits, failed restarts, mount availability and backup age. Copy ciphertext off-host under separate access control and test that copy regularly.

For recovery, use a fresh environment on an isolated host, export COMPOSE_PROJECT_NAME=restore-exercise and inject the original BACKUP_KEY from the vault. Keep normal writers off. Run from the repository root with the target configuration loaded.

```sh
dc up --no-build --wait postgres minio
dc run --rm minio-init
.venv/bin/python infrastructure/recovery.py verify "$SNAPSHOT"
.venv/bin/python infrastructure/recovery.py restore "$SNAPSHOT"
dc up --no-build --wait mlflow web
```

Set SNAPSHOT to a trusted absolute archive path. Restore refuses an existing application schema or populated object bucket. Each database restore has its own transaction. If interrupted, quarantine the partial target and repeat on another empty project. Object keys are restored to the new bucket via the proxy. Keep the source offline until verification.
