#!/usr/bin/env bash
# Compile genuine pinned FastMachines + its allocation tests; no server artifact.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
if [[ -n "${FASTMACHINES_PROBE_WORK_DIR:-}" ]]; then
  WORK="$FASTMACHINES_PROBE_WORK_DIR"
  mkdir "$WORK"
  cleanup=false
else
  WORK="$(mktemp -d)"
  cleanup=true
fi
finish() {
  local result=$?
  if [[ "$result" != 0 ]]; then
    # A later Gradle error, including cache storage, invalidates an earlier task receipt.
    rm -f "$WORK/core/.unified-fastmachines/build/reports/fastmachines/compile-receipt.json"
    rm -f "$WORK/core/.unified-fastmachines/build/reports/fastmachines/runtime-adapter-compile-receipt.json"
  fi
  if [[ "$cleanup" == true && "${FASTMACHINES_PROBE_KEEP:-0}" != 1 ]]; then
    rm -rf "$WORK"
  else
    echo "FastMachines source/compiler receipts retained at $WORK"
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

checkout_pin Slimefun-Legacy legacy-core.sha "$WORK/core" "${FASTMACHINES_PROBE_CORE_SOURCE:-}"
checkout_pin SF_InfinityExpansion2 infinityexpansion2.sha "$WORK/ie2" "${FASTMACHINES_PROBE_IE2_SOURCE:-}"
checkout_pin SF_FastMachines fastmachines.sha "$WORK/fastmachines" "${FASTMACHINES_PROBE_SOURCE:-}"
python3 "$ROOT/scripts/prepare_ie2_compile.py" "$WORK/core" "$WORK/ie2"
python3 "$ROOT/scripts/prepare_fastmachines_compile.py" "$WORK/core" "$WORK/fastmachines"
if [[ "${FASTMACHINES_RUNTIME_ADAPTER:-0}" == 1 ]]; then
  python3 "$ROOT/scripts/prepare_fastmachines_runtime.py" "$WORK/core"
fi
python3 "$ROOT/scripts/check_excluded_source.py" "$WORK/core"

cd "$WORK/core"
GRADLE="${FASTMACHINES_GRADLE_BIN:-./gradlew}"
GRADLE_ARGS=()
if [[ "${FASTMACHINES_PROBE_OFFLINE:-0}" == 1 ]]; then
  GRADLE_ARGS+=(--offline)
fi
if [[ -n "${FASTMACHINES_COMPILE_API_DIRECTORY:-}" ]]; then
  GRADLE_ARGS+=("-PfastMachinesCompileApiDirectory=$FASTMACHINES_COMPILE_API_DIRECTORY")
fi
if [[ -n "${FASTMACHINES_TEST_REPOSITORY:-}" ]]; then
  GRADLE_ARGS+=("-PfastMachinesTestRepository=$FASTMACHINES_TEST_REPOSITORY")
fi
python3 "$ROOT/scripts/gradle_http_retry.py" --log-dir "$ROOT/build/gradle-attempts/fastmachines" -- \
  "$GRADLE" --no-daemon --no-configuration-cache --max-workers=2 \
  -Dorg.gradle.jvmargs=-Xmx1536m -Pkotlin.compiler.execution.strategy=in-process \
  "${GRADLE_ARGS[@]}" \
  -PpaperApiVersion="${FASTMACHINES_PAPER_API_VERSION:-26.3.build.+}" \
  :unifiedFastMachinesCompile:writeFastMachinesCompileReceipt
test -f .unified-fastmachines/build/reports/fastmachines/compile-receipt.json
if [[ "${FASTMACHINES_RUNTIME_ADAPTER:-0}" == 1 ]]; then
  python3 "$ROOT/scripts/verify_fastmachines_runtime.py" .unified-fastmachines --write-compile-receipt
fi
echo "FastMachines source compilation/allocation tests passed; runtime registration and artifact packaging remain disabled."
