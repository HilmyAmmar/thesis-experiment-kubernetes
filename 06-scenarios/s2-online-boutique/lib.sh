
OBDIR="$ROOT/05-workload/online-boutique"
PY="$ROOT/.venv/bin/python"
K="kubectl --context $(kctx "$cni")"

ob_nodes() {
  local w1 w2; w1=$(node_name "$cni" worker); w2=$(node_name "$cni" worker2)
  if [ $(( $1 % 2 )) -eq 1 ]; then echo "$w1 $w2"; else echo "$w2 $w1"; fi
}
nn() { printf %02d "$1"; }

ob_prepull() {
  local w img
  for w in $(node_name "$cni" worker) $(node_name "$cni" worker2); do
    for img in $("$PY" "$OBDIR/render.py" images) "docker.io/$FORTIO_IMAGE" "docker.io/library/$PROBE_IMAGE"; do
      node_sh "$w" "ctr -n k8s.io images ls -q | grep -qxF '$img'" && { echo "$w: ada $img"; continue; }
      node_sh "$w" "ctr -n k8s.io images pull --platform linux/amd64 '$img' >/dev/null && echo '$w: $img'" || return 1
    done
  done
}

ob_deploy() {
  local n=$1 i x y t0; t0=$(date +%s.%N)
  for i in $(seq 1 "$n"); do
    read -r x y <<<"$(ob_nodes "$i")"
    "$PY" "$OBDIR/render.py" tenant "$(nn "$i")" "$x" "$y" | sed -n '1,/^---/p' | $K apply -f - >/dev/null
    until $K -n "ob-$(nn "$i")" get sa default >/dev/null 2>&1; do sleep 0.5; done
    "$PY" "$OBDIR/render.py" tenant "$(nn "$i")" "$x" "$y" | $K apply -f - >/dev/null
  done
  for i in $(seq 1 "$n"); do
    $K -n "ob-$(nn "$i")" wait --for=condition=Available deploy --all --timeout=600s >/dev/null || return 1
  done
  echo "DEPLOY_SECONDS=$(echo "$(date +%s.%N) - $t0" | bc)"
}

ob_delete() { $K delete ns -l workload=online-boutique --wait=true --timeout=300s >/dev/null 2>&1 || true; }

ob_snapshot() {
  $K get pods -A -l '!skripsi-job' -o wide --no-headers 2>/dev/null | awk '$1 ~ /^ob-/' > "$1"
}

ob_isolation() {
  local n=$1 out=$2 fail=0 x y
  read -r x y <<<"$(ob_nodes 1)"
  $K -n ob-01 create configmap probe --from-file="$ROOT/05-workload/probe/probe.py" --dry-run=client -o yaml | $K apply -f - >/dev/null
  cat <<Y | $K apply -f - >/dev/null
apiVersion: v1
kind: Pod
metadata: {name: isolasi, namespace: ob-01, labels: {app: loadgenerator, skripsi-job: isolasi}}
spec:
  nodeSelector: {kubernetes.io/hostname: $y}
  containers:
    - name: probe
      image: $PROBE_IMAGE
      imagePullPolicy: IfNotPresent
      command: [sleep, infinity]
      resources: {requests: {cpu: 20m, memory: 32Mi}, limits: {cpu: 200m, memory: 64Mi}}
      volumeMounts: [{name: probe, mountPath: /probe}]
  volumes: [{name: probe, configMap: {name: probe}}]
Y
  $K -n ob-01 wait --for=condition=Ready pod/isolasi --timeout=120s >/dev/null || return 1
  local other=ob-01; [ "$n" -ge 2 ] && other=ob-02
  svc() { $K -n "$1" get svc "$2" -o jsonpath='{.spec.clusterIP}'; }
  t() {
    local r; $K -n ob-01 exec isolasi -- python /probe/probe.py "$(svc "$2" "$3")" "$4" --count 1 --timeout 1000 >/dev/null 2>&1 && r=ok || r=fail
    local s=OK; [ "$r" = "$5" ] || { s=GAGAL; fail=1; }
    echo "$1,$5,$r,$s" | tee -a "$out"
  }
  local w=0 o
  for o in ob-01 "$other"; do
    until $K -n ob-01 exec isolasi -- python /probe/probe.py "$(svc "$o" frontend)" 80 --count 1 --timeout 1000 >/dev/null 2>&1; do
      sleep 1; w=$((w + 1)); [ $w -ge 60 ] && { echo "frontend $o tidak bisa dihubungi setelah 60 s" >&2; return 1; }
    done
  done
  sleep 10
  echo "tes,harapan,hasil,status" > "$out"
  t "ob-01 -> frontend ob-01"                ob-01   frontend 80 ok
  t "ob-01 -> cartservice ob-01"             ob-01   cartservice 7070 fail
  if [ "$other" != ob-01 ]; then
    t "ob-01 -> cartservice $other"          "$other" cartservice 7070 fail
    t "ob-01 -> productcatalogservice $other" "$other" productcatalogservice 3550 fail
    t "ob-01 -> frontend $other (terbuka upstream)" "$other" frontend 80 ok
  fi
  $K -n ob-01 delete pod isolasi --wait=false >/dev/null
  return $fail
}

ob_load() {
  local n=$1 users=$2 ramp=$3 secs=$4 tag=$5 out=$6 i x y rc=0
  for i in $(seq 1 "$n"); do $K -n "ob-$(nn "$i")" delete job "lg-$tag" --ignore-not-found --wait=true >/dev/null; done
  for i in $(seq 1 "$n"); do
    read -r x y <<<"$(ob_nodes "$i")"
    "$PY" "$OBDIR/render.py" job "$(nn "$i")" "lg-$tag" "$users" "$ramp" "$secs" "$y"; echo "---"
  done | $K apply -f - >/dev/null
  date +%s%3N > "$out/.t_apply"
  for i in $(seq 1 "$n"); do
    $K -n "ob-$(nn "$i")" wait --for=condition=Complete "job/lg-$tag" --timeout="$(( ramp + secs + 300 ))s" >/dev/null || rc=1
  done
  for i in $(seq 1 "$n"); do
      local d="$out/t$(nn "$i")"; mkdir -p "$d"
      $K -n "ob-$(nn "$i")" logs "job/lg-$tag" > "$d/job.log" 2>&1
      awk -v d="$d" '/^==FILE /{f=d "/" $2; printf "" > f; next} /^==END/{f=""} /^==LOCUST-EXIT/{print > (d "/locust-exit.txt"); next} f{print >> f}' "$d/job.log"
      $K -n "ob-$(nn "$i")" get pod -l "skripsi-job=lg-$tag" -o jsonpath='{.items[0].spec.nodeName}' > "$d/node-loadgen.txt"
  done
  { echo "namespace,pod,uid,node"
    $K get pods -A -o jsonpath='{range .items[*]}{.metadata.namespace},{.metadata.name},{.metadata.uid},{.spec.nodeName}{"\n"}{end}'
  } > "$out/pod-uid.csv"
  for i in $(seq 1 "$n"); do $K -n "ob-$(nn "$i")" delete job "lg-$tag" --wait=false >/dev/null; done
  return $rc
}

bg_stop() {
  local p
  for p in "$@"; do pkill -P "$p" 2>/dev/null || true; kill "$p" 2>/dev/null || true; done
  wait "$@" 2>/dev/null || true
}
