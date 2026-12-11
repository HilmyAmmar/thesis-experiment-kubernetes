#!/usr/bin/env bash
set -euo pipefail
export SKRIPSI_S3_BW=1
. "$(dirname "$0")/../../00-config/load.sh"; . "$ROOT/06-scenarios/lib/common.sh"

cni=${1:?calico|cilium}; shift
mode=putaran; k=""
if [ "$SKRIPSI_ENV" = gcp ]; then SK=s5-bandwidth-fairness-gcp; else SK=s5-bandwidth-fairness; fi
while [ $# -gt 0 ]; do
  case $1 in
    --putaran) k=${2:?}; shift 2 ;;
    --uji) mode=uji; shift ;;
    --data) SK=${2:?}; shift 2 ;;
    *) echo "opsi tidak dikenal: $1"; exit 1 ;;
  esac
done

K="kubectl --context $(kctx "$cni")"
w1=$(node_name "$cni" worker); w2=$(node_name "$cni" worker2)
TENANTS=(01 02 03 04)
CONDITIONS=(unlim egress ingress)
BW_LIMIT="1500M"
TARGET_BPS=1500000000

OMIT=10; DUR=30; PAUSE=5
[ "$mode" = uji ] && { OMIT=6; DUR=8; PAUSE=2; }
TOT=$((OMIT + DUR))

case $mode in
  putaran)
    [ -n "$k" ] || { echo "--putaran <k> wajib"; exit 1; }
    label="p$k"
    if run_done "$SK" "$cni" "$label"; then echo "$SK $cni $label sudah selesai, dilewati"; exit 0; fi ;;
  uji)
    label=uji ;;
esac

ensure_cluster "$cni"
$K top nodes >/dev/null 2>&1 || "$ROOT/05-workload/monitor/install-metrics-server.sh" "$cni" >/dev/null
dir=$(new_run "$SK" "$cni" "$label")
mkdir -p "$dir/raw"
echo "$SK $cni $label -> $dir"

{
  echo "mode       : $mode"
  echo "tenant     : 4 (tenant-01 -P 8 agresif; tenant-02..04 -P 1 normal), klien $w1 -> server $w2"
  echo "limit      : $BW_LIMIT ($TARGET_BPS bit/s) per pod pada kondisi egress & ingress"
  echo "durasi     : omit ${OMIT}s + ukur ${DUR}s (total iperf3 ${TOT}s), jeda ${PAUSE}s"
  echo "s3_bw_mode : SKRIPSI_S3_BW=$SKRIPSI_S3_BW"
  echo "nettools   : $NETTOOLS_IMAGE ($(docker image inspect -f '{{.Id}}' "$NETTOOLS_IMAGE" 2>/dev/null || echo unknown))"
  echo "coredns    : $($K -n kube-system get pod -l k8s-app=kube-dns -o jsonpath='{range .items[*]}{.spec.nodeName} {end}')"
  sysctl_q='echo "default_qdisc=$(sysctl -n net.core.default_qdisc) cc=$(sysctl -n net.ipv4.tcp_congestion_control)"'
  if [ "$SKRIPSI_ENV" = gcp ]; then
    for n in "$w1" "$w2"; do echo "sysctl $n: $(node_sh "$n" "$sysctl_q")"; done
  fi
} >> "$dir/meta.txt"

delete_tenants() {
  $K delete ns tenant-01 tenant-02 tenant-03 tenant-04 --wait=true --ignore-not-found >/dev/null 2>&1 || true
}

cleanup() {
  local p
  for p in ${SA:-} ${SC1:-} ${SC2:-} ${SN1:-} ${SN2:-} ${PIDS[@]:-}; do
    [ -n "${p:-}" ] || continue
    pkill -P "$p" 2>/dev/null || true
    kill "$p" 2>/dev/null || true
  done
  delete_tenants
}
trap cleanup EXIT

