#!/usr/bin/env bash
set -euo pipefail
. "$(dirname "$0")/../../00-config/load.sh"; . "$ROOT/06-scenarios/lib/common.sh"
. "$ROOT/06-scenarios/s2-online-boutique/config.env"
sesi=abba; uji=0; hapus=1; yes=0; data=s2-online-boutique-v2
while [ $# -gt 0 ]; do
  case $1 in
    --sesi) sesi=$2; shift ;;
    --data) data=$2; shift ;;
    --uji) uji=1 ;;
    --tanpa-hapus) hapus=0 ;;
    --ya) yes=1 ;;
    *) echo "opsi tidak dikenal: $1"; exit 1 ;;
  esac; shift
done
[ "$SKRIPSI_ENV" = gcp ] || { echo "hanya untuk lingkungan gcp"; exit 1; }

case $sesi in
  abba) blocks=("calico 1 5" "cilium 1 5" "cilium 6 10" "calico 6 10") ;;
  abba20) blocks=("calico 1 5" "cilium 1 5" "cilium 6 10" "calico 6 10"
               "calico 11 15" "cilium 11 15" "cilium 16 20" "calico 16 20") ;;
  1)    blocks=("calico 1 5" "cilium 1 5") ;;
  2)    blocks=("cilium 6 10" "calico 6 10") ;;
  *) echo "--sesi abba|abba20|1|2"; exit 1 ;;
esac
extra=(--data "$data")
if [ $uji = 1 ]; then
  case $sesi in abba|abba20) blocks=("calico 1 1" "cilium 1 1") ;; esac
  data="s2-online-boutique-uji-$(date +%Y%m%d-%H%M%S)"; extra=(--uji --data "$data")
fi

if [ $yes = 0 ]; then
  echo "Rencana S2 Kinerja Online Boutique (sesi $sesi$([ $uji = 1 ] && echo ', UJI'); data results/raw/$data; CNI sekarang: $(active_cni calico)):"
  for b in "${blocks[@]}"; do
    read -r c a z <<<"$b"
    echo "  - $c: instalasi segar (bangun ulang cluster kalau sudah ada CNI) -> status.sh -> s0 -> pre-pull -> putaran p$a..p$z ($([ $uji = 1 ] && echo '30 s' || echo "$OB_USERS user/tenant, ${OB_WARMUP} s + ${OB_DURATION} s"), $OB_TENANTS tenant)"
  done
  [ $hapus = 1 ] && echo "  - akhir: cluster dibangun ulang TANPA CNI" || echo "  - akhir: CNI terakhir dibiarkan terpasang"
  echo "  - analisis: analysis/s2-online-boutique/analyze.py --data $data"
  echo "Ganti CNI membangun ulang cluster (semua pod hilang). Jalankan dengan --ya, di dalam tmux."
  exit 0
fi

mkdir -p "$ROOT/logs"; log="$ROOT/logs/full-test-$(date +%Y%m%d-%H%M%S).log"
exec > >(tee -a "$log") 2>&1
S="$ROOT/06-scenarios"
step() { echo; echo "=== $(date '+%F %T %Z') $*"; }
step "full test mulai: sesi $sesi, uji=$uji, data $data, log $log"

block_done() {
  local r; [ $uji = 1 ] && return 1
  for r in $(seq "$2" "$3"); do run_done "$data" "$1" "p$r" || return 1; done
}

for b in "${blocks[@]}"; do
  read -r c a z <<<"$b"
  if block_done "$c" "$a" "$z"; then step "[$c] p$a..p$z sudah selesai, blok dilewati"; continue; fi
  cur=$(active_cni "$c")
  if [ "$cur" = "$c" ] && [ "$(cat "$ROOT/logs/.blok-aktif" 2>/dev/null)" = "$b" ]; then
    step "[$c] lanjutkan blok p$a..p$z di instalasi yang dibuat untuk blok ini"; fresh=0
  else
    if [ "$cur" = none ]; then step "[$c] pasang CNI (instalasi segar)"; "$ROOT/03-cni/install.sh" "$c"
    else step "[$c] bangun ulang cluster dari $cur, instalasi segar $c"; "$ROOT/02-cluster/gcp/switch-cni.sh" "$c" --ya
    fi
    echo "$b" > "$ROOT/logs/.blok-aktif"; fresh=1
  fi
  step "[$c] gerbang status.sh";  ensure_cluster "$c"; echo "status.sh $c: LULUS"
  if [ $fresh = 1 ] || [ ! -f "$ROOT/logs/.s0-ok-$c" ]; then
    step "[$c] s0 isolasi";  "$S/s0-isolasi/run.sh" "$c"; touch "$ROOT/logs/.s0-ok-$c"
  fi
  step "[$c] pre-pull image";  pp=$("$S/s2-online-boutique/prepull.sh" "$c")
  echo "image baru ditarik: $(grep -vc ': ada ' <<<"$pp" || true) (sisanya sudah ada di node)"
  step "[$c] S2 Online Boutique p$a..p$z"
  "$S/s2-online-boutique/run.sh" "$c" --putaran "$a..$z" "${extra[@]}"
done

if [ $hapus = 1 ]; then
  step "akhir: bangun ulang cluster tanpa CNI"; "$ROOT/02-cluster/gcp/switch-cni.sh" none --ya
  rm -f "$ROOT"/logs/.s0-ok-* "$ROOT/logs/.blok-aktif"
fi
step "analisis"; "$ROOT/.venv/bin/python" "$ROOT/analysis/s2-online-boutique/analyze.py" --data "$data" || true
"$ROOT/.venv/bin/python" "$ROOT/analysis/s2-online-boutique/stats.py" --data "$data" || true
step "S2 full test selesai. Data: results/raw/$data, hasil: results/processed/$data, log: $log"
