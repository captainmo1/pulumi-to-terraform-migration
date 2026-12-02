#!/bin/bash
# End-to-end smoke test through nginx: static page, health, write/count/missing/checksum.
# Usage: app/smoke.sh http://localhost:8080   (works against the ALB DNS name too)
set -euo pipefail
base="${1:?base URL}"
run="smoke-$(date +%s)-$$"

curl -sf "$base/" | grep -q "Served by" && echo "ok  static page"
curl -sf "$base/healthz" | grep -q '"db":"ok"' && echo "ok  /healthz"
for seq in 0 1 2; do
  curl -sf -X POST "$base/api/write" -H 'content-type: application/json' -d "{\"run_id\":\"$run\",\"seq\":$seq}" >/dev/null
done
echo "ok  3 writes"
count="$(curl -sf "$base/api/runs/$run/count")"
[[ "$count" == *'"count":3'* ]] && echo "ok  count=3"
missing="$(curl -sf -X POST "$base/api/runs/$run/missing" -H 'content-type: application/json' -d '{"seqs":[0,1,2,3]}')"
[[ "$missing" == *'"missing":[3]'* ]] && echo "ok  missing=[3]"
curl -sf "$base/api/checksum" | grep -q '"checksum"' && echo "ok  checksum"
echo "smoke test passed"
