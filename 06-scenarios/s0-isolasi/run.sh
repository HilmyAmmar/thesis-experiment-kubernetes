#!/usr/bin/env bash
set -euo pipefail
. "$(dirname "$0")/../../00-config/load.sh"; . "$ROOT/06-scenarios/lib/common.sh"
cni=${1:?calico|cilium}; K="kubectl --context $(kctx "$cni")"; REP=3
ensure_cluster "$cni"
dir=$(new_run s0-isolasi "$cni" s0)
"$ROOT/04-tenancy/tenants.sh" create "$cni" 2 > "$dir/tenants.txt"

svc_ip() { $K -n "$1" get svc server -o jsonpath='{.spec.clusterIP}'; }
pod_ip() { $K -n "$1" get pod -l app=server -o jsonpath='{.items[0].status.podIP}'; }
conn() { $K -n "$1" exec client -- python /probe/probe.py "$2" 8080 --count 1 --timeout "$PROBE_TIMEOUT_MS" 2>/dev/null || true; }
dns() { $K -n "$1" exec client -- python -c "import socket;socket.gethostbyname('$2');print('ok')" 2>/dev/null || echo fail; }

echo "tes,dari,ke,harapan,hasil,status" > "$dir/hasil.csv"
fail=0
run() {
  local name=$1 from=$2 to=$3 want=$4; shift 4
  local res=() i
  for i in $(seq $REP); do res+=("$("$@")"); done
  local joined; joined=$(IFS=/; echo "${res[*]}")
  local status=OK; for r in "${res[@]}"; do [ "$r" = "$want" ] || status=GAGAL; done
  [ $status = OK ] || fail=1
  echo "$name,$from,$to,$want,$joined,$status" >> "$dir/hasil.csv"
  printf '%-6s %-38s harapan=%-4s hasil=%s\n' "$status" "$name" "$want" "$joined"
}
{
  echo "# s0-isolasi — $cni — $(date '+%F %T %Z')"
  run "1 intra-tenant via Service"   tenant-01 tenant-01 ok   conn tenant-01 "$(svc_ip tenant-01)"
  run "2 intra-tenant via IP pod"    tenant-01 tenant-01 ok   conn tenant-01 "$(pod_ip tenant-01)"
  run "3 lintas 01→02 via Service"   tenant-01 tenant-02 fail conn tenant-01 "$(svc_ip tenant-02)"
  run "4 lintas 02→01 via Service"   tenant-02 tenant-01 fail conn tenant-02 "$(svc_ip tenant-01)"
  run "5 lintas 01→02 via IP pod"    tenant-01 tenant-02 fail conn tenant-01 "$(pod_ip tenant-02)"
  run "6 DNS nama Service tenant lain" tenant-01 tenant-02 ok dns tenant-01 server.tenant-02.svc.cluster.local
  echo; [ $fail = 0 ] && echo "HASIL: LULUS (isolasi sesuai harapan)" || echo "HASIL: GAGAL"
} | tee "$dir/ringkasan.txt"
"$ROOT/04-tenancy/tenants.sh" delete "$cni" >/dev/null
finish_run "$dir"
grep -q 'HASIL: LULUS' "$dir/ringkasan.txt"
