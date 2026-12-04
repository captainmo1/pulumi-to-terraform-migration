# Step 17 evidence: inputs to the retro and the final README

Read-only queries run on 2026-12-04 after the hardening run.

| File | What | How |
|---|---|---|
| `alb-per-minute.csv` | ALB requests, ELB 5xx and target 5xx per minute for the windows of the four waves and hardening (244 minutes) | `verify/load_chart.py fetch runs.json alb-per-minute.csv --load-balancer app/web-f74b0f6/<id>` (CloudWatch keeps 1-minute data for 15 days) |
| `runs.json` | each run's window (from its `load/alb-metrics.json`) and its import/release moments (from its evidence README) | written by hand from the evidence |
| `../../assets/load.svg` | the README's load graph | `verify/load_chart.py render runs.json alb-per-minute.csv ../../assets/load.svg` |
| `cost.txt` | AWS usage and credits, 2026-12-02 to 2026-12-04 | `aws ce get-cost-and-usage` by record type, service and usage type |

Per-run totals from the CSV equal each wave's `load/alb-metrics.json`: pilot 34,090, network 20,169, data 31,041,
compute 49,515, hardening 12,177 requests (146,992 in all), and 0 ELB / 0 target 5xx in every run.
