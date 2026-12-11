#!/usr/bin/env bash
set -uo pipefail
out=${1:?file csv}; iv=${2:-1}
echo "waktu_ms,user,nice,system,idle,iowait,irq,softirq,steal" > "$out"
while true; do
  read -r _ u n s i w q sq st _ < /proc/stat
  echo "$(date +%s%3N),$u,$n,$s,$i,$w,$q,$sq,$st" >> "$out"
  sleep "$iv"
done
