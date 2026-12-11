#!/usr/bin/env bash
set -uo pipefail
. "$(dirname "$0")/../../00-config/load.sh"
cni=${1:?}; out=${2:?}; iv=${3:-15}; mode=${4:-agent}; K="kubectl --context $(kctx "$cni")"
case $cni in
  calico) sel=( "-n calico-system -l k8s-app=calico-node" )
          [ "$mode" = semua ] && sel=( "-n calico-system" "-n tigera-operator" ) ;;
  cilium) sel=( "-n kube-system -l k8s-app=cilium" "-n kube-system -l k8s-app=cilium-envoy" )
          [ "$mode" = semua ] && sel+=( "-n kube-system -l io.cilium/app=operator" ) ;;
esac
echo "waktu_ms,pod,node,cpu_m,mem_mi" > "$out"
while true; do
  t=$(date +%s%3N)
  for s in "${sel[@]}"; do
    join -j1 <($K top pod $s --no-headers 2>/dev/null | awk '{gsub("m","",$2); gsub("Mi","",$3); print $1, $2, $3}' | sort) \
             <($K get pod $s --no-headers -o custom-columns=N:.metadata.name,NODE:.spec.nodeName | sort) \
      | awk -v t="$t" '{print t "," $1 "," $4 "," $2 "," $3}' >> "$out"
  done
  sleep "$iv"
done
