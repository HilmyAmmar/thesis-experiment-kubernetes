ROOT="$(cd "$(dirname "${BASH_SOURCE[0]:-$0}")/.." && pwd)"
set -a; . "$ROOT/00-config/versions.env"; . "$ROOT/00-config/cluster.env"; set +a
export PATH="$ROOT/.tools/bin:$PATH"
export TZ=Asia/Jakarta

cluster_name() { echo "${CLUSTER_PREFIX}-$1"; }

kctx() {
  if [ "$SKRIPSI_ENV" = gcp ]; then echo "$GCP_CONTEXT"; else echo "kind-$(cluster_name "$1")"; fi
}

node_name() {
  if [ "$SKRIPSI_ENV" = gcp ]; then echo "${GCP_NODE_PREFIX}-$2"; else echo "$(cluster_name "$1")-$2"; fi
}

node_sh() {
  if [ "$SKRIPSI_ENV" = gcp ]; then
    ssh -n -o BatchMode=yes -o ConnectTimeout=10 "$1" "sudo sh -c $(printf %q "$2")"
  else
    docker exec "$1" sh -c "$2"
  fi
}

node_stream() {
  local node=$1 tag="skripsi-sampler-$$-$RANDOM"
  _ns_stop() { node_sh "$1" "pkill -f '[s]${2#s}'" >/dev/null 2>&1 || true; }
  trap "_ns_stop '$node' '$tag'; exit 0" TERM INT
  node_sh "$node" "TAG=$tag; $2" &
  wait $! || true
  _ns_stop "$node" "$tag"
}

active_cni() {
  local ctx c=0 s=0; ctx=$(kctx "$1")
  kubectl --context "$ctx" -n calico-system get ds calico-node >/dev/null 2>&1 && c=1
  kubectl --context "$ctx" -n kube-system get ds cilium >/dev/null 2>&1 && s=1
  case "$c$s" in 10) echo calico ;; 01) echo cilium ;; 11) echo both ;; *) echo none ;; esac
}

require_cni() {
  [ "$SKRIPSI_ENV" = gcp ] || return 0
  local a; a=$(active_cni "$1")
  [ "$a" = "$1" ] && return 0
  echo "CNI terpasang di cluster: $a, bukan $1 (ganti CNI: 02-cluster/gcp/switch-cni.sh)" >&2
  return 1
}