tcp_probe() {
  if $K -n "$1" exec client -c nettools -- timeout 1 bash -c "exec 3<>/dev/tcp/$2/$3" >/dev/null 2>&1; then
    echo ok
  else
    echo fail
  fi
}

declare -A SVC

deploy_condition() {
  local cond=$1 canno="{}" sanno="{}" mf="$dir/manifest-$cond.yaml" nn i all_ok
  case $cond in
    unlim)   ;;
    egress)  canno="{\"kubernetes.io/egress-bandwidth\": \"$BW_LIMIT\"}" ;;
    ingress) sanno="{\"kubernetes.io/ingress-bandwidth\": \"$BW_LIMIT\"}" ;;
    *) echo "kondisi tidak dikenal: $cond"; exit 1 ;;
  esac

  delete_tenants
  : > "$mf"
  for nn in "${TENANTS[@]}"; do
    $K create namespace "tenant-$nn" --dry-run=client -o yaml | $K apply -f - >/dev/null
    sed -e "s|__NN__|$nn|g" -e "s|__W1__|$w1|g" -e "s|__W2__|$w2|g" \
        -e "s|__NETTOOLS__|$NETTOOLS_IMAGE|g" \
        -e "s|__CLIENT_ANNO__|$canno|g" -e "s|__SERVER_ANNO__|$sanno|g" \
        "$ROOT/06-scenarios/s5-bandwidth-fairness/manifests/tenant-s3.yaml" >> "$mf"
    echo "---" >> "$mf"
  done
  for nn in "${TENANTS[@]}"; do
    until $K -n "tenant-$nn" get sa default >/dev/null 2>&1; do sleep 0.5; done
  done
  $K apply -f "$mf" >/dev/null
  for nn in "${TENANTS[@]}"; do
    $K -n "tenant-$nn" wait --for=condition=Ready pod --all --timeout=180s >/dev/null
    SVC[$nn]=$($K -n "tenant-$nn" get svc server -o jsonpath='{.spec.clusterIP}')
  done

  for i in $(seq 1 30); do
    all_ok=1
    for nn in "${TENANTS[@]}"; do
      [ "$(tcp_probe "tenant-$nn" "${SVC[$nn]}" 5201)" = ok ] || { all_ok=0; break; }
    done
    [ $all_ok = 1 ] && break
    sleep 1
  done
  [ "$all_ok" = 1 ] || { echo "GAGAL: Service belum siap pada kondisi $cond"; exit 1; }

  local c12 c23 c34 c41 st=OK
  c12=$(tcp_probe tenant-01 "${SVC[02]}" 5201)
  c23=$(tcp_probe tenant-02 "${SVC[03]}" 5201)
  c34=$(tcp_probe tenant-03 "${SVC[04]}" 5201)
  c41=$(tcp_probe tenant-04 "${SVC[01]}" 5201)
  { [ "$c12" = fail ] && [ "$c23" = fail ] && [ "$c34" = fail ] && [ "$c41" = fail ]; } || st=GAGAL
  echo "$cond,ok,$c12,$c23,$c34,$c41,$st" >> "$dir/isolasi.csv"
  [ "$st" = OK ] || { echo "GAGAL isolasi pada kondisi $cond: $c12/$c23/$c34/$c41"; exit 1; }

  if [ "$SKRIPSI_ENV" = gcp ]; then
    node_sh "$w1" 'tc qdisc show' > "$dir/raw/qdisc-$cond-$w1.txt" 2>&1 || true
    node_sh "$w2" 'tc qdisc show' > "$dir/raw/qdisc-$cond-$w2.txt" 2>&1 || true
  fi
}

echo "condition,intra_all,cross_01_02,cross_02_03,cross_03_04,cross_04_01,status" > "$dir/isolasi.csv"
echo "condition,target_bps,mulai_ms,mulai_ukur_ms,selesai_ms" > "$dir/kondisi.csv"

