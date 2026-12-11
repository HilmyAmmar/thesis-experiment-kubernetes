#!/usr/bin/env bash
set -euo pipefail
. "$(dirname "$0")/../../00-config/load.sh"; . "$ROOT/06-scenarios/lib/common.sh"

cni=${1:?calico|cilium}; shift
mode=putaran; k=""
if [ "$SKRIPSI_ENV" = gcp ]; then SK=s4-interferensi-gcp; else SK=s4-interferensi; fi
while [ $# -gt 0 ]; do
  case $1 in
    --putaran) k=${2:?}; shift 2 ;;
    --kalibrasi) mode=kalibrasi; shift ;;
    --uji) mode=uji; shift ;;
    --data) SK=${2:?}; shift 2 ;;
    *) echo "opsi tidak dikenal: $1"; exit 1 ;;
  esac
done

K="kubectl --context $(kctx "$cni")"
w1=$(node_name "$cni" worker); w2=$(node_name "$cni" worker2)
PLACEMENTS=(local cross)
LEVELS=(L0 L1 L2 L3 Lmax)

QPS=1000; CONNS=4; STREAMS=4
WARM=5; DUR=30; TAIL=8; PAUSE=5
[ "$mode" = uji ] && { WARM=2; DUR=6; TAIL=6; PAUSE=2; }
IDUR=$((WARM + DUR + TAIL))

KAL="$ROOT/results/raw/$SK/kalibrasi.env"
case $mode in
  putaran)
    [ -n "$k" ] || { echo "--putaran <k> wajib"; exit 1; }
    label="p$k"
    if run_done "$SK" "$cni" "$label"; then echo "$SK $cni $label sudah selesai, dilewati"; exit 0; fi
    [ -f "$KAL" ] || { echo "kalibrasi belum ada: $KAL"; exit 1; }
    . "$KAL" ;;
  uji)
    label=uji
    B_LOCAL=2000000000; B_CROSS=2000000000
    [ -f "$KAL" ] && . "$KAL" ;;
  kalibrasi)
    label=kalibrasi ;;
esac

ensure_cluster "$cni"
$K top nodes >/dev/null 2>&1 || "$ROOT/05-workload/monitor/install-metrics-server.sh" "$cni" >/dev/null
dir=$(new_run "$SK" "$cni" "$label")
mkdir -p "$dir/raw"
echo "$SK $cni $label -> $dir"

{
  echo "mode       : $mode"
  echo "korban     : fortio keep-alive qps=$QPS conns=$CONNS (-r 0.0001)"
  echo "tetangga   : iperf3 TCP -P $STREAMS"
  echo "durasi     : warmup ${WARM}s, ukur ${DUR}s, iperf3 ${IDUR}s, jeda ${PAUSE}s"
  echo "kalibrasi  : B_LOCAL=${B_LOCAL:-} bit/s, B_CROSS=${B_CROSS:-} bit/s"
  echo "nettools   : $NETTOOLS_IMAGE ($(docker image inspect -f '{{.Id}}' "$NETTOOLS_IMAGE" 2>/dev/null || echo unknown))"
  echo "coredns    : $($K -n kube-system get pod -l k8s-app=kube-dns -o jsonpath='{range .items[*]}{.spec.nodeName} {end}')"
  sysctl_q='echo "rmem_max=$(sysctl -n net.core.rmem_max) wmem_max=$(sysctl -n net.core.wmem_max) cc=$(sysctl -n net.ipv4.tcp_congestion_control)"'
  if [ "$SKRIPSI_ENV" = gcp ]; then
    for n in "$w1" "$w2"; do echo "sysctl $n: $(node_sh "$n" "$sysctl_q")"; done
  else
    echo "sysctl host: $(sh -c "$sysctl_q")"
  fi
} >> "$dir/meta.txt"

delete_tenants() {
  $K delete ns tenant-01 tenant-02 --wait=true --ignore-not-found >/dev/null 2>&1 || true
}

cleanup() {
  local p
  for p in ${SA:-} ${SC1:-} ${SC2:-} ${SN1:-} ${SN2:-} ${IP_PID:-}; do
    pkill -P "$p" 2>/dev/null || true
    kill "$p" 2>/dev/null || true
  done
  delete_tenants
}
trap cleanup EXIT

