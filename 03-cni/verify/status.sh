#!/usr/bin/env bash
set -uo pipefail
. "$(dirname "$0")/../../00-config/load.sh"
cni=${1:?calico|cilium}; shift
[ "${1:-}" = "--s3" ] && export SKRIPSI_S3_BW=1
ctx=$(kctx "$cni"); K="kubectl --context $ctx"
out="$ROOT/results/cni-facts-${cni}$([ "${SKRIPSI_S3_BW:-0}" = 1 ] && echo -s3).txt"; fail=0
worker=$(node_name "$cni" worker)
nodes="$(node_name "$cni" control-plane) $worker $(node_name "$cni" worker2)"
cp_ip=$($K get node "$(node_name "$cni" control-plane)" -o jsonpath='{.status.addresses[?(@.type=="InternalIP")].address}' 2>/dev/null)
check() { if ( set +o pipefail; eval "$2" ) >/dev/null 2>&1; then echo "OK    $1"; else echo "GAGAL $1"; fail=1; fi; }
{
  echo "# Fakta CNI: $cni — $(date '+%F %T %Z') — lingkungan $SKRIPSI_ENV"
  echo; echo "## Node"; $K get nodes -o wide
  echo; echo "## Pod sistem"; $K get pods -A -o wide | grep -Ev 'etcd-|kube-apiserver-|kube-controller-manager|kube-scheduler-|local-path' || true
  echo; echo "## Image CNI"; $K get pods -A -o jsonpath='{range .items[*]}{range .spec.containers[*]}{.image}{"\n"}{end}{end}' | grep -Ei 'calico|tigera|cilium' | sort -u
  tun=$([ "$cni" = calico ] && echo vxlan.calico || echo cilium_vxlan)
  echo; echo "## Antarmuka tunnel di $worker"; node_sh "$worker" "ip -d link show $tun" | grep -Eo '^[0-9]+: [^:]+|mtu [0-9]+|vxlan( external)? id [0-9]+|dstport [0-9]+' | paste -sd' '
  echo; echo "## Jumlah rule iptables di $worker (baseline)"; node_sh "$worker" 'iptables-save 2>/dev/null | grep -c "^-A"'
  echo; echo "## Cek syarat"
  check "semua node Ready" "! $K get nodes --no-headers | grep -v ' Ready'"
  if [ "$SKRIPSI_ENV" = gcp ]; then
    check "CNI terpasang = $cni (cluster bersama)" "[ \"\$(active_cni $cni)\" = $cni ]"
    check "CoreDNS di control plane" "! $K -n kube-system get pods -l k8s-app=kube-dns -o jsonpath='{.items[*].spec.nodeName}' | tr ' ' '\n' | grep -v control-plane"
  fi
  case $cni in
    calico)
      echo; $K get installation default -o jsonpath='Installation: dataplane={.spec.calicoNetwork.linuxDataplane} bgp={.spec.calicoNetwork.bgp} mtu={.spec.calicoNetwork.mtu}{"\n"}'
      $K get ippools.crd.projectcalico.org -o jsonpath='{range .items[*]}IPPool {.metadata.name}: cidr={.spec.cidr} vxlanMode={.spec.vxlanMode} ipipMode={.spec.ipipMode}{"\n"}{end}'
      $K get felixconfiguration default -o jsonpath='Felix: bpfEnabled={.spec.bpfEnabled} bpfHostConntrackBypass={.spec.bpfHostConntrackBypass} bpfConnectTimeLoadBalancing={.spec.bpfConnectTimeLoadBalancing}{"\n"}'
      check "dataplane BPF" "$K get installation default -o jsonpath='{.spec.calicoNetwork.linuxDataplane}' | grep -qx BPF"
      check "Felix bpfEnabled" "$K get felixconfiguration default -o jsonpath='{.spec.bpfEnabled}' | grep -qx true"
      check "Felix connect-time LB TCP+UDP" "$K get felixconfiguration default -o jsonpath='{.spec.bpfConnectTimeLoadBalancing}' | grep -qx Enabled"
      check "Felix lewati conntrack Linux" "$K get felixconfiguration default -o jsonpath='{.spec.bpfHostConntrackBypass}' | grep -qx true"
      check "tabel conntrack 512000" "$K get felixconfiguration default -o jsonpath='{.spec.bpfMapSizeConntrack}' | grep -qx 512000"
      check "IPPool VXLAN Always" "$K get ippools.crd.projectcalico.org -o jsonpath='{.items[*].spec.vxlanMode}' | grep -qx Always"
      check "tidak ada kube-proxy" "! $K -n kube-system get ds kube-proxy"
      check "program BPF Calico terpasang (tcx, antarmuka pod)" "node_sh $worker 'ls /sys/fs/bpf/tcx' | grep -Eq '^cali[0-9a-f]+_ingress$'"
      check "MTU pod 1450 (antarmuka cali*)" "node_sh $worker 'ip -o link show' | grep -E ': cali[0-9a-f]+@' | grep -q 'mtu 1450'"
      check "alamat API server = IP control plane:6443 (ConfigMap kubernetes-services-endpoint)" \
        "[ \"\$($K -n tigera-operator get cm kubernetes-services-endpoint -o jsonpath='{.data.KUBERNETES_SERVICE_HOST}:{.data.KUBERNETES_SERVICE_PORT}')\" = \"\$cp_ip:6443\" ]"
      check "port VXLAN 4789 (vxlan.calico)" "node_sh $worker 'ip -d link show vxlan.calico' | grep -q 'dstport 4789'"
      cpod=$($K -n calico-system get pods -l k8s-app=calico-node --field-selector spec.nodeName="$worker" -o name 2>/dev/null)
      $K -n calico-system exec "$cpod" -c calico-node -- bpftool map show 2>/dev/null | grep -A1 -E 'name cali_v4_ct[0-9]+ ' | paste -sd' ' | sed 's/^/Map conntrack: /'
      check "tabel conntrack 512000 (map BPF cali_v4_ct* di $worker)" "$K -n calico-system exec $cpod -c calico-node -- bpftool map show | grep -A1 -E 'name cali_v4_ct[0-9]+ ' | grep -q 'max_entries 512000'"
      check "BGP mati" "$K get installation default -o jsonpath='{.spec.calicoNetwork.bgp}' | grep -qx Disabled"
      check "tidak ada APIServer, Goldmane, Whisker" "! $K get pods -A --no-headers | grep -Eq 'calico-apiserver|goldmane|whisker'"
      if [ "${SKRIPSI_S3_BW:-0}" != 1 ]; then
        for n in $worker $(node_name "$cni" worker2); do
          check "pembatas bandwidth mati di $n (tanpa bwcali*, tanpa qdisc tbf)" "! node_sh $n 'ip -o link show; tc qdisc show' | grep -Eq 'bwcali|qdisc tbf'"
        done
      fi
      check "tidak ada Cilium" "! $K -n kube-system get ds cilium"
      if [ "$SKRIPSI_ENV" = gcp ]; then
        for n in $nodes; do
          check "tidak ada sisa Cilium di $n (antarmuka, conflist, iptables)" \
            "! node_sh $n 'ip -o link show; ls /etc/cni/net.d; iptables-save 2>/dev/null' | grep -Eq 'cilium_|cilium.conflist|CILIUM_'"
        done
      fi ;;
    cilium)
      echo; echo "## cilium-dbg status"
      st=$($K -n kube-system exec ds/cilium -c cilium-agent -- cilium-dbg status --verbose 2>/dev/null)
      echo "$st" | grep -E '^(KubeProxyReplacement|Host Routing|Masquerading|Routing|Device Mode|Attach Mode|BandwidthManager|Hubble|Cilium:|Kubernetes:)'
      echo "$st" | grep -A3 '^KubeProxyReplacement Details' | head -4
      check "KubeProxyReplacement True" "echo \"\$st\" | grep -Eq '^KubeProxyReplacement:\s+True'"
      check "Host Routing BPF" "echo \"\$st\" | grep -Eq '^Routing:.*Host: BPF'"
      check "program BPF Cilium terpasang (tcx)" "echo \"\$st\" | grep -Eq '^Attach Mode:\s+TCX'"
      check "Masquerading BPF" "echo \"\$st\" | grep -Eq '^\s*Masquerading:\s+BPF'"
      check "Routing tunnel vxlan" "echo \"\$st\" | grep -Eiq 'Routing:.*Tunnel.*vxlan'"
      check "Hubble mati" "! echo \"\$st\" | grep -Eq '^Hubble:\s+Ok'"
      if [ "${SKRIPSI_S3_BW:-0}" = 1 ]; then
        check "BandwidthManager aktif (EDT, tanpa BBR)" "echo \"\$st\" | grep -Eq '^BandwidthManager:\s+EDT with BPF' && ! echo \"\$st\" | grep -Eq '^BandwidthManager:.*BBR'"
      else
        check "BandwidthManager mati" "echo \"\$st\" | grep -Eq '^BandwidthManager:\s+Disabled'"
      fi
      check "tidak ada kube-proxy" "! $K -n kube-system get ds kube-proxy"
      check "Socket LB Full" "echo \"\$st\" | grep -Eq 'Socket LB Coverage:\s+Full'"
      check "tabel conntrack TCP 512000" "echo \"\$st\" | grep -Eq 'TCP connection tracking\s+512000'"
      check "tidak ada proxy L7 (cilium-envoy)" "! $K -n kube-system get ds cilium-envoy"
      check "alamat API server = IP control plane:6443 (env cilium-agent)" \
        "[ \"\$($K -n kube-system get ds cilium -o jsonpath='{range .spec.template.spec.containers[?(@.name==\"cilium-agent\")].env[?(@.name==\"KUBERNETES_SERVICE_HOST\")]}{.value}{end}:{range .spec.template.spec.containers[?(@.name==\"cilium-agent\")].env[?(@.name==\"KUBERNETES_SERVICE_PORT\")]}{.value}{end}')\" = \"\$cp_ip:6443\" ]"
      check "proxy L7 mati (enable-l7-proxy=false)" "$K -n kube-system get cm cilium-config -o jsonpath='{.data.enable-l7-proxy}' | grep -qx false"
      apod=$($K -n kube-system get pods -l k8s-app=cilium --field-selector spec.nodeName="$worker" -o name 2>/dev/null)
      $K -n kube-system exec "$apod" -c cilium-agent -- bpftool map show 2>/dev/null | grep -A1 -E 'name cilium_ct4_glob ' | paste -sd' ' | sed 's/^/Map conntrack: /'
      check "tabel conntrack TCP 512000 (map BPF cilium_ct4_global di $worker)" "$K -n kube-system exec $apod -c cilium-agent -- bpftool map show | grep -A1 -E 'name cilium_ct4_glob ' | grep -q 'max_entries 512000'"
      check "port VXLAN 4789" "node_sh $worker 'ip -d link show cilium_vxlan' | grep -q 'dstport 4789'"
      check "MTU pod 1450 (cilium_vxlan route)" "node_sh $worker 'ip route' | grep -q 'mtu 1450'"
      check "tidak ada Calico" "! $K -n calico-system get ds calico-node"
      if [ "$SKRIPSI_ENV" = gcp ]; then
        for n in $nodes; do
          check "tidak ada sisa Calico di $n (antarmuka, conflist, iptables)" \
            "! node_sh $n 'ip -o link show; ls /etc/cni/net.d; iptables-save 2>/dev/null' | grep -Eq 'vxlan\.calico|: cali[0-9a-f]+@|calico.conflist|cali-'"
        done
      fi ;;
  esac
  if [ "$SKRIPSI_ENV" = gcp ]; then
    echo; echo "## Kernel node"
    for n in $nodes; do echo "$n: $(node_sh "$n" 'uname -r')"; done
  fi
  echo; [ $fail = 0 ] && echo "HASIL: LULUS" || echo "HASIL: ADA YANG GAGAL"
} 2>&1 | tee "$out"
grep -q 'HASIL: LULUS' "$out"