"$ROOT/05-workload/monitor/sample-agents.sh" "$cni" "$dir/agents.csv" 15 semua & SA=$!
if [ "$SKRIPSI_ENV" = gcp ]; then
  "$ROOT/05-workload/monitor/sample-node-cpu.sh" "$cni" "$w1" "$dir/cpu-$w1.csv" 1 & SC1=$!
  "$ROOT/05-workload/monitor/sample-node-cpu.sh" "$cni" "$w2" "$dir/cpu-$w2.csv" 1 & SC2=$!
  "$ROOT/05-workload/monitor/sample-node-net.sh" "$cni" "$w1" "$dir/net-$w1.csv" 1 & SN1=$!
  "$ROOT/05-workload/monitor/sample-node-net.sh" "$cni" "$w2" "$dir/net-$w2.csv" 1 & SN2=$!
else
  "$ROOT/05-workload/monitor/sample-cpu.sh" "$dir/cpu.csv" 1 & SC1=$!
fi

restarts_total=0
PIDS=()
for cond in "${CONDITIONS[@]}"; do
  echo "  [$cni $label] deploy & run $cond..."
  deploy_condition "$cond"
  tgt=$([ "$cond" = unlim ] && echo 0 || echo "$TARGET_BPS")

  PIDS=()
  s_ms=$(now_ms)
  for nn in "${TENANTS[@]}"; do
    streams=$([ "$nn" = "01" ] && echo 8 || echo 1)
    $K -n "tenant-$nn" exec client -c nettools -- iperf3 -c "${SVC[$nn]}" -p 5201 \
      -P "$streams" -t "$DUR" -O "$OMIT" -i 1 --get-server-output -J \
      > "$dir/raw/iperf-$cond-t$nn.json" 2>"$dir/raw/iperf-$cond-t$nn.err" &
    PIDS+=($!)
  done

  fail_ip=0
  for pid in "${PIDS[@]}"; do
    wait "$pid" || fail_ip=1
  done
  e_ms=$(now_ms)
  PIDS=()
  [ "$fail_ip" = 0 ] || { echo "GAGAL: proses iperf3 error pada kondisi $cond"; exit 1; }

  s_ukur=$((s_ms + OMIT * 1000))
  echo "$cond,$tgt,$s_ms,$s_ukur,$e_ms" >> "$dir/kondisi.csv"

  r_cond=0
  for nn in "${TENANTS[@]}"; do
    rc=$($K -n "tenant-$nn" get pods -o jsonpath='{range .items[*]}{range .status.containerStatuses[*]}{.restartCount}{"\n"}{end}{end}' | awk '{s+=$1} END {print s+0}')
    r_cond=$((r_cond + rc))
  done
  echo "restart $cond: $r_cond" >> "$dir/meta.txt"
  restarts_total=$((restarts_total + r_cond))
  sleep "$PAUSE"
done

[ "$restarts_total" = 0 ] || { echo "GAGAL: ada container restart ($restarts_total)"; exit 1; }

"$ROOT/.venv/bin/python" - "$dir" <<'PY'
import csv, json, pathlib, sys
d = pathlib.Path(sys.argv[1])
rows = list(csv.DictReader((d / "kondisi.csv").open()))
if len(rows) != 3:
    raise SystemExit(f"GAGAL: jumlah kondisi {len(rows)} != 3")
for r in rows:
    cond = r["condition"]
    for nn in ("01", "02", "03", "04"):
        f = d / f"raw/iperf-{cond}-t{nn}.json"
        j = json.loads(f.read_text())
        bps = j.get("end", {}).get("sum_received", {}).get("bits_per_second", 0)
        if bps <= 0:
            raise SystemExit(f"GAGAL: bits_per_second <= 0 di {f}")
PY

trap - EXIT; cleanup
finish_run "$dir"
if [ -f "$ROOT/analysis/s5-bandwidth-fairness/analyze.py" ]; then
  "$ROOT/.venv/bin/python" "$ROOT/analysis/s5-bandwidth-fairness/analyze.py" --ringkas "$dir" || true
fi
echo "$SK $cni $label selesai"