json_only() { awk 'f || /^\{$/ {f=1; print}'; }

tcp_probe() {
  if $K -n "$1" exec client -c nettools -- timeout 1 bash -c "exec 3<>/dev/tcp/$2/$3" >/dev/null 2>&1; then
    echo ok
  else
    echo fail
  fi
}

snmp_victim() {
  $K -n tenant-01 exec client -c nettools -- cat /proc/net/snmp \
    | awk '/^Tcp:/ { if (!h) { for (i=1;i<=NF;i++) c[$i]=i; h=1 } else print $c["OutSegs"], $c["RetransSegs"] }'
}

deploy_placement() {
  local pl=$1 ws mf="$dir/manifest-$pl.yaml" i ok1=0 ok2=0
  case $pl in
    local) ws=$w1 ;;
    cross) ws=$w2 ;;
    *) echo "placement tidak dikenal: $pl"; exit 1 ;;
  esac
  delete_tenants
  sed -e "s|__W_CLIENT__|$w1|g" -e "s|__W_SERVER__|$ws|g" \
      -e "s|__FORTIO__|$FORTIO_IMAGE|g" -e "s|__NETTOOLS__|$NETTOOLS_IMAGE|g" \
      "$ROOT/06-scenarios/s4-interferensi/manifests/s2.yaml" > "$mf"

  for ns in tenant-01 tenant-02; do
    $K create namespace "$ns" --dry-run=client -o yaml | $K apply -f - >/dev/null
    until $K -n "$ns" get sa default >/dev/null 2>&1; do sleep 0.5; done
  done
  $K apply -f "$mf" >/dev/null
  $K -n tenant-01 wait --for=condition=Ready pod --all --timeout=180s >/dev/null
  $K -n tenant-02 wait --for=condition=Ready pod --all --timeout=180s >/dev/null

  SVC1=$($K -n tenant-01 get svc server -o jsonpath='{.spec.clusterIP}')
  SVC2=$($K -n tenant-02 get svc server -o jsonpath='{.spec.clusterIP}')

  for i in $(seq 1 30); do
    [ "$(tcp_probe tenant-01 "$SVC1" 8080)" = ok ] && ok1=1 || ok1=0
    [ "$(tcp_probe tenant-02 "$SVC2" 5201)" = ok ] && ok2=1 || ok2=0
    [ $ok1 = 1 ] && [ $ok2 = 1 ] && break
    sleep 1
  done
  if [ $ok1 != 1 ] || [ $ok2 != 1 ]; then
    echo "GAGAL: Service belum siap di placement $pl (svc1=$ok1 svc2=$ok2)"; exit 1
  fi

  local r1 r2 r12 r21 st=OK
  r1=$(tcp_probe tenant-01 "$SVC1" 8080)
  r2=$(tcp_probe tenant-02 "$SVC2" 5201)
  r12=$(tcp_probe tenant-01 "$SVC2" 5201)
  r21=$(tcp_probe tenant-02 "$SVC1" 8080)
  { [ "$r1" = ok ] && [ "$r2" = ok ] && [ "$r12" = fail ] && [ "$r21" = fail ]; } || st=GAGAL
  echo "$pl,$r1,$r2,$r12,$r21,$st" >> "$dir/isolasi.csv"
  [ "$st" = OK ] || { echo "GAGAL isolasi pada placement $pl: 01->01=$r1 02->02=$r2 01->02=$r12 02->01=$r21"; exit 1; }

  $K get pods -n tenant-01 -o wide > "$dir/pods-$pl-t01.txt"
  $K get pods -n tenant-02 -o wide > "$dir/pods-$pl-t02.txt"
}

echo "placement,intra_01,intra_02,cross_01_02,cross_02_01,status" > "$dir/isolasi.csv"

