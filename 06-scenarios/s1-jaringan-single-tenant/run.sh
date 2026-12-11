#!/usr/bin/env bash
set -euo pipefail
. "$(dirname "$0")/../../00-config/load.sh"; . "$ROOT/06-scenarios/lib/common.sh"
cni=${1:?calico|cilium}; shift; mode=putaran; k=""; BLOK=tcp,udp,http
if [ "$SKRIPSI_ENV" = gcp ]; then SK=s1-jaringan-single-tenant-gcp; else SK=s1-jaringan-single-tenant-kind; fi
while [ $# -gt 0 ]; do
  case $1 in
    --putaran) k=${2:?}; shift 2 ;;
    --kalibrasi) mode=kalibrasi; shift ;;
    --uji) mode=uji; shift ;;
    --pemanasan) mode=pemanasan; shift ;;
    --blok) BLOK=${2:?}; shift 2 ;;
    --data) SK=${2:?}; shift 2 ;;
    *) echo "opsi tidak dikenal: $1"; exit 1 ;;
  esac
done
K="kubectl --context $(kctx "$cni")"; NS=e2e
blok_on() { [[ ",$BLOK," == *",$1,"* ]]; }
w1=$(node_name "$cni" worker); w2=$(node_name "$cni" worker2)

DUR=30; WARM=5; OMIT=2; IDLE=120
[ "$mode" = uji ] && { DUR=4; WARM=1; OMIT=1; IDLE=10; }
KAL="$ROOT/results/raw/$SK/kalibrasi.env"
case $mode in
  putaran)
    [ -n "$k" ] || { echo "--putaran <k> wajib"; exit 1; }
    label="p$k"
    if run_done "$SK" "$cni" "$label"; then echo "$SK $cni $label sudah selesai, dilewati"; exit 0; fi
    [ -f "$KAL" ] || { echo "kalibrasi belum ada: $KAL"; exit 1; }
    . "$KAL" ;;
  pemanasan)
    label=warmup
    if run_done "$SK" "$cni" "$label"; then echo "$SK $cni $label sudah selesai, dilewati"; exit 0; fi
    [ -f "$KAL" ] || { echo "kalibrasi belum ada: $KAL"; exit 1; }
    . "$KAL" ;;
  uji) label=uji; Q=100; B=100000000; [ -f "$KAL" ] && . "$KAL" ;;
  kalibrasi) label=kalibrasi ;;
esac

ensure_cluster "$cni"
$K top nodes >/dev/null 2>&1 || "$ROOT/05-workload/monitor/install-metrics-server.sh" "$cni" >/dev/null
dir=$(new_run "$SK" "$cni" "$label")
mkdir -p "$dir/raw"
echo "$SK $cni $label → $dir"

$K delete ns "$NS" --wait=true --ignore-not-found >/dev/null
sed -e "s|__W1__|$w1|g" -e "s|__W2__|$w2|g" -e "s|__NETTOOLS__|$NETTOOLS_IMAGE|g" \
    -e "s|__FORTIO__|$FORTIO_IMAGE|g" "$ROOT/06-scenarios/s1-jaringan-single-tenant/manifests/e2e.yaml" > "$dir/manifest.yaml"
sed -n '1,/^---/p' "$dir/manifest.yaml" | $K apply -f - >/dev/null
until $K -n "$NS" get sa default >/dev/null 2>&1; do sleep 0.5; done
$K apply -f "$dir/manifest.yaml" >/dev/null
$K -n "$NS" wait --for=condition=Ready pod --all --timeout=180s >/dev/null

ip_a=$($K -n "$NS" get pod srv-a -o jsonpath='{.status.podIP}')
ip_b=$($K -n "$NS" get pod srv-b -o jsonpath='{.status.podIP}')
ip_svc=$($K -n "$NS" get svc srv-b -o jsonpath='{.spec.clusterIP}')
ip_h=$($K get node "$w2" -o jsonpath='{.status.addresses[?(@.type=="InternalIP")].address}')
{
  echo "desain     : v2"
  echo "mode       : $mode"
  echo "blok       : $BLOK"
  echo "durasi     : tes ${DUR}s, pemanasan netperf/fortio ${WARM}s, iperf3 -O ${OMIT}, idle ${IDLE}s"
  echo "kalibrasi  : Q=${Q:-} qps, B=${B:-} bit/s"
  echo "nettools   : $NETTOOLS_IMAGE ($(docker image inspect -f '{{.Id}}' "$NETTOOLS_IMAGE"))"
  echo "IP         : srv-a=$ip_a srv-b=$ip_b svc=$ip_svc host-srv=$ip_h"
  echo "coredns    : $($K -n kube-system get pod -l k8s-app=kube-dns -o jsonpath='{range .items[*]}{.spec.nodeName} {end}')"
  sysctl_q='echo "rmem_max=$(sysctl -n net.core.rmem_max) wmem_max=$(sysctl -n net.core.wmem_max) cc=$(sysctl -n net.ipv4.tcp_congestion_control) autocorking=$(sysctl -n net.ipv4.tcp_autocorking)"'
  if [ "$SKRIPSI_ENV" = gcp ]; then
    for n in "$w1" "$w2"; do echo "sysctl $n: $(node_sh "$n" "$sysctl_q")"; done
  else
    echo "sysctl host: $(sh -c "$sysctl_q")"
  fi
  echo "pod CNI    :"
  $K get pods -A --no-headers -o custom-columns=NS:.metadata.namespace,N:.metadata.name,NODE:.spec.nodeName \
    | grep -E '^(calico-system|tigera-operator) |cilium' | sed 's/^/  /'
} >> "$dir/meta.txt"

