#!/usr/bin/env bash
set -euo pipefail
. "$(dirname "$0")/../00-config/load.sh"
cmd=${1:?create|delete|list}; cni=${2:?calico|cilium}; K="kubectl --context $(kctx "$cni")"
w1=$(node_name "$cni" worker); w2=$(node_name "$cni" worker2)

render() {
  local nn; nn=$(printf %02d "$1")
  local cn=$w1 sn=$w2; [ $(( $1 % 2 )) -eq 0 ] && { cn=$w2; sn=$w1; }
  sed -e "s|__NN__|$nn|g" -e "s|__CLIENT_NODE__|$cn|g" -e "s|__SERVER_NODE__|$sn|g" \
      -e "s|__FORTIO_IMAGE__|$FORTIO_IMAGE|g" -e "s|__PROBE_IMAGE__|$PROBE_IMAGE|g" \
      "$ROOT/04-tenancy/template/tenant.yaml"
  echo "---"
  $K create configmap probe -n "tenant-$nn" --from-file="$ROOT/05-workload/probe/probe.py" --dry-run=client -o yaml
}

case $cmd in
  create)
    n=${3:?N}; t0=$(date +%s.%N)
    for i in $(seq 1 "$n"); do render "$i" | sed -n '1,/^---/p'; done | $K apply -f - >/dev/null
    for i in $(seq 1 "$n"); do
      until $K -n "tenant-$(printf %02d "$i")" get sa default >/dev/null 2>&1; do sleep 0.5; done
    done
    for i in $(seq 1 "$n"); do render "$i"; echo "---"; done | $K apply -f - >/dev/null
    for i in $(seq 1 "$n"); do
      $K -n "tenant-$(printf %02d "$i")" wait --for=condition=Ready pod --all --timeout=300s >/dev/null
    done
    echo "tenant 01..$(printf %02d "$n") Ready"
    echo "READY_SECONDS=$(echo "$(date +%s.%N) - $t0" | bc)" ;;
  delete)
    $K delete ns -l skripsi=tenant --wait=true --timeout=300s >/dev/null 2>&1 || true
    echo "semua tenant dihapus" ;;
  list)
    $K get ns -l skripsi=tenant --no-headers -o custom-columns=NAME:.metadata.name | wc -l ;;
  *) echo "perintah tidak dikenal"; exit 1 ;;
esac
