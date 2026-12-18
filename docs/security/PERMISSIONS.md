# RetailOps access and trust boundaries

This deployment represents one retail organization. Dataset, forecast and inventory reads are shared according to role. A store filter is not an authorization boundary. Do not host mutually untrusted organizations in this database. A production multi-tenant design needs tenant keys, scoped queries, isolation tests and a separate authorization review.

Capability | Viewer | Business analyst | ML engineer | Administrator
---|---|---|---|---
Read shared datasets, forecast pages and summary | Yes | Yes | Yes | Yes
Queue forecasts, single-series predictions and CSV export | No | Yes | Yes | Yes
Cancel an active forecast | No | Own | Own | Any
Pipeline summaries and sanitized log metadata | Yes | Yes | Yes | Yes
Filtered operational log messages | No | No | Yes | Yes
Request controlled pipelines and deployment reviews | No | No | Yes | Yes
Classify inventory and read replenishment reviews | No | Yes | Yes | Yes
Preview, allocate, create inventory and submit recommendations | No | No | Yes | Yes
Approve, modify, expire or reject recommendations | No | No | No | Yes
Activate or roll back configured registry model | No | No | No | Yes
Manage users and inspect audit history | No | No | No | Yes

Liveness, readiness, demo flag, login, framework API documentation and metrics have no session gate. Only expose the required health routes publicly. Restrict metrics and API docs at ingress. The demo issues a viewer session and blocks changes except login, demo session and logout. Browser controls supplement server dependencies.

## Configuration

- Set RETAILOPS_ENVIRONMENT explicitly. Values outside local, test and development enable Secure session cookies, HSTS and browser-origin enforcement. Terminate TLS on a trusted proxy, forward only trusted client addresses and set RETAILOPS_ALLOWED_ORIGINS to a JSON array of exact HTTPS origins. With the empty default, secure mode refuses mutations carrying Origin. Non-browser requests without Origin still need authentication and CSRF for restricted writes. No wildcard CORS grant is configured.
- Session cookies are HttpOnly, SameSite=Lax, server-expiring and revoked at logout. Default lifetime is eight hours, configurable from one to 24. Passwords use Argon2id. Failed login throttling is per observed client address in the database. A separate fixed window limits authenticated writes per user per process. Default 600 per minute, 10,000 tracked principals. Logout remains available. Apply an independent distributed ingress quota for production, particularly on reads and authentication.
- RETAILOPS_MAX_BODY_BYTES defaults to 1 MiB. Mutation payloads are counted before parsing including chunked bodies. Nonempty mutations accept application/json. No file upload route is introduced. Remove unnecessary forwarded headers and enforce equivalent proxy limits. Validation responses omit raw submitted data. Request logs contain a bounded identifier and method. Filtered log messages can still include business information. Never place credentials in URLs, run labels, parameters, exception text or logs.
- Keep development, staging and production stores, cache directories and secrets separate. Use short-lived runtime credentials and distinct identities for registry readers, artifact writers, deployment reviewers and migrations. The local Compose PostgreSQL account is for disposable development only. Rotate bootstrap admin credentials outside Git. Store protected environment credentials in the deployment secret manager. Do not upload dotenv files, pipeline logs or M5 inputs to Actions.
- Model loads require the configured registry and a runs URI bound to the version's run ID. Registry and run SHA-256 tags must agree with downloaded content. Reject symlinks. Local training smoke checks validate the newly logged digest. This relies on trusted registry and artifact administrators. A writer controlling both content and metadata can substitute a model. Keep artifacts immutable, restrict registry writes and require signed independent attestations before any untrusted-model workflow.
- Deployment activation requires a pending request for the configured model. Administrator decisions are audited. Model review remains manual. An administrator can still review their own request. Additional separation of duties must be configured for regulated deployments.

## Actions and rollout

Routine pull requests use read-only repository permissions, checkout without persisted credentials, synthetic inputs and immutable action references. Dependency and image blockers must fail checks. The container matrix saves CycloneDX inventories and local image identifiers. Dependabot proposes updates for review. Refresh pinned digests and Linux scanner checksums against upstream releases and rerun tests before merging.

Only manually dispatched main-branch workflows may target staging or private training. Require protected reviewers and restrict allowed branches in GitHub before enabling them. Staging checks both main push workflows for the exact SHA, launches an ephemeral Compose stack on the hosted runner, rescans, checks HTTP behavior and attests a file listing image IDs. This is not a signed registry image or persistent staging environment. No registry push, cloud deployment or production approval is configured.

Private training additionally requires a private repository, PRIVATE_TRAINING_ENABLED=true, the private-training environment and an isolated disposable Linux runner with preauthorized read-only mounts, an offline dependency cache and destruction after use. No real data is fetched or uploaded by CI. Do not attach a private runner to public pull-request workflows.