if [ "$mode" = kalibrasi ]; then
  KAL_DUR=30; KAL_OMIT=5; KAL_TOT=$((KAL_DUR + KAL_OMIT))
  for pl in "${PLACEMENTS[@]}"; do
    echo "[$cni] kalibrasi placement $pl..."
    deploy_placement "$pl"
    $K -n tenant-01 exec client -c fortio -- fortio load -loglevel Error -qps "$QPS" -c "$CONNS" -t 5s \
      "http://$SVC1:8080/" >/dev/null 2>&1 || true
    $K -n tenant-01 exec client -c fortio -- fortio load -r 0.0001 -p 1,50,90,95,99 -loglevel Error \
      -qps "$QPS" -c "$CONNS" -t "${KAL_DUR}s" -json - "http://$SVC1:8080/" 2>/dev/null \
      | json_only > "$dir/raw/kal-l0-$pl.json"
    for rep in 1 2 3; do
      $K -n tenant-02 exec client -c nettools -- iperf3 -c "$SVC2" -p 5201 -P "$STREAMS" \
        -t "$KAL_TOT" -O "$KAL_OMIT" --get-server-output -J > "$dir/raw/kal-tcp-$pl-$rep.json" 2>/dev/null
      sleep 2
    done
  done
  "$ROOT/.venv/bin/python" - "$dir" "$QPS" <<'PY' | tee "$dir/kalibrasi.txt"
import json, pathlib, statistics as st, sys
d = pathlib.Path(sys.argv[1])
target_qps = float(sys.argv[2])
for pl in ("local", "cross"):
    f = json.loads((d / f"raw/kal-l0-{pl}.json").read_text())
    cnt = f["DurationHistogram"]["Count"]
    ok = f.get("RetCodes", {}).get("200", 0)
    err = 100.0 * (cnt - ok) / cnt if cnt else 100.0
    qps = f["ActualQPS"]
    if abs(qps - target_qps) / target_qps > 0.05 or err > 0:
        raise SystemExit(f"GAGAL cek L0 {pl}: ActualQPS={qps:.1f} (target {target_qps}), err={err:.3f}%")
    rates = []
    for rep in (1, 2, 3):
        j = json.loads((d / f"raw/kal-tcp-{pl}-{rep}.json").read_text())
        srv = j.get("server_output_json", {}).get("end", {}).get("sum_received")
        bps = (srv or j["end"]["sum_received"])["bits_per_second"]
        rates.append(float(bps))
    med = st.median(rates)
    print(f"TCP_MAKS_{pl.upper()}_BPS={med:.0f}")
    print(f"L0_QPS_{pl.upper()}={qps:.2f}")
PY
  trap - EXIT; cleanup; finish_run "$dir"; exit 0
fi

"$ROOT/05-workload/monitor/sample-agents.sh" "$cni" "$dir/agents.csv" 15 semua & SA=$!
if [ "$SKRIPSI_ENV" = gcp ]; then
  "$ROOT/05-workload/monitor/sample-node-cpu.sh" "$cni" "$w1" "$dir/cpu-$w1.csv" 1 & SC1=$!
  "$ROOT/05-workload/monitor/sample-node-cpu.sh" "$cni" "$w2" "$dir/cpu-$w2.csv" 1 & SC2=$!
  "$ROOT/05-workload/monitor/sample-node-net.sh" "$cni" "$w1" "$dir/net-$w1.csv" 1 & SN1=$!
  "$ROOT/05-workload/monitor/sample-node-net.sh" "$cni" "$w2" "$dir/net-$w2.csv" 1 & SN2=$!
else
  "$ROOT/05-workload/monitor/sample-cpu.sh" "$dir/cpu.csv" 1 & SC1=$!
fi

echo "placement,level,target_bps,mulai_ms,selesai_ms,ip_mulai_ms,ip_selesai_ms,fortio_file,iperf_file,out_sebelum,retrans_sebelum,out_sesudah,retrans_sesudah" > "$dir/kondisi.csv"

