#!/usr/bin/env bash
# Compile only: no assembled artifact, no registration, no runtime qualification.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"' EXIT
java -version 2>&1 | grep -qE 'version "25[.]|openjdk 25'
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
python3 - "$ROOT" <<'PY'
import json
import pathlib
import sys
root = pathlib.Path(sys.argv[1])
manifest = json.loads((root / "integration/addons.json").read_text())
entries = [a for a in manifest["addons"] if a["repository"] == "wickidcow/SF_Supreme"]
assert len(entries) == 1
assert entries[0]["baseline_source_sha"] == (root / "upstream/supreme.sha").read_text().strip()
PY
checkout_pin Slimefun-Legacy legacy-core.sha "$WORK/core"
checkout_pin SF_InfinityExpansion2 infinityexpansion2.sha "$WORK/ie2"
checkout_pin SF_Supreme supreme.sha "$WORK/supreme"
# Exercise the current IE2 mixed source set, not a released Slimefun API JAR.
python3 "$ROOT/scripts/prepare_ie2_compile.py" "$WORK/core" "$WORK/ie2"
python3 "$ROOT/scripts/prepare_supreme_compile.py" "$WORK/core" "$WORK/supreme" --shared-host
python3 "$ROOT/scripts/check_excluded_source.py" "$WORK/core"
cd "$WORK/core"
./gradlew --no-daemon -PpaperApiVersion=26.3.build.273-stable compileKotlin compileJava
