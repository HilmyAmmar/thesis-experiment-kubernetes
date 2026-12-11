#!/usr/bin/env bash
set -euo pipefail
export SKRIPSI_S3_BW=1
. "$(dirname "$0")/../../00-config/load.sh"; . "$ROOT/06-scenarios/lib/common.sh"

sesi=abba20; uji=0; hapus=1; yes=0; SK=s5-bandwidth-fairness-gcp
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
  echo "Rencana S5 Bandwidth Fairness Antar-Tenant di GCP (sesi $sesi$([ $uji = 1 ] && echo ', UJI'); data results/raw/$([ $uji = 1 ] && echo "$UJI_DATA" || echo "$SK"); CNI sekarang: $(active_cni calico)):"
  for b in "${blocks[@]}"; do
    read -r c a z <<<"$b"
    extra_c=$([ "$c" = cilium ] && echo " (bandwidthManager=true, CUBIC)" || echo " (QoS TBF+IFB)")
    echo "  - $c$extra_c: instalasi segar -> status.sh --s3 -> s0 -> nettools -> $([ $uji = 1 ] && echo "dry run ($UJI_DATA)" || echo "putaran p$a..p$z (unlim, egress 1500M, ingress 1500M)")"
  done
  [ $hapus = 1 ] && echo "  - akhir: cluster dibangun ulang TANPA CNI" || echo "  - akhir: CNI terakhir dibiarkan terpasang"
  echo "Ganti CNI membangun ulang cluster (semua pod hilang). Jalankan dengan --ya, di dalam tmux."
  exit 0
fi

mkdir -p "$ROOT/logs"; log="$ROOT/logs/s3-full-test-$(date +%Y%m%d-%H%M%S).log"
exec > >(tee -a "$log") 2>&1
S="$ROOT/06-scenarios"; MARK="$ROOT/logs/.blok-aktif-s3"
step() { echo; echo "=== $(date '+%F %T %Z') $*"; }
step "S5 full test mulai: sesi $sesi, uji=$uji, data=$SK, SKRIPSI_S3_BW=$SKRIPSI_S3_BW, log=$log"

block_done() {
  local r; [ $uji = 1 ] && return 1
  for r in $(seq "$2" "$3"); do run_done "$SK" "$1" "p$r" || return 1; done
}

for b in "${blocks[@]}"; do
  read -r c a z <<<"$b"
  if block_done "$c" "$a" "$z"; then step "[$c] p$a..p$z sudah selesai, blok dilewati"; continue; fi
  cur=$(active_cni "$c")
  if [ "$cur" = "$c" ] && [ "$(cat "$MARK" 2>/dev/null)" = "$b" ]; then
    step "[$c] lanjutkan blok di instalasi S5 yang dibuat untuk blok ini"; fresh=0
  else
    if [ "$cur" = none ]; then step "[$c] pasang CNI mode S5 (instalasi segar)"; "$ROOT/03-cni/install.sh" "$c" --s3
    else step "[$c] bangun ulang cluster dari $cur, instalasi segar $c mode S5"; "$ROOT/02-cluster/gcp/switch-cni.sh" "$c" --s3 --ya
    fi
    echo "$b" > "$MARK"; fresh=1
  fi
  step "[$c] gerbang status.sh (mode S5)"; ensure_cluster "$c"; echo "status.sh --s3 $c: LULUS"
  if [ $fresh = 1 ]; then step "[$c] s0 isolasi"; "$S/s0-isolasi/run.sh" "$c"; fi
  step "[$c] image nettools di kedua worker"
  "$ROOT/05-workload/nettools/distribute.sh" "$c"
  if [ $uji = 1 ]; then
    step "[$c] dry run S5"
    "$S/s5-bandwidth-fairness/run.sh" "$c" --uji --data "$UJI_DATA"
  else
    for r in $(seq "$a" "$z"); do
      step "[$c] putaran p$r"
      "$S/s5-bandwidth-fairness/run.sh" "$c" --putaran "$r" --data "$SK"
    done
  fi
done

if [ $hapus = 1 ]; then
  step "akhir: bangun ulang cluster tanpa CNI"; "$ROOT/02-cluster/gcp/switch-cni.sh" none --ya
  rm -f "$MARK"
fi

if [ $uji = 1 ]; then
  step "analisis dry run (cek kode & verifikasi limiter)"
  "$ROOT/.venv/bin/python" "$ROOT/analysis/s5-bandwidth-fairness/analyze.py" --data "$UJI_DATA" \
    --out "$ROOT/results/uji/$UJI_DATA-analisis" --uji \
    && "$ROOT/.venv/bin/python" "$ROOT/analysis/s5-bandwidth-fairness/stats.py" \
    --src "$ROOT/results/uji/$UJI_DATA-analisis" || true
else
  step "analisis"
  "$ROOT/.venv/bin/python" "$ROOT/analysis/s5-bandwidth-fairness/analyze.py" --data "$SK" \
    && "$ROOT/.venv/bin/python" "$ROOT/analysis/s5-bandwidth-fairness/stats.py" --data "$SK" || true
fi
step "S5 full test selesai. Log: $log"
