# Single VM deployment plan

Release blocked. Do not expose this build. Resolve Phase 15 findings, replace the legacy MinIO image with a maintained, scanned S3 implementation, split database roles and retest before using a cloud account. No cloud host was provisioned.

1. Provision only with owner approval. Use an encrypted Linux SSD and separate backup destination. Permit 443 and ACME port 80 to Caddy only, SSH via a restricted VPN. Deny public Docker, database, MLflow, S3, Grafana and Prefect access including IPv6.
2. Follow [local build instructions](LOCAL_DEPLOYMENT.md) and [environment setup](ENVIRONMENT_CONFIGURATION.md) on the private host. Deploy reviewed immutable revisions. Keep pipeline runner in record mode. Compose core, tracking and artifacts are the default scope. Optional monitoring and orchestration profiles require additional capacity and a protected management tunnel. Do not start the training worker in the demo.
3. Run Caddy on the host with infrastructure/Caddyfile and PUBLIC_HOST from the environment. Point DNS to the VM. Check HTTPS redirect, certificate, login, health and anonymous rejection on /api/v1/users. Verify ports externally before admitting reviewers. Docker internal network reachability from the host depends on the runtime. If loopback fails, keep ingress closed pending a dedicated ingress bridge.
4. Take an encrypted snapshot before upgrades. Rebuild approved tags, run migrations once and repeat smoke checks. Revert to previous immutable images on failure. Use an isolated restore for incompatible schema changes.

This single failure domain has downtime during maintenance. Caddy, DNS, firewall, off-host replication and cloud failover remain unverified.
