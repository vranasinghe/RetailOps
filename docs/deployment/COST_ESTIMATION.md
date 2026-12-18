# Planning costs

Illustrative monthly USD budgets using assumed prices, excluding tax and staffing. No live quote. Assume 730 hours, 100 GB outbound included, 50 GB encrypted backup at $0.02/GB and $0.10 per surplus GB. Add 10 dollars for a further 100 GB.

Option | vCPU / RAM | SSD | Base + backup | Operations and security
---|---|---|---|---
Local demo | 4 / 8 GB | 60 GB | Existing host + $1 | Manual power and patching, offline use
Single VM | 4 / 8 GB | 100 GB | $40 + $1 | Host firewall, quiesced dumps, operator restores
VM with optional services | 6 / 16 GB | 160 GB | $80 + $1 | Same risk, room for monitoring and workers
VM plus managed DB and S3 | 4 / 8 GB plus DB 2 / 4 GB | 80 GB plus 50 GB DB | $40 + $35 DB + $2 objects + $1 | Provider snapshots, private networking and IAM setup

Prefer the single VM for short synthetic demonstrations. Budget disk for two builds, Docker cache, logs and object versions. Measure peak RAM before enabling other profiles. Full M5 training is excluded.
