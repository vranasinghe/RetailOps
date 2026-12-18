# Environment boundaries

Use different OS accounts, Docker hosts or isolated runners and external secret directories per environment. Docker administrators can read container environment values. Restrict daemon access and avoid printing expanded Compose configuration. Start from a clean shell on Linux.

```sh
umask 077
.venv/bin/python infrastructure/environment.py staging staging.example.org /secure/staging.env
set -a
source /secure/staging.env
set +a
dc() {
  docker compose -f infrastructure/compose.yaml -f infrastructure/compose.vm.yaml --profile core --profile tracking --profile artifacts "$@"
}
dc config --quiet
dc up --no-build --wait --wait-timeout 240 web mlflow
```

Use local for developer-only HTTP, test for ephemeral automation, staging for reviewer-only TLS, demo for a production-oriented read-only demo over TLS. Replace the stage and DNS name when generating each file. Environment names define distinct networks, volumes, Postgres clusters, MLflow registries and private versioned buckets. One instance per host with default ports. Keep encrypted copies of the backup key separately. Do not regenerate credentials on existing volumes.

The operator owns the file and only approved maintainers can start staging. Use separate demo approval and no PR credentials. Supply admin bootstrap values via the secret manager if needed. API clients receive no S3 key. The MLflow user has bucket-specific read, write and multipart cleanup permissions. Root credentials are used by storage and provisioning only. PostgreSQL still shares its bootstrap role within a project, so isolate the entire stack and split roles before public operation.
