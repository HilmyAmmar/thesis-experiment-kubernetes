#!/usr/bin/env bash
set -uo pipefail
. "$(dirname "$0")/../../00-config/load.sh"
cni=${1:?}; node=${2:?}; out=${3:?}; iv=${4:-1}
echo "waktu_ms,iface,rx_bytes,rx_packets,rx_drop,tx_bytes,tx_packets,tx_drop" > "$out"
read -r -d '' loop <<'S'
while true; do
  t=$(date +%s%3N)
  sed 's/:/ /' /proc/net/dev | awk -v t="$t" '$1 ~ /^(ens|eth|vxlan|cilium_vxlan)/ {print t","$1","$2","$3","$5","$10","$11","$13}'
  sleep "$IV"
done
S
node_stream "$node" "IV=$iv; $loop" >> "$out"
