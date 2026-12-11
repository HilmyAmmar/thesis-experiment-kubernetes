#!/usr/bin/env bash
set -euo pipefail
. "$(dirname "$0")/../../00-config/load.sh"
docker build -q -t "$NETTOOLS_IMAGE" "$ROOT/05-workload/nettools" >/dev/null
docker run --rm "$NETTOOLS_IMAGE" bash -c 'netperf -V; iperf3 --version | head -1'
echo "image siap: $NETTOOLS_IMAGE"
