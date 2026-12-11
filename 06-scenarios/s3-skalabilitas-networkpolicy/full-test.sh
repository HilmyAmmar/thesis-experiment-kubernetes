#!/usr/bin/env bash
set -euo pipefail
unset SKRIPSI_S3_BW
. "$(dirname "$0")/../../00-config/load.sh"; . "$ROOT/06-scenarios/lib/common.sh"

sesi=abba20; uji=0; hapus=1; yes=0; SK=s3-skalabilitas-networkpolicy-gcp
while [ $# -gt 0 ]; do
  case $1 in
    --sesi) sesi=$2; shift ;;
    --data) SK=$2; shift ;;
    --uji) uji=1 ;;
    --tanpa-hapus) hapus=0 ;;
    --ya) yes=1 ;;
    *) echo "opsi tidak dikenal: $1"; exit 1 ;;
  esac; shift
done
[ "$SKRIPSI_ENV" = gcp ] || { echo "hanya untuk lingkungan gcp"; exit 1; }

case $sesi in
  abba20) blocks=("calico 1 5" "cilium 1 5" "cilium 6 10" "calico 6 10"
                  "calico 11 15" "cilium 11 15" "cilium 16 20" "calico 16 20") ;;
  abba)   blocks=("calico 1 5" "cilium 1 5" "cilium 6 10" "calico 6 10") ;;
  1)      blocks=("calico 1 5" "cilium 1 5") ;;
  2)      blocks=("cilium 6 10" "calico 6 10") ;;
  3)      blocks=("calico 11 15" "cilium 11 15") ;;
  4)      blocks=("cilium 16 20" "calico 16 20") ;;
  *) echo "--sesi abba20|abba|1|2|3|4"; exit 1 ;;
esac
[ $uji = 1 ] && blocks=("calico 1 1" "cilium 1 1")
UJI_DATA="${SK}-uji-$(date +%Y%m%d-%H%M%S)"

if [ $yes = 0 ]; then
  echo "Rencana S3 Skalabilitas NetworkPolicy di GCP (sesi $sesi$([ $uji = 1 ] && echo ', UJI'); data results/raw/$([ $uji = 1 ] && echo "$UJI_DATA" || echo "$SK"); CNI sekarang: $(active_cni calico)):"
  for b in "${blocks[@]}"; do
    read -r c a z <<<"$b"
    echo "  - $c: instalasi segar -> status.sh -> s0 -> cek image -> $([ $uji = 1 ] && echo "dry run N=5,50 ($UJI_DATA)" || echo "putaran p$a..p$z (N=5,10,20,50 bolak-balik)")"
  done
  [ $hapus = 1 ] && echo "  - akhir: cluster dibangun ulang TANPA CNI" || echo "  - akhir: CNI terakhir dibiarkan terpasang"
  echo "Ganti CNI membangun ulang cluster (semua pod hilang). Jalankan dengan --ya, di dalam tmux."
  exit 0
fi

mkdir -p "$ROOT/logs"; log="$ROOT/logs/s1-full-test-$(date +%Y%m%d-%H%M%S).log"
exec > >(tee -a "$log") 2>&1
S="$ROOT/06-scenarios"; MARK="$ROOT/logs/.blok-aktif-s1"
step() { echo; echo "=== $(date '+%F %T %Z') $*"; }
step "S3 full test mulai: sesi $sesi, uji=$uji, data=$SK, log=$log"

ensure_s1_images() {
  local cni=$1 n img ref
  for n in $(node_name "$cni" worker) $(node_name "$cni" worker2); do
    for img in "$FORTIO_IMAGE" "$PROBE_IMAGE"; do
      case $img in
        */*/*) ref=$img ;;
        */*)   ref="docker.io/$img" ;;
        *)     ref="docker.io/library/$img" ;;
      esac
      if node_sh "$n" "ctr -n k8s.io images ls -q | grep -Fxq '$ref'"; then
        echo "$n: $ref sudah ada"
      else
        echo "$n: pulling $ref..."
        node_sh "$n" "ctr -n k8s.io images pull '$ref' >/dev/null"
      fi
    done
  done
}

block_done() {
  local r; [ $uji = 1 ] && return 1
  for r in $(seq "$2" "$3"); do run_done "$SK" "$1" "p$r" || return 1; done
}

for b in "${blocks[@]}"; do
  read -r c a z <<<"$b"
  if block_done "$c" "$a" "$z"; then step "[$c] p$a..p$z sudah selesai, blok dilewati"; continue; fi
  cur=$(active_cni "$c")
  if [ "$cur" = "$c" ] && [ "$(cat "$MARK" 2>/dev/null)" = "$b" ]; then
    step "[$c] lanjutkan blok di instalasi yang dibuat untuk blok ini"; fresh=0
  else
    if [ "$cur" = none ]; then step "[$c] pasang CNI (instalasi segar)"; "$ROOT/03-cni/install.sh" "$c"
    else step "[$c] bangun ulang cluster dari $cur, instalasi segar $c"; "$ROOT/02-cluster/gcp/switch-cni.sh" "$c" --ya
    fi
    echo "$b" > "$MARK"; fresh=1
  fi
  step "[$c] gerbang status.sh"; ensure_cluster "$c"; echo "status.sh $c: LULUS"
  if [ $fresh = 1 ]; then step "[$c] s0 isolasi"; "$S/s0-isolasi/run.sh" "$c"; fi
  step "[$c] pastikan image fortio & probe di kedua worker"
  ensure_s1_images "$c"
  if [ $uji = 1 ]; then
    step "[$c] dry run S3 (N=5 & N=50)"
    "$S/s3-skalabilitas-networkpolicy/run-gcp.sh" "$c" --uji --data "$UJI_DATA"
  else
    for r in $(seq "$a" "$z"); do
      step "[$c] putaran p$r"
      "$S/s3-skalabilitas-networkpolicy/run-gcp.sh" "$c" --putaran "$r" --data "$SK"
    done
  fi
done

if [ $hapus = 1 ]; then
  step "akhir: bangun ulang cluster tanpa CNI"; "$ROOT/02-cluster/gcp/switch-cni.sh" none --ya
  rm -f "$MARK"
fi

if [ $uji = 1 ]; then
  step "analisis dry run (cek kode & verifikasi N=5,50)"
  "$ROOT/.venv/bin/python" "$ROOT/analysis/s3-skalabilitas-networkpolicy/analyze_gcp.py" --data "$UJI_DATA" \
    --out "$ROOT/results/uji/$UJI_DATA-analisis" --uji \
    && "$ROOT/.venv/bin/python" "$ROOT/analysis/s3-skalabilitas-networkpolicy/stats_gcp.py" \
    --src "$ROOT/results/uji/$UJI_DATA-analisis" || true
else
  if [ "$sesi" = abba20 ] || [ "$sesi" = abba ] || [ "$sesi" = 4 ]; then
    step "analisis"
    "$ROOT/.venv/bin/python" "$ROOT/analysis/s3-skalabilitas-networkpolicy/analyze_gcp.py" --data "$SK" \
      && "$ROOT/.venv/bin/python" "$ROOT/analysis/s3-skalabilitas-networkpolicy/stats_gcp.py" --data "$SK" || true
  fi
fi
step "S3 full test selesai. Log: $log"