run_condition() {
  local pl=$1 lv=$2 bmax=$3 target=0 per_stream=0 ip_args=()
  local ff="raw/fortio-$pl-$lv.json" ipf="" ip_s=0 ip_e=0 s e b a
  case $lv in
    L0)   target=0 ;;
    L1)   target=$((bmax * 25 / 100)) ;;
    L2)   target=$((bmax * 50 / 100)) ;;
    L3)   target=$((bmax * 75 / 100)) ;;
    Lmax) target=0 ;;
  esac

  IP_PID=""
  if [ "$lv" != L0 ]; then
    ipf="raw/iperf-$pl-$lv.json"
    ip_args=(-P "$STREAMS")
    if [ "$lv" != Lmax ]; then
      per_stream=$((target / STREAMS))
      ip_args+=(--fq-rate "$per_stream")
    fi
    ip_s=$(now_ms)
    $K -n tenant-02 exec client -c nettools -- iperf3 -c "$SVC2" -p 5201 "${ip_args[@]}" \
      -t "$IDUR" -i 1 --get-server-output -J > "$dir/$ipf" 2>"$dir/raw/iperf-$pl-$lv.err" &
    IP_PID=$!
  fi

  $K -n tenant-01 exec client -c fortio -- fortio load -loglevel Error -qps "$QPS" -c "$CONNS" \
    -t "${WARM}s" "http://$SVC1:8080/" >/dev/null 2>&1 || true

  b=$(snmp_victim)
  s=$(now_ms)
  $K -n tenant-01 exec client -c fortio -- fortio load -r 0.0001 -p 1,50,90,95,99 -loglevel Error \
    -qps "$QPS" -c "$CONNS" -t "${DUR}s" -json - "http://$SVC1:8080/" 2>/dev/null \
    | json_only > "$dir/$ff"
  e=$(now_ms)
  a=$(snmp_victim)

  if [ -n "$IP_PID" ]; then
    wait "$IP_PID" || true
    ip_e=$(now_ms)
    IP_PID=""
  fi

  echo "$pl,$lv,$target,$s,$e,$ip_s,$ip_e,$ff,$ipf,${b// /,},${a// /,}" >> "$dir/kondisi.csv"
  sleep "$PAUSE"
}

restarts_total=0
for pl in "${PLACEMENTS[@]}"; do
  deploy_placement "$pl"
  bpl=$([ "$pl" = local ] && echo "$B_LOCAL" || echo "$B_CROSS")
  for lv in "${LEVELS[@]}"; do
    echo "  [$cni $label] $pl $lv..."
    run_condition "$pl" "$lv" "$bpl"
  done
  r1=$($K -n tenant-01 get pods -o jsonpath='{range .items[*]}{range .status.containerStatuses[*]}{.restartCount}{"\n"}{end}{end}' | awk '{s+=$1} END {print s+0}')
  r2=$($K -n tenant-02 get pods -o jsonpath='{range .items[*]}{range .status.containerStatuses[*]}{.restartCount}{"\n"}{end}{end}' | awk '{s+=$1} END {print s+0}')
  echo "restart $pl: tenant-01=$r1 tenant-02=$r2" >> "$dir/meta.txt"
  restarts_total=$((restarts_total + r1 + r2))
done

[ "$restarts_total" = 0 ] || { echo "GAGAL: ada container restart ($restarts_total)"; exit 1; }

"$ROOT/.venv/bin/python" - "$dir" <<'PY'
import csv, json, pathlib, sys
d = pathlib.Path(sys.argv[1])
rows = list(csv.DictReader((d / "kondisi.csv").open()))
if len(rows) != 10:
    raise SystemExit(f"GAGAL: jumlah kondisi {len(rows)} != 10")
for r in rows:
    ff = d / r["fortio_file"]
    fj = json.loads(ff.read_text())
    if fj.get("DurationHistogram", {}).get("Count", 0) <= 0:
        raise SystemExit(f"GAGAL: output fortio kosong di {ff}")
    if r["level"] != "L0":
        ipf = d / r["iperf_file"]
        ij = json.loads(ipf.read_text())
        if ij.get("end", {}).get("sum_received", {}).get("bits_per_second", 0) <= 0:
            raise SystemExit(f"GAGAL: output iperf3 tidak valid di {ipf}")
        s, e = int(r["mulai_ms"]), int(r["selesai_ms"])
        ip_s, ip_e = int(r["ip_mulai_ms"]), int(r["ip_selesai_ms"])
        if ip_s > s or ip_e < e - 500:
            raise SystemExit(f"GAGAL: window iperf3 [{ip_s},{ip_e}] tidak menutup fortio [{s},{e}] di {r['placement']} {r['level']}")
PY

trap - EXIT; cleanup
finish_run "$dir"
if [ -f "$ROOT/analysis/s4-interferensi/analyze.py" ]; then
  "$ROOT/.venv/bin/python" "$ROOT/analysis/s4-interferensi/analyze.py" --ringkas "$dir" || true
fi
echo "$SK $cni $label selesai"
