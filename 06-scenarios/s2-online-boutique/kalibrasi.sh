#!/usr/bin/env bash
set -euo pipefail
. "$(dirname "$0")/../../00-config/load.sh"
cni=${1:?calico|cilium}; levels=${2:-"10 25 50 100 200"}; dur=${3:-60}
for u in $levels; do
  "$ROOT/06-scenarios/s2-online-boutique/run.sh" "$cni" --data s2-online-boutique-kalibrasi --users "$u" \
    --durasi "$dur" --pemanasan 30 --putaran 1 --label "u$u"
done
"$ROOT/.venv/bin/python" "$ROOT/analysis/s2-online-boutique/analyze.py" --data s2-online-boutique-kalibrasi --kalibrasi
