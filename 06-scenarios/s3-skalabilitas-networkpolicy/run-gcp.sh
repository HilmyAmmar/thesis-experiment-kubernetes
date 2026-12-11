#!/usr/bin/env bash
set -euo pipefail
. "$(dirname "$0")/../../00-config/load.sh"; . "$ROOT/06-scenarios/lib/common.sh"

cni=${1:?calico|cilium}; shift
mode=putaran; k=""; SK=s3-skalabilitas-networkpolicy-gcp
while [ $# -gt 0 ]; do
  case $1 in
    --putaran) k=${2:?}; shift 2 ;;
    --uji) mode=uji; shift ;;
    --data) SK=${2:?}; shift 2 ;;
    *) echo "opsi tidak dikenal: $1"; exit 1 ;;
  esac
done
[ "$SKRIPSI_ENV" = gcp ] || { echo "run-gcp.sh khusus untuk SKRIPSI_ENV=gcp"; exit 1; }

K="kubectl --context $(kctx "$cni")"
cp_node=$(node_name "$cni" control-plane)
w1=$(node_name "$cni" worker); w2=$(node_name "$cni" worker2)

IDLE_SETTLE=32; IDLE_WIN=32
TRIALS=10; PROBE_DUR=3.5; CHANGE_AT=1.0; TRIAL_PAUSE=0.5
HTTP_QPS=200; HTTP_CONC=4; HTTP_DUR=20

case $mode in
  putaran)
    [ -n "$k" ] || { echo "--putaran <k> wajib"; exit 1; }
    label="p$k"
    if run_done "$SK" "$cni" "$label"; then echo "$SK $cni $label sudah selesai, dilewati"; exit 0; fi
    if [ $((k % 2)) -eq 1 ]; then
      ORDER=(5 10 20 50); SWEEP_TAG="asc"; HTTP_ORDER=(m2 m3)
    else
      ORDER=(50 20 10 5); SWEEP_TAG="desc"; HTTP_ORDER=(m3 m2)
    fi ;;
  uji)
    label=uji
    ORDER=(5 50); SWEEP_TAG="uji"; HTTP_ORDER=(m2 m3)
    IDLE_SETTLE=32; IDLE_WIN=18
    TRIALS=3; HTTP_DUR=6 ;;
esac

ensure_cluster "$cni"
$K top nodes >/dev/null 2>&1 || "$ROOT/05-workload/monitor/install-metrics-server.sh" "$cni" >/dev/null
cp_ip=$($K get node "$cp_node" -o jsonpath='{.status.addresses[?(@.type=="InternalIP")].address}')

dir=$(new_run "$SK" "$cni" "$label")
echo "$SK $cni $label (order: ${ORDER[*]}) -> $dir"

{
  echo "mode       : $mode"
  echo "order      : ${ORDER[*]} ($SWEEP_TAG)"
  echo "trials     : $TRIALS pasang (deny + allow), probe ${PROBE_DUR}s (ubah di ${CHANGE_AT}s, interval ${PROBE_INTERVAL_MS}ms, timeout ${PROBE_TIMEOUT_MS}ms)"
  echo "idle_win   : settle ${IDLE_SETTLE}s + ukur ${IDLE_WIN}s"
  echo "http       : M2 (-keepalive=false) & M3 (keepalive), ${HTTP_QPS} qps, -c ${HTTP_CONC}, ${HTTP_DUR}s, -r 0.0001 (urutan ${HTTP_ORDER[*]})"
  echo "clock_host : $w1 (t0 API driver & t1 probe berbagi satu jam kernel di $w1)"
  echo "coredns    : $($K -n kube-system get pod -l k8s-app=kube-dns -o jsonpath='{range .items[*]}{.spec.nodeName} {end}')"
} >> "$dir/meta.txt"

delete_all_tenants() {
  $K delete ns -l skripsi=tenant --wait=true --timeout=300s >/dev/null 2>&1 || true
  for _ in $(seq 60); do
    [ "$($K get ns -l skripsi=tenant --no-headers 2>/dev/null | wc -l)" = 0 ] && break
    sleep 1
  done
}

TOG_PID=""
cleanup() {
  exec 7>&- 8<&- 2>/dev/null || true
  local p
  for p in ${TOG_PID:-} ${SA:-} ${SC1:-} ${SC2:-}; do
    [ -n "${p:-}" ] || continue
    pkill -P "$p" 2>/dev/null || true
    kill "$p" 2>/dev/null || true
  done
  rm -f "$dir"/.fifo-* 2>/dev/null || true
  ssh -n -o BatchMode=yes -o ConnectTimeout=10 "$w1" 'pkill -f /tmp/s1_w1_toggler.py 2>/dev/null; rm -f /tmp/s1_w1_toggler.py' 2>/dev/null || true
  delete_all_tenants
}
trap cleanup EXIT

