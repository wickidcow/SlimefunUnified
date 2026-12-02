#!/usr/bin/env bash
# Compile actual pinned MobDrops in the shared source set; no server artifact or activation.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
if [[ -n "${MOBDROPS_PROBE_WORK_DIR:-}" ]]; then
  WORK="$MOBDROPS_PROBE_WORK_DIR"
  mkdir "$WORK"
  cleanup=false
else
  WORK="$(mktemp -d)"
  cleanup=true
fi
finish() {
  local result=$?
  if [[ "$result" != 0 ]]; then
    # A later Gradle failure (including cache storage) invalidates earlier task output.
    rm -f "$WORK/core/build/reports/mobdrops/compile-receipt.json"
  fi
  if [[ "$cleanup" == true && "${MOBDROPS_PROBE_KEEP:-0}" != 1 ]]; then
    rm -rf "$WORK"
  else
    echo "MobDrops compiler work and receipts retained at $WORK"
  fi
  return "$result"
}
trap finish EXIT

checkout_pin() {
  local repo="$1" pinfile="$2" dest="$3" local_source="$4" pin source
  pin="$(tr -d '[:space:]' < "$ROOT/upstream/$pinfile")"
  [[ "$pin" =~ ^[0-9a-f]{40}$ ]] || { echo "Invalid exact pin: $pinfile" >&2; exit 1; }
  source="${local_source:-https://github.com/wickidcow/$repo.git}"
  git init -q "$dest"
  git -C "$dest" fetch --no-tags --depth=1 "$source" "$pin"
  git -C "$dest" checkout --detach "$pin"
  [[ "$(git -C "$dest" rev-parse HEAD)" == "$pin" ]] || exit 1
}

checkout_pin Slimefun-Legacy legacy-core.sha "$WORK/core" "${MOBDROPS_PROBE_CORE_SOURCE:-}"
checkout_pin SF_InfinityExpansion2 infinityexpansion2.sha "$WORK/ie2" "${MOBDROPS_PROBE_IE2_SOURCE:-}"
checkout_pin SF_MobDrops mobdrops.sha "$WORK/mobdrops" "${MOBDROPS_PROBE_MOBDROPS_SOURCE:-}"
python3 "$ROOT/scripts/prepare_ie2_compile.py" "$WORK/core" "$WORK/ie2"
python3 "$ROOT/scripts/prepare_mobdrops_runtime.py" "$WORK/core" "$WORK/mobdrops"
python3 "$ROOT/scripts/check_excluded_source.py" "$WORK/core"

# Probe-only test/receipt tasks are applied after staging, outside runtime sources.
python3 - "$WORK/core/build.gradle.kts" <<'PY'
import pathlib, sys
path = pathlib.Path(sys.argv[1])
with path.open("a", encoding="utf-8") as output:
    output.write('\napply(from = ".unified-mobdrops/compile-receipt.gradle.kts")\n')
PY
cd "$WORK/core"
GRADLE="${MOBDROPS_GRADLE_BIN:-./gradlew}"
python3 "$ROOT/scripts/gradle_http_retry.py" --log-dir "$ROOT/build/gradle-attempts/mobdrops" -- \
  "$GRADLE" --no-daemon --no-configuration-cache -PpaperApiVersion="${MOBDROPS_PAPER_API_VERSION:-26.3.build.+}" \
  writeMobDropsCompileReceipt
test -f build/reports/mobdrops/compile-receipt.json
echo "MobDrops source compilation and parser/snapshot checks passed; no native registration or plugin artifact."
