# Threat model

**Date:** 2026-11-30  
**System:** The local RetailOps process and the Compose files. Not an internet deployment.

| Threat | What exists | Residual |
|---|---|---|
| Password guessing | Argon2id and a failed-login limit | The limit is per client address in one process. It is not a distributed control. |
| Cross-site mutation | SameSite=lax cookie plus CSRF header | A same-site page can still act as the user. |
| Stolen cookie | HttpOnly cookie | A process that can read the browser profile can replay the cookie until expiry. Default session length is 8 hours. |
| Public demonstration abuse | Viewer role plus a write ban when demo mode is on | A viewer can read the configured registry and datasets. Rate limit caps new demonstration sessions. The mode does not hide data. |
| Alias tampering | Approval is a human call. P09 does not move the alias. Demo mode blocks activation. | An operator API with demo mode off can still activate. |
| Secret in the client | Demo login does not send a password | Administrator passwords typed into the login form travel to the API over whatever scheme the operator used. Compose binds loopback. |
| Dependency vulnerability | Scans were run in Phase 09 | Findings were not patched. See the security audit from that phase. |
| Backup theft | No backup job was added | There is no off-site copy to steal, and there is also no recovery copy. |

No penetration test was run. This table is a design review of the implemented controls.