ssh -o BatchMode=yes -o ConnectTimeout=10 "$w1" 'cat > /tmp/s1_w1_toggler.py && chmod 600 /tmp/s1_w1_toggler.py' \
  < "$ROOT/06-scenarios/s3-skalabilitas-networkpolicy/w1_toggler.py"

tcp_check() {
  if $K -n tenant-01 exec client -c probe -- python3 /probe/probe.py "$1" "$2" --timeout "$PROBE_TIMEOUT_MS" --count 1 >/dev/null 2>&1; then
    echo ok
  else
    echo fail
  fi
}

json_only() { sed -n '/^{$/,$p' | grep -Ev '^\{"ts"|^Successfully wrote'; }

echo "step_idx,n_tenants,sweep_order,prev_n,m5_ready_s,pods_ready,policies_count,idle_start_ms,idle_end_ms,churn_start_ms,churn_end_ms,m2_start_ms,m2_end_ms,m3_start_ms,m3_end_ms,restarts" > "$dir/skala.csv"
echo "n_tenants,intra_01,cross_01_02,cross_01_n,status" > "$dir/isolasi.csv"

"$ROOT/05-workload/monitor/sample-agents.sh" "$cni" "$dir/agents.csv" 15 semua & SA=$!
"$ROOT/05-workload/monitor/sample-node-cpu.sh" "$cni" "$w1" "$dir/cpu-$w1.csv" 1 & SC1=$!
"$ROOT/05-workload/monitor/sample-node-cpu.sh" "$cni" "$w2" "$dir/cpu-$w2.csv" 1 & SC2=$!

prev_n=0
step_idx=0
restarts_round=0

