#!/usr/bin/env bash
set -uo pipefail
. "$(dirname "$0")/../../00-config/load.sh"
cni=${1:?}; node=${2:?}; out=${3:?}; iv=${4:-15}
[ "$SKRIPSI_ENV" = gcp ] || { echo "sample-pod-net.sh: hanya untuk lingkungan gcp" >&2; exit 1; }
echo "waktu_ms,pod_uid,rx_bytes,rx_packets,rx_drop,tx_bytes,tx_packets,tx_drop" > "$out"
b64=$(base64 -w0 "$(dirname "$0")/pod-net.py")
node_stream "$node" "echo $b64 | base64 -d > /tmp/skripsi-pod-net.py && exec python3 -u /tmp/skripsi-pod-net.py $iv \$TAG" >> "$out"
