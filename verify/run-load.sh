#!/usr/bin/env bash
# Runs the k6 load for a wave and collects everything the verification needs in one directory.
#
#   BASE_URL=http://<alb-dns> verify/run-load.sh <label> [duration]     e.g. pilot 45m
#
# Optional: WRITE_RATE (10/s), READ_RATE (4/s), METRICS=1 to also stream metrics to the local
# VictoriaMetrics from verify/metrics (for the graph). Output: verify/out/<run_id>/ (gitignored).
set -euo pipefail
cd "$(dirname "$0")/.."

label="${1:?usage: run-load.sh <label> [duration]}"
duration="${2:-10m}"
base="${BASE_URL:?set BASE_URL, e.g. http://<alb-dns-name>}"
run_id="${label}-$(date -u +%Y%m%dT%H%M%SZ)"
out="verify/out/${run_id}"
mkdir -p "$out"

echo "$run_id" > "$out/run_id"
echo "$base" > "$out/base_url"
printf 'duration=%s write_rate=%s read_rate=%s\n' "$duration" "${WRITE_RATE:-10}" "${READ_RATE:-4}" > "$out/params"
date -u +%Y-%m-%dT%H:%M:%SZ > "$out/started"
echo "run_id=$run_id  out=$out"

outputs=()
if [[ "${METRICS:-0}" == 1 ]]; then
  outputs=(--out experimental-prometheus-rw)
  export K6_PROMETHEUS_RW_SERVER_URL="${K6_PROMETHEUS_RW_SERVER_URL:-http://127.0.0.1:8428/api/v1/write}"
  export K6_PROMETHEUS_RW_TREND_STATS="p(50),p(95),p(99),max"
  export K6_PROMETHEUS_RW_PUSH_INTERVAL=5s
fi

# macOS: keep the laptop awake while k6 runs. An idle sleep in the pilot froze k6 for 11 minutes
# and reset its connections on wake (20 "failed" writes that never reached AWS).
keep_awake=()
if command -v caffeinate >/dev/null 2>&1; then keep_awake=(caffeinate -i); fi

set +e
${keep_awake[@]+"${keep_awake[@]}"} k6 run --no-usage-report --quiet \
  --log-output="file=$out/k6.log" --log-format=json \
  --summary-export="$out/summary.json" \
  ${outputs[@]+"${outputs[@]}"} \
  -e BASE_URL="$base" -e RUN_ID="$run_id" -e DURATION="$duration" \
  -e WRITE_RATE="${WRITE_RATE:-10}" -e READ_RATE="${READ_RATE:-4}" \
  verify/k6/write-counter.js | tee "$out/k6-summary.txt"
code=${PIPESTATUS[0]}
set -e

date -u +%Y-%m-%dT%H:%M:%SZ > "$out/finished"
echo "$code" > "$out/k6-exit-code"
# Acknowledged writes: one seq per line, for verify/lost-writes.sh.
{ grep -o '"msg":"ACK [0-9]*"' "$out/k6.log" || true; } | grep -o '[0-9]*' | sort -n > "$out/acked-seqs.txt"
echo "k6 exit code $code ($( [[ $code == 0 ]] && echo 'no thresholds crossed' || echo 'thresholds crossed: see summary; client-side only' ))"
echo "acknowledged writes: $(wc -l < "$out/acked-seqs.txt" | tr -d ' ')   window: $(cat "$out/started") -> $(cat "$out/finished")"
echo "next: verify/lost-writes.sh $out && verify/alb-metrics.sh $out"