for n in "${ORDER[@]}"; do
  step_idx=$((step_idx + 1))
  nn_pad=$(printf %02d "$n")
  ndir="$dir/n$nn_pad"
  mkdir -p "$ndir"
  echo "  [$cni $label] ($step_idx/${#ORDER[@]}) N=$n: bersihkan & render manifest..."

  delete_all_tenants
  "$ROOT/.venv/bin/python" "$ROOT/06-scenarios/s3-skalabilitas-networkpolicy/render_s1.py" \
    "$n" "$w1" "$w2" "$FORTIO_IMAGE" "$PROBE_IMAGE" "$ROOT/05-workload/probe/probe.py" \
    "$ndir/namespaces.yaml" "$ndir/workloads.yaml"

  t_m5_0=$(date +%s.%N)
  $K apply -f "$ndir/namespaces.yaml" >/dev/null
  until [ "$($K get sa --all-namespaces --field-selector metadata.name=default --no-headers 2>/dev/null | grep -c '^tenant-')" -ge "$n" ]; do
    sleep 0.3
  done
  $K apply -f "$ndir/workloads.yaml" >/dev/null
  $K wait --for=condition=Ready pod -A -l skripsi-s1-pod=true --timeout=300s >/dev/null
  exp_pods=$((2 * n))
  for _ in $(seq 120); do
    rdy_pods=$($K get pod -A -l skripsi-s1-pod=true -o jsonpath='{range .items[*]}{.status.conditions[?(@.type=="Ready")].status}{"\n"}{end}' | grep -c '^True$' || true)
    [ "$rdy_pods" -eq "$exp_pods" ] && break
    sleep 0.5
  done
  [ "$rdy_pods" -eq "$exp_pods" ] || { echo "GAGAL: pod Ready $rdy_pods != $exp_pods pada N=$n"; exit 1; }

  svc01=$($K -n tenant-01 get svc server -o jsonpath='{.spec.clusterIP}')
  svc_ok=0
  for _ in $(seq 40); do
    [ "$(tcp_check "$svc01" 8080)" = ok ] && { svc_ok=1; break; }
    sleep 0.5
  done
  [ "$svc_ok" = 1 ] || { echo "GAGAL: Service tenant-01 belum merespons pada N=$n"; exit 1; }
  t_m5_1=$(date +%s.%N)
  m5_s=$("$ROOT/.venv/bin/python" -c "print(f'{float($t_m5_1) - float($t_m5_0):.3f}')")
  pol_cnt=$($K get networkpolicy -A --no-headers 2>/dev/null | grep -c '^tenant-' || true)
  echo "READY_SECONDS=$m5_s" > "$ndir/m5-ready.txt"
  rm -f "$ndir/namespaces.yaml" "$ndir/workloads.yaml"

  svc02=$($K -n tenant-02 get svc server -o jsonpath='{.spec.clusterIP}')
  svcn=$($K -n "tenant-$nn_pad" get svc server -o jsonpath='{.spec.clusterIP}')
  c01=$(tcp_check "$svc01" 8080)
  c12=$(tcp_check "$svc02" 8080)
  c1n=$(tcp_check "$svcn" 8080)
  iso_st=OK
  { [ "$c01" = ok ] && [ "$c12" = fail ] && [ "$c1n" = fail ]; } || iso_st=GAGAL
  echo "$n,$c01,$c12,$c1n,$iso_st" >> "$dir/isolasi.csv"
  [ "$iso_st" = OK ] || { echo "GAGAL isolasi pada N=$n: $c01/$c12/$c1n"; exit 1; }

  echo "    [N=$n] ready=${m5_s}s (${rdy_pods} pod, ${pol_cnt} policy); idle baseline (${IDLE_SETTLE}s + ${IDLE_WIN}s)..."
  sleep "$IDLE_SETTLE"
  idle_s=$(now_ms)
  sleep "$IDLE_WIN"
  idle_e=$(now_ms)
  sleep 2

  echo "    [N=$n] propagasi policy ($TRIALS pasang deny/allow di jam kernel $w1)..."
  $K -n tenant-01 get networkpolicy allow-intra -o json \
    | jq -c 'del(.metadata.resourceVersion,.metadata.uid,.metadata.creationTimestamp,.metadata.generation,.metadata.managedFields,.metadata.annotations,.status)' \
    > "$ndir/allow-intra.json"

  tok=$($K -n tenant-01 create token s1-policy-toggler --duration=3600s)
  ca_pem=$($K config view --raw -o jsonpath='{.clusters[0].cluster.certificate-authority-data}' | base64 -d)
  init_json=$("$ROOT/.venv/bin/python" - "$cp_ip" "$tok" "$ca_pem" "$ndir/allow-intra.json" <<'PY'
import json, pathlib, sys
print(json.dumps({
    "host": sys.argv[1],
    "port": 6443,
    "ns": "tenant-01",
    "policy": "allow-intra",
    "token": sys.argv[2],
    "ca_pem": sys.argv[3],
    "policy_body": pathlib.Path(sys.argv[4]).read_text().strip(),
}))
PY
)

  req_fifo="$dir/.fifo-req-$nn_pad"; resp_fifo="$dir/.fifo-resp-$nn_pad"
  rm -f "$req_fifo" "$resp_fifo"; mkfifo "$req_fifo" "$resp_fifo"
  ssh -o BatchMode=yes -o ConnectTimeout=10 "$w1" "python3 -u /tmp/s1_w1_toggler.py" < "$req_fifo" > "$resp_fifo" &
  TOG_PID=$!
  exec 7>"$req_fifo" 8<"$resp_fifo"
  printf '%s\n' "$init_json" >&7
  read -r ready_msg <&8 || { echo "GAGAL: w1_toggler tidak merespons READY"; exit 1; }
  [[ "$ready_msg" == READY\ 200* ]] || { echo "GAGAL: w1_toggler warmup status '$ready_msg'"; exit 1; }

  echo "trial,arah,t0_before_ms,t0_after_ms,http" > "$ndir/trials.csv"
  churn_s=$(now_ms)
  for t in $(seq -w 1 "$TRIALS"); do
    for arah in deny allow; do
      : > "$ndir/.start"
      $K -n tenant-01 exec client -c probe -- python3 /probe/probe.py "$svc01" 8080 \
        --interval "$PROBE_INTERVAL_MS" --timeout "$PROBE_TIMEOUT_MS" --duration "$PROBE_DUR" \
        > "$ndir/probe-$t-$arah.csv" 2> "$ndir/.start" &
      ppid=$!
      for _ in $(seq 150); do
        grep -q PROBE_START "$ndir/.start" 2>/dev/null && break
        sleep 0.05
      done
      grep -q PROBE_START "$ndir/.start" 2>/dev/null || { echo "GAGAL: PROBE_START tidak muncul pada N=$n trial $t $arah"; exit 1; }
      sleep "$CHANGE_AT"
      if [ "$arah" = deny ]; then printf 'DELETE\n' >&7; else printf 'POST\n' >&7; fi
      read -r api_res <&8 || { echo "GAGAL: w1_toggler putus pada N=$n trial $t $arah"; exit 1; }
      IFS=, read -r hcode t0b t0a <<<"$api_res"
      wait "$ppid"
      echo "$t,$arah,$t0b,$t0a,$hcode" >> "$ndir/trials.csv"
      sleep "$TRIAL_PAUSE"
    done
  done
  churn_e=$(now_ms)
  rm -f "$ndir/.start"
  printf 'QUIT\n' >&7 || true
  exec 7>&- 8<&- || true
  wait "$TOG_PID" 2>/dev/null || true
  TOG_PID=""
  rm -f "$req_fifo" "$resp_fifo"

  $K -n tenant-01 get networkpolicy allow-intra >/dev/null 2>&1 || $K apply -f "$ndir/allow-intra.json" >/dev/null
  for _ in $(seq 30); do [ "$(tcp_check "$svc01" 8080)" = ok ] && break; sleep 0.5; done
  [ "$(tcp_check "$svc01" 8080)" = ok ] || { echo "GAGAL: allow-intra belum pulih sebelum HTTP pada N=$n"; exit 1; }

  echo "    [N=$n] HTTP (${HTTP_ORDER[*]}, ${HTTP_QPS} qps, ${HTTP_DUR}s)..."
  m2_s=0; m2_e=0; m3_s=0; m3_e=0
  for hmode in "${HTTP_ORDER[@]}"; do
    sleep 2
    if [ "$hmode" = m2 ]; then
      m2_s=$(now_ms)
      $K -n tenant-01 exec client -c fortio -- fortio load -loglevel Error -keepalive=false \
        -qps "$HTTP_QPS" -c "$HTTP_CONC" -t "${HTTP_DUR}s" -r 0.0001 -p 1,50,90,95,99 \
        -json - "http://$svc01:8080/" 2>/dev/null | json_only > "$ndir/m2-newconn.json"
      m2_e=$(now_ms)
    else
      m3_s=$(now_ms)
      $K -n tenant-01 exec client -c fortio -- fortio load -loglevel Error \
        -qps "$HTTP_QPS" -c "$HTTP_CONC" -t "${HTTP_DUR}s" -r 0.0001 -p 1,50,90,95,99 \
        -json - "http://$svc01:8080/" 2>/dev/null | json_only > "$ndir/m3-keepalive.json"
      m3_e=$(now_ms)
    fi
  done

  rc_n=$($K get pods -A -l skripsi-s1-pod=true -o jsonpath='{range .items[*]}{range .status.containerStatuses[*]}{.restartCount}{"\n"}{end}{end}' | awk '{s+=$1} END {print s+0}')
  restarts_round=$((restarts_round + rc_n))
  echo "$step_idx,$n,$SWEEP_TAG,$prev_n,$m5_s,$rdy_pods,$pol_cnt,$idle_s,$idle_e,$churn_s,$churn_e,$m2_s,$m2_e,$m3_s,$m3_e,$rc_n" >> "$dir/skala.csv"
  prev_n=$n