ex() { local pod=$1 c=$2; shift 2; $K -n "$NS" exec "$pod" -c "$c" -- "$@"; }
json_only() { awk 'f || /^\{$/ {f=1; print}'; }

target() {
  case $1 in
    J0) KL=host-klien; IP=$ip_h ;;
    J1) KL=klien; IP=$ip_a ;;
    J2) KL=klien; IP=$ip_b ;;
    J3) KL=klien; IP=$ip_svc ;;
  esac
}

cleanup() {
  local p
  for p in ${SA:-} ${SC:-} ${SC2:-}; do pkill -P "$p" 2>/dev/null || true; kill "$p" 2>/dev/null || true; done
  $K delete ns "$NS" --wait=true --ignore-not-found >/dev/null 2>&1 || true
}
trap cleanup EXIT

snmp() {
  ex "$1" nettools cat /proc/net/snmp | awk '/^Tcp:/ { if (!h) { for (i=1;i<=NF;i++) c[$i]=i; h=1 } else print $c["OutSegs"], $c["RetransSegs"] }'
}
catat() {
  local b=${7:-} a=${8:-}
  echo "$1,$2,$3,$4,$5,$6,${b// /,}${b:+,}${a// /,}" | sed 's/,$//' >> "$dir/tes.csv"
}
NP_OUT=THROUGHPUT,THROUGHPUT_UNITS,LOCAL_BYTES_SENT,TRANSACTION_RATE,MEAN_LATENCY,P50_LATENCY,P90_LATENCY,P99_LATENCY,STDDEV_LATENCY,ELAPSED_TIME

np_t() {
  local sk=$1 j=$2 tes=$3 t=$4 s e f b="" a=""; shift 4
  target "$j"; f="raw/$sk-$j-$tes.txt"
  ex "$KL" nettools netperf -P 0 -H "$IP" -t "$t" -l "$WARM" -- "$@" -P ,5001 >/dev/null 2>&1 || true
  [ "$sk" = tcp ] && b=$(snmp "$KL")
  s=$(now_ms)
  ex "$KL" nettools netperf -P 0 -H "$IP" -t "$t" -l "$DUR" -- "$@" -P ,5001 -o "$NP_OUT" > "$dir/$f" 2>&1 || echo "GAGAL" >> "$dir/$f"
  e=$(now_ms)
  [ "$sk" = tcp ] && a=$(snmp "$KL")
  catat "$sk" "$j" "$tes" "$s" "$e" "$f" "$b" "$a"
}

ip_t() {
  local j=$1 tes=$2 s e f
  target "$j"; f="raw/udp-$j-$tes.json"
  s=$(now_ms)
  ex "$KL" nettools iperf3 -c "$IP" -p 5201 -u -b "$3" -l "$4" -t "$DUR" -O "$OMIT" -J > "$dir/$f" 2>/dev/null || true
  e=$(now_ms)
  catat udp "$j" "$tes" "$s" "$e" "$f"
  sleep 1
}

fo_t() {
  local j=$1 tes=$2 q=$3 ka=() s e f b a
  target "$j"; f="raw/http-$j-$tes.json"
  [ "$4" = nka ] && ka=(-keepalive=false)
  ex "$KL" fortio fortio load -loglevel Error -qps "$q" -c 4 -t "${WARM}s" "${ka[@]}" "http://$IP:8080/" >/dev/null 2>&1 || true
  b=$(snmp "$KL")
  s=$(now_ms)
  ex "$KL" fortio fortio load -r 0.0001 -p 50,90,95,99 -loglevel Error -qps "$q" -c 4 -t "${DUR}s" "${ka[@]}" \
    -json - "http://$IP:8080/" 2>/dev/null | json_only > "$dir/$f" || true
  e=$(now_ms)
  a=$(snmp "$KL")
  catat http "$j" "$tes" "$s" "$e" "$f" "$b" "$a"
}

