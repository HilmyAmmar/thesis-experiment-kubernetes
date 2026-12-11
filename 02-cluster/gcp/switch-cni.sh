#!/usr/bin/env bash
set -euo pipefail
. "$(dirname "$0")/../../00-config/load.sh"
cni=${1:?calico|cilium}; shift
yes=""
while [ $# -gt 0 ]; do
  case $1 in
    --ya) yes=--ya ;;
    --s3) export SKRIPSI_S3_BW=1 ;;
    *) echo "opsi tidak dikenal: $1"; exit 1 ;;
  esac; shift
done
[ "$SKRIPSI_ENV" = gcp ] || { echo "hanya untuk lingkungan gcp"; exit 1; }
case $cni in calico|cilium|none) ;; *) echo "CNI tidak dikenal: $cni"; exit 1 ;; esac
cp=$(node_name "$cni" control-plane); w1=$(node_name "$cni" worker); w2=$(node_name "$cni" worker2)
nodes="$w1 $w2 $cp"

if [ "$yes" != "--ya" ]; then
  cat <<EOF
Rencana ganti CNI ke $cni (cluster $(kctx "$cni"), CNI sekarang: $(active_cni "$cni")):
  1. kubeadm reset + hapus sisa CNI + reboot: $nodes
  2. cek kernel sama dan tidak ada sisa CNI
  3. kubeadm init di $cp, join $w1 $w2, kubeconfig baru ke ~/.kube/config (yang lama dibackup)
  4. 03-cni/install.sh $cni            (dilewati kalau target none)
  5. gerbang 03-cni/verify/status.sh $cni   (dilewati kalau target none)
Cluster lama (semua pod dan namespace) HILANG. Jalankan ulang dengan --ya untuk mengeksekusi.
EOF
  exit 0
fi

mkdir -p "$ROOT/logs"; log="$ROOT/logs/switch-cni-$(date +%Y%m%d-%H%M%S)-$cni.log"
exec > >(tee -a "$log") 2>&1
step() { echo; echo "=== $(date '+%F %T %Z') $*"; }

step "0. cek awal: SSH ke semua node, kernel, boot id"
declare -A kernel boot
for n in $nodes; do
  kernel[$n]=$(node_sh "$n" 'uname -r'); boot[$n]=$(node_sh "$n" 'cat /proc/sys/kernel/random/boot_id')
  echo "$n: kernel ${kernel[$n]} boot ${boot[$n]}"
done
echo "CNI sebelum: $(active_cni "$cni")"

step "1. teardown + reboot (worker dulu, control plane terakhir)"
for n in $nodes; do
  node_sh "$n" 'kubeadm reset -f >/dev/null 2>&1
    umount -q /var/run/calico/cgroup 2>/dev/null
    rm -rf /etc/cni/net.d /var/lib/cni /var/lib/calico /var/lib/cilium /var/run/calico /var/run/cilium 2>/dev/null
    rm -f /opt/cni/bin/calico /opt/cni/bin/calico-ipam /opt/cni/bin/cilium-cni
    nohup sh -c "sleep 2; systemctl reboot" >/dev/null 2>&1 &
    true'
  echo "$n: reset selesai, reboot dijadwalkan"
done

step "2. tunggu node kembali (boot id berubah), cek kernel dan sisa CNI"
for n in $nodes; do
  for i in $(seq 120); do
    b=$(node_sh "$n" 'cat /proc/sys/kernel/random/boot_id' 2>/dev/null || true)
    [ -n "$b" ] && [ "$b" != "${boot[$n]}" ] && break
    sleep 5
  done
  [ -n "$b" ] && [ "$b" != "${boot[$n]}" ] || { echo "$n tidak kembali setelah 10 menit"; exit 1; }
  k=$(node_sh "$n" 'uname -r'); links=$(node_sh "$n" "ip -o link show | awk -F': ' '{print \$2}' | paste -sd' '")
  cfg=$(node_sh "$n" 'ls /etc/cni/net.d 2>/dev/null | paste -sd" "')
  echo "$n: kernel $k | antarmuka: $links | /etc/cni/net.d: ${cfg:-kosong}"
  [ "$k" = "${kernel[$n]}" ] || { echo "KERNEL BERUBAH di $n (${kernel[$n]} -> $k), berhenti"; exit 1; }
  echo "$links" | grep -Eq 'cali|cilium|vxlan' && { echo "masih ada antarmuka CNI di $n, berhenti"; exit 1; }
  [ -z "$cfg" ] || { echo "masih ada config CNI di $n, berhenti"; exit 1; }
done

step "3a. kubeadm init di $cp (flag sama dengan Step 5)"
node_sh "$cp" "kubeadm init --kubernetes-version=$K8S_VERSION --pod-network-cidr=$POD_CIDR --service-cidr=$SERVICE_CIDR --skip-phases=addon/kube-proxy" \
  | grep -Ev '^\s*$' | tail -20
join=$(node_sh "$cp" 'kubeadm token create --print-join-command')
echo "join command: $join"

step "3b. join worker"
for n in $w1 $w2; do node_sh "$n" "$join" | tail -3; done

step "3c. kubeconfig ke runner (context $(kctx "$cni"))"
mkdir -p ~/.kube
[ -f ~/.kube/config ] && cp ~/.kube/config ~/.kube/config.bak-"$(date +%Y%m%d-%H%M%S)"
node_sh "$cp" 'cat /etc/kubernetes/admin.conf' \
  | sed -e "s/kubernetes-admin@kubernetes/$GCP_CONTEXT/g" -e 's/kubernetes-admin/admin-gcp/g' -e "s/: kubernetes\$/: $GCP_CONTEXT/g" \
  > ~/.kube/config.new
chmod 600 ~/.kube/config.new && mv ~/.kube/config.new ~/.kube/config
K="kubectl --context $(kctx "$cni")"
for i in $(seq 60); do [ "$($K get nodes --no-headers 2>/dev/null | wc -l)" = 3 ] && break; sleep 5; done
$K get nodes -o wide

if [ "$cni" = none ]; then
  step "selesai: cluster bersih tanpa CNI (node NotReady sampai CNI dipasang). Log: $log"
  exit 0
fi

step "4. install $cni"
"$ROOT/03-cni/install.sh" "$cni"

step "5. gerbang status.sh $cni"
for i in 1 2 3 4 5 6; do
  "$ROOT/03-cni/verify/status.sh" "$cni" >/dev/null && { echo "status.sh $cni: LULUS"; break; }
  [ "$i" = 6 ] && { echo "status.sh $cni GAGAL 6x, lihat results/cni-facts-$cni.txt"; exit 1; }
  sleep 15
done
step "selesai: cluster sekarang memakai $cni. Log: $log"
