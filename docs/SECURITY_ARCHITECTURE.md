# Security architecture

**Date:** 2026-11-30

## Identity

Passwords are stored as Argon2id hashes (`argon2-cffi`). A session row holds the cookie id and a CSRF token. The cookie `retailops_session` is HttpOnly and SameSite=lax. Mutations require header `x-csrf-token`. Failed logins are counted per client address and return `429` after the configured limit, default 5 in 60 seconds.

Roles are `administrator`, `ml_engineer`, `business_analyst`, and `viewer`. The checks live in `require_roles` in `apps/api/app/api/deps.py`. The console hides some controls. The API still enforces the role.

## Demonstration mode

`RETAILOPS_DEMO_MODE` defaults to false. When it is true:

- Startup creates `visitor` as a `viewer` if that username is absent. The password is `secrets.token_urlsafe(32)` and is not logged or returned.
- `GET /api/v1/auth/demo` returns `{"demo_mode": true}` and no secret.
- `POST /api/v1/auth/demo` issues a viewer session and is rate-limited by successful attempts from that client.
- `DemoReadOnlyMiddleware` rejects every other non-safe method with `403` and code `demo_read_only`, including an administrator who logged in with a password.
- Login and logout still work so an operator can leave.

If a user named `visitor` already has another role, the seed does not change that role and the demonstration login returns `503` `demo_unavailable`.

## Data and secrets

Settings use the `RETAILOPS_` prefix. `.env.example` contains names and empty passwords. `.gitignore` excludes `.env`. The readiness body does not echo the database URL. `scripts/scan_secrets.py` looks for private keys, AWS access-key ids, GitHub tokens, and Slack tokens. Phase 09 reported no high-confidence matches. Fixture passwords in tests and Playwright remain in the tree and are local fixtures, not cloud credentials.

## Network

Compose publishes the API, web, and Grafana on `127.0.0.1` only. PostgreSQL, MinIO, MLflow, Prefect, and Prometheus have no host port. Containers that were built run as uid 10001 or as `node`.

## Release blockers

See the [Phase 15 assessment](security/SECURITY_ASSESSMENT.md). A small encrypted backup drill is documented in [Phase 16](milestones/PHASE_16_REPORT.md). External identity federation, audit-log shipping and sustained off-site recovery remain open.
