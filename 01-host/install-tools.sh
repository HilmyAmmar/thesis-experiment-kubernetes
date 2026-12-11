#!/usr/bin/env bash
set -euo pipefail
. "$(dirname "$0")/../00-config/load.sh"
BIN="$ROOT/.tools/bin"; mkdir -p "$BIN"
tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT

have() { [ -x "$BIN/$1" ] && "$BIN/$1" ${2:-version} 2>/dev/null | grep -q "$3"; }

if have kind version "$KIND_VERSION"; then echo "kind $KIND_VERSION sudah ada"; else
  echo "pasang kind $KIND_VERSION"
  curl -fsSLo "$BIN/kind" "https://kind.sigs.k8s.io/dl/$KIND_VERSION/kind-linux-amd64"
  chmod +x "$BIN/kind"
fi

if have helm version "$HELM_VERSION"; then echo "helm $HELM_VERSION sudah ada"; else
  echo "pasang helm $HELM_VERSION"
  curl -fsSL "https://get.helm.sh/helm-$HELM_VERSION-linux-amd64.tar.gz" | tar -xz -C "$tmp"
  mv "$tmp/linux-amd64/helm" "$BIN/helm"
fi

if have kubectl "version --client" "$K8S_VERSION"; then echo "kubectl $K8S_VERSION sudah ada"; else
  echo "pasang kubectl $K8S_VERSION (selisih versi klien-server maks 1 minor)"
  curl -fsSLo "$BIN/kubectl" "https://dl.k8s.io/release/$K8S_VERSION/bin/linux/amd64/kubectl"
  chmod +x "$BIN/kubectl"
fi

"$BIN/kind" version
"$BIN/kubectl" version --client | head -1
"$BIN/helm" version --short
