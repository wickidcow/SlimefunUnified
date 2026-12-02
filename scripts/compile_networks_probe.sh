#!/usr/bin/env bash
# Compile pinned Networks against actual staged core/IE2 output; no server JAR or registration.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
if [[ -n "${NETWORKS_PROBE_WORK_DIR:-}" ]]; then
  WORK="$NETWORKS_PROBE_WORK_DIR"
  mkdir "$WORK" # Refuse an existing directory and all stale compiler outputs.
  cleanup=false
else
  WORK="$(mktemp -d)"
  cleanup=true
fi
finish() {
  if [[ "$cleanup" == true && "${NETWORKS_PROBE_KEEP:-0}" != 1 ]]; then
    rm -rf "$WORK"
  else
    echo "Networks compile work and receipts retained at $WORK"
  fi
}
trap finish EXIT

checkout_pin() {
  local repo="$1" pinfile="$2" dest="$3" local_source="$4" pin source
  pin="$(tr -d '[:space:]' < "$ROOT/upstream/$pinfile")"
  [[ "$pin" =~ ^[0-9a-f]{40}$ ]] || { echo "Invalid exact pin: $pinfile" >&2; exit 1; }
  source="${local_source:-https://github.com/wickidcow/$repo.git}"
  git init -q "$dest"
  # A local source cache supplies Git objects only. Uncommitted upstream files
  # are never copied or changed; all three disposable inputs use exact pins.
  git -C "$dest" fetch --no-tags --depth=1 "$source" "$pin"
  git -C "$dest" checkout --detach "$pin"
  [[ "$(git -C "$dest" rev-parse HEAD)" == "$pin" ]] || exit 1
}

checkout_pin Slimefun-Legacy legacy-core.sha "$WORK/core" "${NETWORKS_PROBE_CORE_SOURCE:-}"
checkout_pin SF_InfinityExpansion2 infinityexpansion2.sha "$WORK/ie2" "${NETWORKS_PROBE_IE2_SOURCE:-}"
checkout_pin SF_NetworksExp networksexp.sha "$WORK/networksexp" "${NETWORKS_PROBE_NETWORKS_SOURCE:-}"
python3 "$ROOT/scripts/prepare_ie2_compile.py" "$WORK/core" "$WORK/ie2"
python3 "$ROOT/scripts/prepare_networks_compile.py" "$WORK/core" "$WORK/networksexp"
python3 "$ROOT/scripts/check_excluded_source.py" "$WORK/core"

cd "$WORK/core"
GRADLE="${NETWORKS_GRADLE_BIN:-./gradlew}"
# Root and child use the same 26.3 selector; receipt records actual artifact bytes.
python3 "$ROOT/scripts/gradle_http_retry.py" --log-dir "$ROOT/build/gradle-attempts/networksexp" -- \
  "$GRADLE" --no-daemon -PpaperApiVersion="${NETWORKS_PAPER_API_VERSION:-26.3.build.+}" \
  :unifiedNetworksCompile:writeNetworksCompileReceipt
test -f .unified-networksexp/build/reports/networksexp/compile-receipt.json
echo "Networks source compilation passed; no runtime registration or plugin artifact."
