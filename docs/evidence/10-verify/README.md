# Step 10 evidence: measurement harness, a measured rolling deploy, and the baseline

Redacted with `scripts/redact.py`. Times UTC, 2026-12-03, from the files recorded by the tools.

## 1. App fix deployed as a measured rolling deploy

The harness found a real bug locally first (an nginx/uvicorn keep-alive race that produced 502s; fixed in
`a6c7471`), so the fix had to reach the instances before the baseline. That deploy doubled as the harness's first
live test.

| When | What | Result |
|---|---|---|
| — | `make publish-app` (approved): release `a6c7471` | `rolling-deploy/publish-app.log` |
| 21:47:25 → 22:02:25 | k6, 15 min, 10 writes/s + 4 reads/s | **8,998 writes acknowledged, 0 failed**; 12,596 requests, 0% failed; 6 dropped iterations (k6 had no free VU to start them: never sent, so neither failed nor lost) |
| 21:47:42 → 21:51:26 | ASG instance refresh (approved), `MinHealthyPercentage 100`, `MaxHealthyPercentage 200` | both new instances launched and healthy (21:47:43 → ~21:48:50) **before** either old one was terminated (21:50:11): capacity never below 2 (`rolling-deploy/refresh-activities.txt`) |
| after | `lost-writes.sh` | **8,998 acknowledged, 8,998 stored, 0 lost** |
| after (+5 min) | `alb-metrics.sh`, 21:46:25 → 22:03:25 | **12,604 requests, 0 ELB 5xx, 0 target 5xx**, 0 connection errors, 0 rejected (the 8 requests beyond k6 are manual checks during the refresh) |

Instances `i-07962d3c3b3cf8eb3`, `i-0a127d61a7c079911` → `i-0661a347a2cb7c355` (1a), `i-0285b6cff1783e1ec` (1b).

## 2. Baseline (the reference for every wave)

| When | What | Result |
|---|---|---|
| 22:02:42 | `snapshot.py take` (before) | 27 resources, 9,009 rows |
| 22:03:15 → 22:13:15 | k6, 10 min | **6,001 writes acknowledged, 0 failed, 0 dropped**; 8,402 requests, 0% failed; latency p95 192 ms, median 170 ms, max 524 ms (laptop → eu-north-1) |
| after | `lost-writes.sh` | **6,001 acknowledged, 6,001 stored, 0 lost** |
| 22:13:23 | `snapshot.py take --exclude-run` (after) + `diff` | **27 of 27 resources identical; the 9,009 pre-existing rows hash the same** (`baseline/snapshot-diff.txt`) |
| after (+5 min) | `alb-metrics.sh`, 22:02:15 → 22:14:15 | **8,770 requests, 0 ELB 5xx, 0 target 5xx**, 0 connection errors, 0 rejected |

The ALB counts more requests than k6 because CloudWatch counts in 1-minute buckets: the window's first minute (22:02)
also holds the last ~25 seconds of the rolling-deploy run (~350 requests at 14/s).

<!-- TODO(evidence): Grafana screenshot of the baseline window (verify/metrics, http://localhost:3000). -->