echo "skenario,jalur,tes,mulai_ms,selesai_ms,file,out_sebelum,retrans_sebelum,out_sesudah,retrans_sesudah" > "$dir/tes.csv"

if [ "$mode" = kalibrasi ]; then
  DUR=30
  ip_t J2 U-S1400 0 1400
  fo_t J2 H-MAX-NKA 0 nka
  python3 - "$dir" <<'PY' | tee "$dir/kalibrasi.txt"
import json, sys
d = sys.argv[1]
i = json.load(open(f"{d}/raw/udp-J2-U-S1400.json"))["end"]["sum_received"]
f = json.load(open(f"{d}/raw/http-J2-H-MAX-NKA.json"))
print(f"UDP_MAKS_BPS={i['bits_per_second']:.0f}")
print(f"QPS_MAKS={f['ActualQPS']:.1f}")
PY
  trap - EXIT; cleanup; finish_run "$dir"; exit 0
fi

"$ROOT/05-workload/monitor/sample-agents.sh" "$cni" "$dir/agents.csv" 15 semua & SA=$!
if [ "$SKRIPSI_ENV" = gcp ]; then
  "$ROOT/05-workload/monitor/sample-node-cpu.sh" "$cni" "$w1" "$dir/cpu-$w1.csv" 1 & SC=$!
  "$ROOT/05-workload/monitor/sample-node-cpu.sh" "$cni" "$w2" "$dir/cpu-$w2.csv" 1 & SC2=$!
else
  "$ROOT/05-workload/monitor/sample-cpu.sh" "$dir/cpu.csv" 1 & SC=$!
fi
echo "blok,mulai_ms,selesai_ms" > "$dir/blok.csv"

drops() {
  local node p
  for node in "$w1" "$w2"; do
    case $cni in
      calico) p=$($K -n calico-system get pod -l k8s-app=calico-node --field-selector "spec.nodeName=$node" -o name)
              $K -n calico-system exec "$p" -c calico-node -- calico-node -bpf counters dump ;;
      cilium) p=$($K -n kube-system get pod -l k8s-app=cilium --field-selector "spec.nodeName=$node" -o name)
              $K -n kube-system exec "$p" -c cilium-agent -- cilium-dbg bpf metrics list ;;
    esac > "$dir/drop-$1-$node.txt" 2>&1 || true
  done
}

s=$(now_ms); sleep "$IDLE"; echo "idle,$s,$(now_ms)" >> "$dir/blok.csv"
drops_before() { compgen -G "$dir/drop-$1-*.txt" >/dev/null || drops "$1"; }

if blok_on tcp; then
  drops_before 0; s=$(now_ms)
  for j in J0 J1 J2 J3; do
    np_t tcp "$j" T-S16K TCP_STREAM -m 16384
    np_t tcp "$j" T-S64  TCP_STREAM -m 64 -D
    np_t tcp "$j" T-RR   TCP_RR -r 64,64
    np_t tcp "$j" T-CRR  TCP_CRR -r 64,64
  done
  echo "tcp,$s,$(now_ms)" >> "$dir/blok.csv"; drops 1
fi

if blok_on udp; then
  drops_before 1; s=$(now_ms)
  for j in J0 J1 J2 J3; do
    ip_t "$j" U-S1400 0 1400
    ip_t "$j" U-S64 0 64
    np_t udp "$j" U-RR UDP_RR -r 64,64
    ip_t "$j" U-FIX "$B" 1400
  done
  echo "udp,$s,$(now_ms)" >> "$dir/blok.csv"; drops 2
fi

if blok_on http; then
  drops_before 2; s=$(now_ms)
  for j in J0 J1 J2 J3; do
    fo_t "$j" H-MAX-KA 0 ka
    fo_t "$j" H-MAX-NKA 0 nka
    fo_t "$j" H-FIX-KA "$Q" ka
    fo_t "$j" H-FIX-NKA "$Q" nka
  done
  echo "http,$s,$(now_ms)" >> "$dir/blok.csv"; drops 3
fi

{
  echo "restart container (harus 0 semua):"
  $K -n "$NS" get pods --no-headers -o custom-columns=N:.metadata.name,R:.status.containerStatuses[*].restartCount | sed 's/^/  /'
} >> "$dir/meta.txt"

trap - EXIT; cleanup
finish_run "$dir"
echo "$SK $cni $label selesai"
