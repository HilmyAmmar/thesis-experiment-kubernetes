#!/usr/bin/env bash
set -uo pipefail
. "$(dirname "$0")/../00-config/load.sh"
out="$ROOT/results/host-facts.txt"; mkdir -p "$(dirname "$out")"
fail=0
check() { if eval "$2" >/dev/null 2>&1; then echo "OK    $1"; else echo "GAGAL $1"; fail=1; fi; }
{
  echo "# Fakta host — $(date '+%F %T %Z')"
  . /etc/os-release; echo "OS        : $PRETTY_NAME"
  echo "Kernel    : $(uname -r)"
  echo "CPU       : $(nproc) core ($(grep -m1 'model name' /proc/cpuinfo | cut -d: -f2 | xargs))"
  echo "RAM       : $(free -h | awk '/Mem/{print $2" total, "$7" tersedia"}')"
  echo "Docker    : $(docker info --format '{{.ServerVersion}}, cgroup v{{.CgroupVersion}}, driver {{.CgroupDriver}}')"
  echo "kind      : $(kind version)"
  echo "kubectl   : $(kubectl version --client 2>/dev/null | head -1)"
  echo "helm      : $(helm version --short 2>/dev/null)"
  echo "cilium-cli: $(cilium version --client 2>/dev/null | head -1)"
  echo "inotify   : max_user_instances=$(sysctl -n fs.inotify.max_user_instances), max_user_watches=$(sysctl -n fs.inotify.max_user_watches)"
  echo
  echo "## Cek syarat"
  check "cgroup v2"                         '[ "$(stat -fc %T /sys/fs/cgroup)" = cgroup2fs ]'
  check "BTF kernel (/sys/kernel/btf/vmlinux)" '[ -r /sys/kernel/btf/vmlinux ]'
  check "kernel >= 5.10 (BPF host-routing)" '[ "$(printf "%s\n5.10\n" "$(uname -r | cut -d- -f1)" | sort -V | head -1)" = 5.10 ]'
  check "inotify max_user_instances >= 512" '[ "$(sysctl -n fs.inotify.max_user_instances)" -ge 512 ]'
  check "docker tanpa sudo"                 'docker info'
  check "kind $KIND_VERSION"                'kind version | grep -q "$KIND_VERSION"'
  check "helm $HELM_VERSION"                'helm version --short | grep -q "$HELM_VERSION"'
  check "kubectl $K8S_VERSION"               'kubectl version --client | grep -q "$K8S_VERSION"'
  check "jq"                                'jq --version'
} | tee "$out"
exit $fail
