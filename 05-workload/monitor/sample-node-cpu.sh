#!/usr/bin/env bash
set -uo pipefail
. "$(dirname "$0")/../../00-config/load.sh"
cni=${1:?}; node=${2:?}; out=${3:?}; iv=${4:-1}
echo "waktu_ms,user,nice,system,idle,iowait,irq,softirq,steal,ncpu" > "$out"
node_stream "$node" "n=\$(nproc); while true; do read -r _ u ni s i w q sq st _ < /proc/stat; echo \"\$(date +%s%3N),\$u,\$ni,\$s,\$i,\$w,\$q,\$sq,\$st,\$n\"; sleep $iv; done" >> "$out"
