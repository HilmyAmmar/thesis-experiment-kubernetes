#!/usr/bin/env bash
set -euo pipefail
MARK=/var/lib/runner-prep.done
[ -f "$MARK" ] && exit 0

K8S_MINOR=v1.35
K8S_PKG=1.35.8-1.1
HELM_VERSION=v4.3.1
CILIUM_CLI_VERSION=v0.20.0

export DEBIAN_FRONTEND=noninteractive
apt-get update -q
apt-get install -y -q apt-transport-https ca-certificates curl gpg jq git tmux python3-venv docker.io

mkdir -p -m 755 /etc/apt/keyrings
curl -fsSL "https://pkgs.k8s.io/core:/stable:/${K8S_MINOR}/deb/Release.key" \
  | gpg --dearmor --yes -o /etc/apt/keyrings/kubernetes-apt-keyring.gpg
echo "deb [signed-by=/etc/apt/keyrings/kubernetes-apt-keyring.gpg] https://pkgs.k8s.io/core:/stable:/${K8S_MINOR}/deb/ /" \
  > /etc/apt/sources.list.d/kubernetes.list
apt-get update -q
apt-get install -y -q "kubectl=${K8S_PKG}"
apt-mark hold kubectl

curl -fsSL "https://get.helm.sh/helm-${HELM_VERSION}-linux-amd64.tar.gz" | tar -xz -C /tmp linux-amd64/helm
install -m 0755 /tmp/linux-amd64/helm /usr/local/bin/helm

curl -fsSL "https://github.com/cilium/cilium-cli/releases/download/${CILIUM_CLI_VERSION}/cilium-linux-amd64.tar.gz" \
  | tar -xz -C /usr/local/bin cilium

touch "$MARK"
echo "runner-prep done: $(kubectl version --client -o json | jq -r .clientVersion.gitVersion), $(helm version --short)"
