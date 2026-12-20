# Security policy

This is a local portfolio build with unresolved release blockers. Keep the console and service endpoints private. See the [assessment](docs/security/SECURITY_ASSESSMENT.md) and [role matrix](docs/security/PERMISSIONS.md).

Report suspected issues privately to the repository owner. Supply the revision, affected route or dependency, expected and actual behavior and sanitized reproduction using synthetic data. Never post credentials, session cookies, model files, private datasets or raw traces publicly. Revoke exposed credentials through the authorized operator. Preserve restricted evidence. A passing smoke run does not clear an advisory.

Review dependency scans, protected environment configuration and artifact provenance before any release. Only authorized administrators may activate or roll back a model. Contact the owner for deployment approval.