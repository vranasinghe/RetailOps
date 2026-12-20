# Deployment and recovery review

**Production blocked.** Docker Engine 29.8.2 built retailops-api:audit20 locally. Image ID `sha256:56a21cc88cb3da5164452c96ac793843b50f0786e19be94b6e1e4e4c824070c3`, reported size 2,127,622,404 bytes, runtime user 10001. An isolated import enumerated 41 API paths. This checks packaging only. The build used a working tree with earlier local edits and is unsuitable as a signed release artifact.

The [VM drill](../milestones/PHASE_16_REPORT.md) restored three databases and one artifact into empty volumes on the same host. Snapshot age 4.344 s, recovery 58.844 s, prediction 9.0 before and after. Cached images and a tiny regression model limit inference about RTO. Nightly scheduling and off-site durability remain unverified.

The [registry exercise](../milestones/PHASE_17_REPORT.md) restored version 1 in 0.7236903 s. Both versions referenced one artifact. Rehearse two distinct models with multiple workers, confirm aliases and predictions converge, then simulate host loss and validate recovery with independently stored credentials. Verify alert delivery and application health before accepting traffic. No cloud provisioning or remote deployment was performed.
