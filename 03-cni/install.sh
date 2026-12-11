#!/usr/bin/env bash
set -euo pipefail
. "$(dirname "$0")/../00-config/load.sh"
cni=${1:?calico|cilium}; shift
[ "${1:-}" = "--s3" ] && export SKRIPSI_S3_BW=1
ctx=$(kctx "$cni"); K="kubectl --context $ctx"
D="$ROOT/03-cni/$cni"

if [ "$SKRIPSI_ENV" = gcp ]; then
  a=$(active_cni "$cni")
  case $a in none|"$cni") ;; *) echo "cluster masih memakai CNI '$a'; ganti CNI dulu (02-cluster/gcp/switch-cni.sh)"; exit 1 ;; esac
fi

if [ "$SKRIPSI_ENV" = gcp ]; then
  cp_ip=$($K get node "$(node_name "$cni" control-plane)" -o jsonpath='{.status.addresses[?(@.type=="InternalIP")].address}')
else
  cp_ip=$(docker inspect -f '{{range .NetworkSettings.Networks}}{{.IPAddress}}{{end}}' "$(cluster_name "$cni")-control-plane")
fi
[ -n "$cp_ip" ] || { echo "IP control plane tidak ditemukan"; exit 1; }

case $cni in
  calico)
    $K apply --server-side --force-conflicts -f "$D/operator-crds.yaml" >/dev/null
    $K create namespace tigera-operator --dry-run=client -o yaml | $K apply -f - >/dev/null
    $K -n tigera-operator create configmap kubernetes-services-endpoint \
      --from-literal=KUBERNETES_SERVICE_HOST="$cp_ip" \
      --from-literal=KUBERNETES_SERVICE_PORT=6443 --dry-run=client -o yaml | $K apply -f -
    $K apply --server-side --force-conflicts -f "$D/tigera-operator.yaml" >/dev/null
    $K -n tigera-operator rollout status deploy/tigera-operator --timeout=300s
    $K apply -f "$D/installation.yaml"
    echo "menunggu Calico siap..."
    for _ in $(seq 90); do
      $K get tigerastatus calico -o jsonpath='{.status.conditions[?(@.type=="Available")].status}' 2>/dev/null | grep -q True && break
      sleep 5
    done
    $K wait --for=condition=Available tigerastatus/calico --timeout=60s
    $K patch felixconfiguration default --type merge --patch-file "$D/felix-patch.yaml" ;;
  cilium)
    if [ "$SKRIPSI_ENV" = gcp ]; then cp_host=$cp_ip; else cp_host="$(cluster_name cilium)-control-plane"; fi
    helm repo add cilium https://helm.cilium.io/ >/dev/null 2>&1 || true
    helm repo update cilium >/dev/null
    bw_args=()
    [ "${SKRIPSI_S3_BW:-0}" = 1 ] && bw_args=(--set bandwidthManager.enabled=true --set bandwidthManager.bbr=false)
    helm upgrade --install cilium cilium/cilium --version "$CILIUM_VERSION" \
      --kube-context "$ctx" --namespace kube-system \
      -f "$D/values.yaml" \
      --set k8sServiceHost="$cp_host" --set k8sServicePort=6443 --set MTU="$UNDERLAY_MTU" "${bw_args[@]}"
    $K -n kube-system rollout status ds/cilium --timeout=600s
    $K -n kube-system rollout status deploy/cilium-operator --timeout=300s ;;
esac
$K wait --for=condition=Ready nodes --all --timeout=300s

if [ "$SKRIPSI_ENV" = gcp ]; then
  $K -n kube-system patch deploy coredns --type merge \
    -p '{"spec":{"template":{"spec":{"nodeSelector":{"node-role.kubernetes.io/control-plane":""}}}}}' >/dev/null
  $K -n kube-system rollout status deploy/coredns --timeout=180s
  "$ROOT/05-workload/monitor/install-metrics-server.sh" "$cni"
fi
$K get nodes
$K get pods -A -o wide
