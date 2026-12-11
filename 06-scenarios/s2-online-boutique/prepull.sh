#!/usr/bin/env bash
set -euo pipefail
. "$(dirname "$0")/../../00-config/load.sh"; . "$ROOT/06-scenarios/lib/common.sh"
cni=${1:?calico|cilium}
. "$ROOT/06-scenarios/s2-online-boutique/config.env"; . "$ROOT/06-scenarios/s2-online-boutique/lib.sh"
ob_prepull
