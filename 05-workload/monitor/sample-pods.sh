#!/usr/bin/env bash
set -uo pipefail
. "$(dirname "$0")/../../00-config/load.sh"
cni=${1:?}; out=${2:?}; re=${3:?}; iv=${4:-15}; K="kubectl --context $(kctx "$cni")"
echo "waktu_ms,namespace,pod,cpu_m,mem_mi" > "$out"
while true; do
  t=$(date +%s%3N)
  $K top pod -A --no-headers 2>/dev/null \
    | awk -v t="$t" -v re="$re" '$1 ~ re {gsub("m","",$3); gsub("Mi","",$4); print t "," $1 "," $2 "," $3 "," $4}' >> "$out"
  sleep "$iv"
done
