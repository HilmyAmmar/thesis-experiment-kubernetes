#!/usr/bin/env bash
set -euo pipefail
. "$(dirname "$0")/../../00-config/load.sh"

cmd=${1:?create|start|stop|delete|status}; cni=${2:-}
[ -n "$cni" ] && [[ " $CLUSTERS " != *" $cni "* ]] && { echo "CNI tidak dikenal: $cni"; exit 1; }

ipfile() { echo "$ROOT/02-cluster/kind/.ips-$1"; }
record_ips() { docker network inspect "kind-$1" --format '{{range .Containers}}{{.IPv4Address}} {{.Name}}{{"\n"}}{{end}}' | sed 's|/[0-9]*||' | sort -V | grep . > "$(ipfile "$1")"; }
nodes() { docker ps -a --filter "label=io.x-k8s.kind.cluster=$(cluster_name "$1")" --format '{{.Names}}' | sort; }
exists() { kind get clusters 2>/dev/null | grep -qx "$(cluster_name "$1")"; }

wait_api() {
  local ctx; ctx=$(kctx "$1")
  for _ in $(seq 60); do kubectl --context "$ctx" get --raw /readyz >/dev/null 2>&1 && return 0; sleep 2; done
  echo "API server $1 tidak siap"; return 1
}

case $cmd in
  create)
    if exists "$cni"; then echo "cluster $(cluster_name "$cni") sudah ada"; exit 0; fi
    for o in $CLUSTERS; do [ "$o" != "$cni" ] && exists "$o" && "$0" stop "$o"; done
    KIND_EXPERIMENTAL_DOCKER_NETWORK="kind-$cni" kind create cluster \
      --name "$(cluster_name "$cni")" --image "$KIND_NODE_IMAGE" \
      --config "$ROOT/02-cluster/kind/kind-$cni.yaml" --wait 0s
    wait_api "$cni"; record_ips "$cni"; cat "$(ipfile "$cni")"
    "$0" load-images "$cni" ;;
  load-images)
    for img in "$FORTIO_IMAGE" "$PROBE_IMAGE" "$NETTOOLS_IMAGE"; do
      if [ "$img" = "$NETTOOLS_IMAGE" ]; then
        docker image inspect "$img" >/dev/null 2>&1 || "$ROOT/05-workload/nettools/build.sh"
      else
        docker image inspect "$img" >/dev/null 2>&1 || docker pull -q "$img"
      fi
      kind load docker-image "$img" --name "$(cluster_name "$cni")" >/dev/null && echo "dimuat: $img"
    done ;;
  start)
    for o in $CLUSTERS; do [ "$o" != "$cni" ] && exists "$o" && "$0" stop "$o"; done
    awk '{print $2}' "$(ipfile "$cni")" | while read -r n; do docker start "$n" >/dev/null; done
    wait_api "$cni"
    before=$(cat "$(ipfile "$cni")"); record_ips "$cni"
    [ "$before" = "$(cat "$(ipfile "$cni")")" ] || { echo "PERINGATAN: IP node berubah"; diff <(echo "$before") "$(ipfile "$cni")" || true; }
    if kubectl --context "$(kctx "$cni")" -n kube-system get ds -o name 2>/dev/null | grep -Eq 'cilium|calico' \
       || kubectl --context "$(kctx "$cni")" get ns calico-system >/dev/null 2>&1; then
      kubectl --context "$(kctx "$cni")" wait --for=condition=Ready nodes --all --timeout=180s
      case $cni in
        cilium) kubectl --context "$(kctx "$cni")" -n kube-system rollout status ds/cilium --timeout=300s
                kubectl --context "$(kctx "$cni")" -n kube-system exec ds/cilium -c cilium-agent -- cilium-dbg status --brief >/dev/null 2>&1 \
                  || { sleep 15; kubectl --context "$(kctx "$cni")" -n kube-system exec ds/cilium -c cilium-agent -- cilium-dbg status --brief; } ;;
        calico) kubectl --context "$(kctx "$cni")" -n calico-system rollout status ds/calico-node --timeout=300s
                kubectl --context "$(kctx "$cni")" wait --for=condition=Available tigerastatus/calico --timeout=300s ;;
      esac
      for _ in $(seq 60); do
        notready=$(kubectl --context "$(kctx "$cni")" get pods -A --no-headers 2>/dev/null \
          | awk '$4!="Completed" {split($3,a,"/"); if (a[1]!=a[2] || $4!="Running") print}' | wc -l)
        [ "$notready" -eq 0 ] && break; sleep 3
      done
      [ "$notready" -eq 0 ] || { echo "PERINGATAN: $notready pod sistem belum Ready"; }
    fi
    echo "cluster $cni nyala" ;;
  stop)
    nodes "$cni" | xargs -r docker stop >/dev/null; echo "cluster $cni berhenti" ;;
  delete)
    kind delete cluster --name "$(cluster_name "$cni")" ;;
  nodes)
    kubectl --context "$(kctx "$cni")" get nodes -o wide ;;
  status)
    for c in ${cni:-$CLUSTERS}; do
      if exists "$c"; then
        running=$(docker ps --filter "label=io.x-k8s.kind.cluster=$(cluster_name "$c")" -q | wc -l)
        echo "$c: ada, $running/$(nodes "$c" | wc -l) node nyala"
      else echo "$c: belum dibuat"; fi
    done ;;
  *) echo "perintah tidak dikenal: $cmd"; exit 1 ;;
esac
