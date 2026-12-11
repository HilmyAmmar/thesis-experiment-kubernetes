
new_run() {
  local sk=$1 cni=$2 label=${3:-run} dir
  dir="$ROOT/results/raw/$sk/$cni/$(date +%Y%m%d-%H%M%S)-$label"
  mkdir -p "$dir"
  {
    echo "skenario   : $sk"
    echo "cni        : $cni"
    echo "label      : $label"
    echo "mulai      : $(date '+%F %T %Z')"
    echo "lingkungan : $SKRIPSI_ENV"
    git -C "$ROOT" rev-parse --git-dir >/dev/null 2>&1 && \
      echo "git commit : $(git -C "$ROOT" rev-parse --short HEAD 2>/dev/null)$(git -C "$ROOT" diff --quiet 2>/dev/null || echo ' (+perubahan belum di-commit)')"
    if [ "$SKRIPSI_ENV" = gcp ]; then
      echo "runner     : $(hostname), $(uname -r)"
      echo "k8s        : $K8S_VERSION (kubeadm, tanpa kube-proxy), context $(kctx "$cni")"
      local n
      for n in $(node_name "$cni" control-plane) $(node_name "$cni" worker) $(node_name "$cni" worker2); do
        echo "node       : $n | $(node_sh "$n" 'M=http://metadata.google.internal/computeMetadata/v1/instance; H="Metadata-Flavor: Google"; echo "$(curl -s -H "$H" $M/machine-type | sed "s|.*/||") $(curl -s -H "$H" $M/zone | sed "s|.*/||") | $(nproc) vCPU | $(lscpu | sed -n "s/^Model name: *//p") | kernel $(uname -r)"' 2>/dev/null)"
      done
    else
      echo "host       : $(uname -r), $(nproc) core, RAM $(free -h | awk '/Mem/{print $2}')"
      echo "kind/k8s   : $KIND_VERSION / $K8S_VERSION"
    fi
    echo "calico     : $CALICO_VERSION | cilium: $CILIUM_VERSION"
    echo "image      : $FORTIO_IMAGE, $PROBE_IMAGE"
    echo "probe      : interval ${PROBE_INTERVAL_MS} ms, timeout ${PROBE_TIMEOUT_MS} ms"
  } > "$dir/meta.txt"
  echo "$dir"
}

finish_run() { echo "selesai    : $(date '+%F %T %Z')" >> "$1/meta.txt"; touch "$1/DONE"; }

run_done() { compgen -G "$ROOT/results/raw/$1/$2/*-$3/DONE" >/dev/null; }

ensure_cluster() {
  if [ "$SKRIPSI_ENV" = gcp ]; then
    require_cni "$1" || return 1
  else
    "$ROOT/02-cluster/kind/cluster.sh" start "$1" >/dev/null
  fi
  local i
  for i in 1 2 3 4 5 6; do
    "$ROOT/03-cni/verify/status.sh" "$1" >/dev/null && return 0
    sleep 15
  done
  echo "verifikasi CNI $1 GAGAL 6x, lihat results/cni-facts-$1.txt"; return 1
}

now_ms() { date +%s%3N; }
