#!/usr/bin/env bash
set -euo pipefail
. "$(dirname "$0")/../../00-config/load.sh"
cni=${1:?calico|cilium}
[ "$SKRIPSI_ENV" = gcp ] || { echo "hanya untuk gcp (kind: cluster.sh load-images)"; exit 1; }
docker image inspect "$NETTOOLS_IMAGE" >/dev/null 2>&1 || "$ROOT/05-workload/nettools/build.sh"
id=$(docker image inspect -f '{{.Id}}' "$NETTOOLS_IMAGE")
ref="docker.io/$NETTOOLS_IMAGE"
for w in $(node_name "$cni" worker) $(node_name "$cni" worker2); do
  mark="$ROOT/results/.nettools-$w"
  if node_sh "$w" "ctr -n k8s.io images ls -q | grep -qxF '$ref'" && [ "$(cat "$mark" 2>/dev/null)" = "$id" ]; then
    echo "$w: $ref sudah ada (image $id)"; continue
  fi
  docker save "$NETTOOLS_IMAGE" | ssh -o BatchMode=yes "$w" "sudo ctr -n k8s.io images import -" >/dev/null
  node_sh "$w" "ctr -n k8s.io images ls -q | grep -qxF '$ref'" || { echo "$w: impor gagal"; exit 1; }
  echo "$id" > "$mark"
  echo "$w: $ref dikirim (image $id)"
done