done

[ "$restarts_round" = 0 ] || { echo "GAGAL: ada container restart ($restarts_round)"; exit 1; }

"$ROOT/.venv/bin/python" - "$dir" "${#ORDER[@]}" "$TRIALS" <<'PY'
import csv, json, pathlib, sys
d = pathlib.Path(sys.argv[1])
exp_steps = int(sys.argv[2])
exp_trials = int(sys.argv[3])
srows = list(csv.DictReader((d / "skala.csv").open()))
if len(srows) != exp_steps:
    raise SystemExit(f"GAGAL: jumlah baris skala.csv {len(srows)} != {exp_steps}")
for r in srows:
    n = int(r["n_tenants"])
    nd = d / f"n{n:02d}"
    trows = list(csv.DictReader((nd / "trials.csv").open()))
    if len(trows) != 2 * exp_trials:
        raise SystemExit(f"GAGAL: trials.csv N={n} punya {len(trows)} baris != {2 * exp_trials}")
    for tr in trows:
        if tr["http"] not in ("200", "201"):
            raise SystemExit(f"GAGAL: HTTP kode API {tr['http']} pada N={n} trial {tr['trial']} {tr['arah']}")
        pf = nd / f"probe-{tr['trial']}-{tr['arah']}.csv"
        prows = list(csv.DictReader(pf.open()))
        if len(prows) < 20:
            raise SystemExit(f"GAGAL: probe {pf} terlalu pendek ({len(prows)} baris)")
    for fn in ("m2-newconn.json", "m3-keepalive.json"):
        j = json.loads((nd / fn).read_text())
        if j.get("DurationHistogram", {}).get("Count", 0) <= 0 or j.get("ActualQPS", 0) <= 0:
            raise SystemExit(f"GAGAL: output Fortio tidak valid di {nd / fn}")
PY

trap - EXIT; cleanup
finish_run "$dir"
if [ -f "$ROOT/analysis/s3-skalabilitas-networkpolicy/analyze_gcp.py" ]; then
  "$ROOT/.venv/bin/python" "$ROOT/analysis/s3-skalabilitas-networkpolicy/analyze_gcp.py" --ringkas "$dir" || true
fi
echo "$SK $cni $label selesai"
