#!/usr/bin/env bash
set -euo pipefail
unset SKRIPSI_S3_BW
. "$(dirname "$0")/../../00-config/load.sh"; . "$ROOT/06-scenarios/lib/common.sh"
sesi=abba20; uji=0; kal=0; hapus=1; yes=0
while [ $# -gt 0 ]; do
  case $1 in
    --sesi) sesi=$2; shift ;;
    --uji) uji=1 ;;
    --kalibrasi) kal=1 ;;
    --tanpa-hapus) hapus=0 ;;
    --ya) yes=1 ;;
    *) echo "opsi tidak dikenal: $1"; exit 1 ;;
  esac; shift
done
[ "$SKRIPSI_ENV" = gcp ] || { echo "hanya untuk lingkungan gcp"; exit 1; }
SK=s1-jaringan-single-tenant-gcp; KAL="$ROOT/results/raw/$SK/kalibrasi.env"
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
[ $uji = 1 ] || [ $kal = 1 ] && blocks=("calico 0 0" "cilium 0 0")
UJI_DATA="s1-jaringan-single-tenant-gcp-uji-$(date +%Y%m%d-%H%M%S)"

block_done() {
  local r; [ $uji = 1 ] || [ $kal = 1 ] && return 1
  for r in $(seq "$2" "$3"); do run_done "$SK" "$1" "p$r" || return 1; done
}

what() {
  local a=$2 z=$3 w=()
  [ $uji = 1 ] && w+=("dry run (data $UJI_DATA)")
  [ $kal = 1 ] && w+=("kalibrasi J2")
  [ ${#w[@]} = 0 ] && w+=("putaran p$a..p$z")
  local out="${w[0]}" i; for i in "${w[@]:1}"; do out="$out + $i"; done; echo "$out"
}

if [ $yes = 0 ]; then
  echo "Rencana S1 Kinerja Jaringan Single-Tenant di GCP (sesi $sesi; data results/raw/$SK; CNI sekarang: $(active_cni calico)):"
  for b in "${blocks[@]}"; do
    read -r c a z <<<"$b"
    if block_done "$c" "$a" "$z"; then
      echo "  - $c: putaran p$a..p$z (SUDAH SELESAI -> dilewati)"
    else
      echo "  - $c: instalasi segar -> status.sh -> s0 -> image nettools/fortio -> $(what "$c" "$a" "$z")"
    fi
  done
  [ $kal = 1 ] && echo "  - tulis $KAL (Q dan B = 50% dari maksimum terkecil kedua CNI di J2)"
  [ $uji = 0 ] && [ $kal = 0 ] && { [ -f "$KAL" ] && echo "  - beban: $(grep -E '^(Q|B)=' "$KAL" | paste -sd' ')" || echo "  - PERINGATAN: $KAL belum ada, jalankan --kalibrasi dulu"; }
  [ $hapus = 1 ] && echo "  - akhir: cluster dibangun ulang TANPA CNI" || echo "  - akhir: CNI terakhir dibiarkan terpasang"
  echo "Ganti CNI membangun ulang cluster (semua pod hilang). Jalankan dengan --ya, di dalam tmux."
  exit 0
fi
if [ $uji = 0 ] && [ $kal = 0 ] && [ ! -f "$KAL" ]; then echo "kalibrasi belum ada: $KAL (jalankan --kalibrasi)"; exit 1; fi

mkdir -p "$ROOT/logs"; log="$ROOT/logs/e2e-full-test-$(date +%Y%m%d-%H%M%S).log"
exec > >(tee -a "$log") 2>&1
S="$ROOT/06-scenarios"; MARK="$ROOT/logs/.blok-aktif-e2e"
step() { echo; echo "=== $(date '+%F %T %Z') $*"; }
step "S1 full test mulai: sesi $sesi, uji=$uji, kalibrasi=$kal, log $log"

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
  step "[$c] image nettools dan fortio di kedua worker"
  "$ROOT/05-workload/nettools/distribute.sh" "$c"
  for w in $(node_name "$c" worker) $(node_name "$c" worker2); do
    node_sh "$w" "ctr -n k8s.io images ls -q | grep -qxF 'docker.io/$FORTIO_IMAGE' || ctr -n k8s.io images pull 'docker.io/$FORTIO_IMAGE' >/dev/null"
  done
  if [ $uji = 1 ]; then step "[$c] dry run"; "$S/s1-jaringan-single-tenant/run.sh" "$c" --uji --data "$UJI_DATA"; fi
  if [ $kal = 1 ]; then step "[$c] kalibrasi"; "$S/s1-jaringan-single-tenant/run.sh" "$c" --kalibrasi --data "$SK"; fi
  if [ $uji = 0 ] && [ $kal = 0 ]; then
    for r in $(seq "$a" "$z"); do step "[$c] putaran p$r"; "$S/s1-jaringan-single-tenant/run.sh" "$c" --putaran "$r" --data "$SK"; done
  fi
done

if [ $kal = 1 ]; then
  step "tulis $KAL"
  "$ROOT/.venv/bin/python" - "$ROOT/results/raw/$SK" > "$KAL" <<'PY'
import glob, sys
v = {}
for c in ("calico", "cilium"):
    f = sorted(glob.glob(f"{sys.argv[1]}/{c}/*-kalibrasi/kalibrasi.txt"))[-1]
    v[c] = dict(l.strip().split("=") for l in open(f) if "=" in l)
q = min(float(v[c]["QPS_MAKS"]) for c in v)
b = min(float(v[c]["UDP_MAKS_BPS"]) for c in v)
print("# S1 GCP calibration: 50% of the lower maximum of the two CNIs on J2")
for c in v:
    print(f"# {c}: QPS_MAKS={v[c]['QPS_MAKS']} UDP_MAKS_BPS={v[c]['UDP_MAKS_BPS']}")
print(f"Q={int(q * 0.5)}")
print(f"B={int(b * 0.5)}")
PY
  cat "$KAL"
fi

if [ $hapus = 1 ]; then
  step "akhir: bangun ulang cluster tanpa CNI"; "$ROOT/02-cluster/gcp/switch-cni.sh" none --ya
  rm -f "$MARK"
fi
if [ $uji = 1 ]; then
  step "analisis dry run (cek kode, bukan hasil)"
  "$ROOT/.venv/bin/python" "$ROOT/analysis/s1-jaringan-single-tenant/summarize.py" --raw "results/raw/$UJI_DATA" --uji \
    --out "results/uji/$UJI_DATA-analisis" || true
elif [ $kal = 0 ]; then
  step "analisis"
  "$ROOT/.venv/bin/python" "$ROOT/analysis/s1-jaringan-single-tenant/summarize.py" && "$ROOT/.venv/bin/python" "$ROOT/analysis/s1-jaringan-single-tenant/charts.py" \
    && "$ROOT/.venv/bin/python" "$ROOT/analysis/s1-jaringan-single-tenant/host_check.py" || true
fi
step "S1 full test selesai. Log: $log"
