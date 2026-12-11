#!/usr/bin/env bash
set -euo pipefail
. "$(dirname "$0")/../../00-config/load.sh"
cni=${1:?calico|cilium}; K="kubectl --context $(kctx "$cni")"
svc() { $K -n "$1" get svc server -o jsonpath='{.spec.clusterIP}'; }
probe() { $K -n tenant-01 exec client -- python /probe/probe.py "$@"; }
s1=$(svc tenant-01); s2=$(svc tenant-02)

echo "intra  tenant-01 → server tenant-01: $(probe "$s1" 8080 --count 1 || true)"
echo "lintas tenant-01 → server tenant-02: $(probe "$s2" 8080 --count 1 || true)"

out=$(mktemp)
probe "$s1" 8080 --interval "$PROBE_INTERVAL_MS" --timeout "$PROBE_TIMEOUT_MS" --duration 6 > "$out" &
pid=$!
sleep 2.5
t0_before=$(date +%s%3N)
$K -n tenant-01 delete networkpolicy allow-intra >/dev/null
t0_after=$(date +%s%3N)
wait "$pid"
echo "t0 sebelum kubectl=$t0_before, sesudah=$t0_after (kubectl $((t0_after - t0_before)) ms)"
python3 - "$out" "$t0_after" <<'PY'
import csv, sys
rows = list(csv.DictReader(open(sys.argv[1]))); t0 = int(sys.argv[2])
ok = sum(r["result"] == "ok" for r in rows)
print(f"percobaan: {len(rows)}, ok: {ok}, fail: {len(rows) - ok}")
first = next((int(r["start_ms"]) for r in rows if r["result"] == "fail"), None)
print("fail pertama:", "tidak ada" if first is None else f"{first - t0} ms setelah t0 (sesudah kubectl)")
PY
"$ROOT/04-tenancy/tenants.sh" create "$cni" 2 >/dev/null; echo "allow-intra dipulihkan"
