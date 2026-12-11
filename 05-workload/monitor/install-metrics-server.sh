#!/usr/bin/env bash
set -euo pipefail
. "$(dirname "$0")/../../00-config/load.sh"
cni=${1:?calico|cilium}; K="kubectl --context $(kctx "$cni")"
if [ "$SKRIPSI_ENV" = kind ]; then "$ROOT/02-cluster/kind/cluster.sh" start "$cni" >/dev/null; fi
sed 's|        - --cert-dir=/tmp|        - --cert-dir=/tmp\n        - --kubelet-insecure-tls|' \
  "$ROOT/05-workload/monitor/metrics-server-$METRICS_SERVER_VERSION.yaml" | $K apply -f - >/dev/null
if [ "$SKRIPSI_ENV" = gcp ]; then
  $K -n kube-system patch deploy metrics-server --type merge -p '{"spec":{"template":{"spec":{
    "nodeSelector":{"node-role.kubernetes.io/control-plane":""},
    "tolerations":[{"key":"node-role.kubernetes.io/control-plane","operator":"Exists","effect":"NoSchedule"}]}}}}' >/dev/null
fi
$K -n kube-system rollout status deploy/metrics-server --timeout=180s
for _ in $(seq 40); do $K top nodes >/dev/null 2>&1 && break; sleep 3; done
$K top nodes
