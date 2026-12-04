#!/usr/bin/env bash
# Proves that every write k6 saw acknowledged is in the database (definition of done #5).
#
#   verify/lost-writes.sh verify/out/<run_id>
#
# Sends the acknowledged seqs (acked-seqs.txt from run-load.sh) to POST /api/runs/<run_id>/missing
# in chunks; the database answers which of them it doesn't have. Exit 0 only if none are missing.
# Writes lost-writes.json next to the k6 output.
set -euo pipefail
out="${1:?usage: lost-writes.sh verify/out/<run_id>}"
run_id=$(cat "$out/run_id")
base=$(cat "$out/base_url")
chunk=50000   # the endpoint accepts up to 100k seqs per call

acked=$(wc -l < "$out/acked-seqs.txt" | tr -d ' ')
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
split -l "$chunk" "$out/acked-seqs.txt" "$work/part-"

: > "$work/missing"
for part in "$work"/part-*; do
  [[ -s "$part" ]] || continue
  jq -R 'tonumber' "$part" | jq -sc '{seqs: .}' > "$work/body.json"
  curl -sf --max-time 60 -X POST "$base/api/runs/$run_id/missing" \
    -H 'content-type: application/json' --data-binary @"$work/body.json" \
    | jq -r '.missing[]' >> "$work/missing"
done

stored=$(curl -sf --max-time 30 "$base/api/runs/$run_id/count" | jq -r '.count')
lost=$(wc -l < "$work/missing" | tr -d ' ')
jq -n --arg run_id "$run_id" --argjson acked "$acked" --argjson stored "$stored" \
  --argjson lost "$lost" --slurpfile missing <(jq -R 'tonumber' "$work/missing") \
  '{run_id: $run_id, acknowledged: $acked, stored_for_run: $stored, lost: $lost, missing_seqs: $missing,
    checked_at: (now | todate)}' > "$out/lost-writes.json"

echo "run $run_id: $acked acknowledged, $stored stored, $lost lost"
# stored can exceed acknowledged: a write that reached the database but whose response was lost
# on the way back is stored but not acknowledged. That's not data loss; the opposite would be.
if (( lost > 0 )); then
  echo "LOST WRITES: $(jq -c '.missing_seqs[:20]' "$out/lost-writes.json") ..." >&2
  exit 1
fi
