# ADR-0005: Artifact storage and the MinIO constraint

- **Status:** Accepted for planning; S3 server product deferred to Milestone 04
- **Date:** 2026-11-30
- **Implementation status:** Phase 04 uses a local directory and a prepared Docker volume. No object-store container is included. See ADR-0013.

## Context

MLflow needs an artifact store for models, plots, and evaluation files. The brief allows MinIO or a compatible S3 store.

The MinIO community repository is archived. Its README states that the repository is no longer maintained. The last community release is `RELEASE.2025-10-15T17-29-55Z`. Community distribution became source-only in October 2025, and the `minio/minio` Docker Hub repository was subsequently removed. Building an unmaintained AGPL server into the default compose file would ship a component with no security updates.

MLflow can proxy artifact access when the tracking server is started with an artifact destination, so training clients do not need direct object-store credentials.

## Decision

1. The core Compose profile stores MLflow artifacts on a named Docker volume, served through the tracking server. Milestone 04 can start without an object-store container.
2. The MLOps profile will add one S3-compatible server. The product is chosen in Milestone 04 from maintained projects with a current release, an official image, and a license compatible with this repository. That choice becomes its own ADR before any image is pinned.
3. The deleted `minio/minio` image and the archived community server are not dependencies.
4. AIStor is a commercial product. It is not assumed to be available.
5. Model bytes are loaded only from the tracking server or the configured artifact store after a checksum recorded at registration matches. Untrusted `pickle` from an upload is rejected.

## Alternatives considered

| Alternative | Why it was not selected |
|---|---|
| `minio/minio:latest` | Image repository removed; upstream community edition archived and unmaintained. |
| Build MinIO from the archived tag | No ongoing security fixes. Acceptable only as a historical note. |
| Client-side S3 credentials in the browser and the training laptop | Spreads secrets. The tracking server proxies artifacts instead. |
| Commit model artifacts to Git | Forbidden by the engineering rules. DVC or the artifact store holds large files. |

## Consequences

- Local demos work with a volume-backed artifact store.
- A later S3 choice must preserve the same MLflow artifact URI scheme so runs are not rewritten.
- Backup documentation must cover both the PostgreSQL `mlflow` database and the artifact volume.
