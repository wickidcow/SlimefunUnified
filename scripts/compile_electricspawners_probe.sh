#!/usr/bin/env bash
# Compile ElectricSpawners against the pinned core and IE2 mixed-source set; no activation.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"' EXIT
checkout_pin() {
  local repo="$1" pinfile="$2" dest="$3" pin
  pin="$(tr -d '[:space:]' < "$ROOT/upstream/$pinfile")"
  [[ "$pin" =~ ^[0-9a-f]{40}$ ]] || { echo "Invalid pin: $pinfile" >&2; exit 1; }
  git init -q "$dest"
  git -C "$dest" remote add origin "https://github.com/wickidcow/$repo.git"
  git -C "$dest" fetch --no-tags --depth=1 origin "$pin"
  git -C "$dest" checkout --detach FETCH_HEAD
  [[ "$(git -C "$dest" rev-parse HEAD)" == "$pin" ]] || exit 1
}
checkout_pin Slimefun-Legacy legacy-core.sha "$WORK/core"
checkout_pin SF_InfinityExpansion2 infinityexpansion2.sha "$WORK/ie2"
checkout_pin SF_ElectricSpawners electricspawners.sha "$WORK/electricspawners"
python3 "$ROOT/scripts/prepare_ie2_compile.py" "$WORK/core" "$WORK/ie2"
python3 "$ROOT/scripts/prepare_electricspawners_compile.py" "$WORK/core" "$WORK/electricspawners"
python3 "$ROOT/scripts/check_excluded_source.py" "$WORK/core"
# The mixed source set compiles against the pinned core itself, not an external Slimefun API JAR.
# No shadowJar, plugin descriptor modification, bootstrap or runtime enablement yet.
cd "$WORK/core"
python3 "$ROOT/scripts/gradle_http_retry.py" --log-dir "$ROOT/build/gradle-attempts/electricspawners" -- \
  ./gradlew --no-daemon -PpaperApiVersion=26.3.build.273-stable compileKotlin compileJava

python3 - <<'PY'
from pathlib import Path
root = Path("build/classes/java/main/io/github/thebusybiscuit/electricspawners")
for name in ("ElectricSpawners", "ElectricSpawner"):
    path = root / (name + ".class")
    data = path.read_bytes()
    if data[:4] != b"\xca\xfe\xba\xbe" or int.from_bytes(data[6:8], "big") != 69:
        raise SystemExit("Expected Java 25 class: " + str(path))
print("Both real Java 25 ElectricSpawners implementation classes compiled; not registered.")
PY
