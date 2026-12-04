#!/usr/bin/env bash
# Server-side truth for a wave: the ALB's own CloudWatch metrics over the k6 window
# (definition of done #4). A blip on the load-testing laptop can't show up here, and a real
# failure can't hide.
#
#   verify/alb-metrics.sh verify/out/<run_id>            window = the k6 run (+/- 1 minute)
#   verify/alb-metrics.sh <start> <end> <base_url> <dir>  explicit window (ISO 8601, UTC)
#
# Finds the load balancer by the DNS name k6 targeted. Writes alb-metrics.json. Exit 0 only if
# both ELB 5xx and target 5xx are zero. Read-only (cloudwatch get-metric-statistics, elbv2 describe).
set -euo pipefail

if [[ $# -eq 1 ]]; then
  out="$1"
  start=$(date -u -j -v-1M -f '%Y-%m-%dT%H:%M:%SZ' "$(cat "$out/started")" '+%Y-%m-%dT%H:%M:%SZ' 2>/dev/null \
    || date -u -d "$(cat "$out/started") - 1 minute" '+%Y-%m-%dT%H:%M:%SZ')
  end=$(date -u -j -v+1M -f '%Y-%m-%dT%H:%M:%SZ' "$(cat "$out/finished")" '+%Y-%m-%dT%H:%M:%SZ' 2>/dev/null \
    || date -u -d "$(cat "$out/finished") + 1 minute" '+%Y-%m-%dT%H:%M:%SZ')
  base=$(cat "$out/base_url")
else
  start="${1:?start}"; end="${2:?end}"; base="${3:?base_url}"; out="${4:?output dir}"
fi

host=${base#*://}; host=${host%%/*}
lb_arn=$(aws elbv2 describe-load-balancers --query "LoadBalancers[?DNSName=='$host'].LoadBalancerArn | [0]" --output text)
[[ "$lb_arn" == arn:* ]] || { echo "no load balancer with DNS name $host" >&2; exit 2; }
lb_dim=${lb_arn#*:loadbalancer/}   # app/<name>/<id>

now=$(date -u +%s)
end_s=$(date -u -j -f '%Y-%m-%dT%H:%M:%SZ' "$end" +%s 2>/dev/null || date -u -d "$end" +%s)
if (( now - end_s < 300 )); then
  echo "warning: the window ended less than 5 minutes ago; CloudWatch may not have all datapoints yet" >&2
fi

sum_metric() {
  aws cloudwatch get-metric-statistics --namespace AWS/ApplicationELB --metric-name "$1" \
    --dimensions "Name=LoadBalancer,Value=$lb_dim" --start-time "$start" --end-time "$end" \
    --period 60 --statistics Sum --query 'sum(Datapoints[].Sum)' --output text
}
num() { [[ "$1" == None || -z "$1" ]] && echo 0 || printf '%.0f' "$1"; }   # no datapoints = 0

requests=$(num "$(sum_metric RequestCount)")
elb_5xx=$(num "$(sum_metric HTTPCode_ELB_5XX_Count)")
target_5xx=$(num "$(sum_metric HTTPCode_Target_5XX_Count)")
elb_4xx=$(num "$(sum_metric HTTPCode_ELB_4XX_Count)")
conn_errors=$(num "$(sum_metric TargetConnectionErrorCount)")
rejected=$(num "$(sum_metric RejectedConnectionCount)")

jq -n --arg start "$start" --arg end "$end" --arg lb "${lb_dim%/*}" \
  --argjson requests "$requests" --argjson elb_5xx "$elb_5xx" --argjson target_5xx "$target_5xx" \
  --argjson elb_4xx "$elb_4xx" --argjson conn_errors "$conn_errors" --argjson rejected "$rejected" \
  '{window: {start: $start, end: $end}, load_balancer: $lb, request_count: $requests,
    elb_5xx: $elb_5xx, target_5xx: $target_5xx, elb_4xx: $elb_4xx,
    target_connection_errors: $conn_errors, rejected_connections: $rejected,
    checked_at: (now | todate)}' > "$out/alb-metrics.json"

printf '%-26s %s\n' window "$start -> $end" requests "$requests" "ELB 5xx" "$elb_5xx" \
  "target 5xx" "$target_5xx" "ELB 4xx" "$elb_4xx" "target conn errors" "$conn_errors" \
  "rejected connections" "$rejected"
(( elb_5xx == 0 && target_5xx == 0 ))
