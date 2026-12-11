#!/usr/bin/env bash
set -euo pipefail
. "$(dirname "$0")/../../00-config/load.sh"; . "$ROOT/06-scenarios/lib/common.sh"
cni=${1:?calico|cilium}; shift
. "$ROOT/06-scenarios/s2-online-boutique/config.env"
. "$ROOT/06-scenarios/s2-online-boutique/lib.sh"

rounds="1..$OB_ROUNDS"; users=$OB_USERS; dur=$OB_DURATION; warm=$OB_WARMUP; ten=$OB_TENANTS
data=s2-online-boutique; label=p; hapus=0
while [ $# -gt 0 ]; do
  case $1 in
    --putaran) rounds=$2; shift ;;
    --users) users=$2; shift ;;
    --durasi) dur=$2; shift ;;
    --pemanasan) warm=$2; shift ;;
    --tenant) ten=$2; shift ;;
    --data) data=$2; shift ;;
    --label) label=$2; shift ;;
    --uji) rounds=1; users=5; dur=30; warm=10; ten=3; data=s2-online-boutique-uji ;;
    --hapus) hapus=1 ;;
    *) echo "opsi tidak dikenal: $1"; exit 1 ;;
  esac; shift
done
case $rounds in *..*) seq_rounds=$(seq "${rounds%..*}" "${rounds#*..}") ;; *) seq_rounds=$(seq 1 "$rounds") ;; esac

ensure_cluster "$cni"
base="$ROOT/results/raw/$data/$cni"; mkdir -p "$base"; ts=$(date +%Y%m%d-%H%M%S)
echo "[$(date '+%T')] deploy $ten tenant Online Boutique ($cni)"
ob_deploy "$ten" | tee "$base/deploy-$ts.txt"
ob_snapshot "$base/pods-$ts.txt"
echo "[$(date '+%T')] cek isolasi antar tenant"
ob_isolation "$ten" "$base/isolasi-$ts.csv" || { echo "ISOLASI GAGAL, lihat $base/isolasi-$ts.csv"; exit 1; }

w1=$(node_name "$cni" worker); w2=$(node_name "$cni" worker2)
for p in $seq_rounds; do
  lab="$label$p"; [ "$label" = p ] || lab="$label"
  if run_done "$data" "$cni" "$lab"; then echo "putaran $lab sudah selesai, dilewati"; continue; fi
  dir=$(new_run "$data" "$cni" "$lab")
  {
    echo "tenant     : $ten (ob-01..ob-$(nn "$ten")), 1 salinan Online Boutique $(sed -n 's/^OB_VERSION=//p' "$OBDIR/images.env") per tenant"
    echo "beban      : Locust 2.43.0 (image loadgenerator upstream), $users user per tenant, wait 1-10 s (locustfile upstream)"
    echo "durasi     : ramp/pemanasan $warm s (user dinaikkan bertahap, statistik di-reset) + ukur $dur s, semua tenant serentak"
    echo "penempatan : grup X/Y (render.py); ganjil X=$w1 Y=$w2, genap dibalik"
    echo "images.env : sha256 $(sha256sum "$OBDIR/images.env" | cut -c1-16)"
  } >> "$dir/meta.txt"
  ob_snapshot "$dir/pods-before.txt"
  "$ROOT/05-workload/monitor/sample-agents.sh" "$cni" "$dir/agents.csv" 15 semua & s1=$!
  "$ROOT/05-workload/monitor/sample-pods.sh" "$cni" "$dir/pods.csv" '^ob-' 15 & s2=$!
  "$ROOT/05-workload/monitor/sample-node-cpu.sh" "$cni" "$w1" "$dir/cpu-$w1.csv" 1 & s3=$!
  "$ROOT/05-workload/monitor/sample-node-cpu.sh" "$cni" "$w2" "$dir/cpu-$w2.csv" 1 & s4=$!
  snet=()
  if [ "$SKRIPSI_ENV" = gcp ]; then
    for w in "$w1" "$w2"; do
      "$ROOT/05-workload/monitor/sample-node-net.sh" "$cni" "$w" "$dir/net-$w.csv" 1 & snet+=($!)
      "$ROOT/05-workload/monitor/sample-pod-net.sh" "$cni" "$w" "$dir/podnet-$w.csv" 15 & snet+=($!)
    done
  fi
  echo "[$(date '+%T')] $cni $lab: ramp $warm s + ukur $dur s"
  ok=1; ob_load "$ten" "$users" "$warm" "$dur" "$lab" "$dir" || ok=0
  t_end=$(date +%s%3N)
  echo "mulai ukur : $(( $(cat "$dir/.t_apply") + (warm + 5) * 1000 ))" >> "$dir/meta.txt"
  echo "akhir ukur : $t_end" >> "$dir/meta.txt"
  bg_stop $s1 $s2 $s3 $s4 "${snet[@]}"
  ob_snapshot "$dir/pods-after.txt"
  [ $ok = 1 ] || { echo "beban putaran $lab tidak selesai, putaran tidak ditandai DONE"; exit 1; }
  if ! "$PY" "$ROOT/analysis/s2-online-boutique/analyze.py" --cek "$dir"; then
    echo "output Locust putaran $lab tidak valid (lihat $dir/tNN/job.log), putaran tidak ditandai DONE"; exit 1
  fi
  if ! diff <(awk '{print $1, $2, $5}' "$dir/pods-before.txt") <(awk '{print $1, $2, $5}' "$dir/pods-after.txt") >/dev/null; then
    echo "peringatan  : ada pod restart selama putaran" | tee -a "$dir/meta.txt"
  fi
  finish_run "$dir"
  "$PY" "$ROOT/analysis/s2-online-boutique/analyze.py" --ringkas "$dir" || true
done
[ $hapus = 1 ] && ob_delete
echo "[$(date '+%T')] selesai: $base"
