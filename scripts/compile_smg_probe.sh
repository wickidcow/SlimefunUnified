#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"' EXIT
checkout_pin() {
  local repo="$1" pinfile="$2" dest="$3" pin
  pin="$(tr -d '[:space:]' < "$ROOT/upstream/$pinfile")"
  [[ "$pin" =~ ^[0-9a-f]{40}$ ]] || exit 1
  git init -q "$dest"
  git -C "$dest" remote add origin "https://github.com/wickidcow/$repo.git"
  git -C "$dest" fetch --no-tags --depth=1 origin "$pin"
  git -C "$dest" checkout --detach FETCH_HEAD
  [[ "$(git -C "$dest" rev-parse HEAD)" == "$pin" ]] || exit 1
}
checkout_pin Slimefun-Legacy legacy-core.sha "$WORK/core"
checkout_pin SF_InfinityExpansion2 infinityexpansion2.sha "$WORK/ie2"
checkout_pin SF_SMG smg.sha "$WORK/smg"
python3 "$ROOT/scripts/prepare_ie2_compile.py" "$WORK/core" "$WORK/ie2"
python3 "$ROOT/scripts/prepare_smg_compile.py" "$WORK/core" "$WORK/smg"
python3 "$ROOT/scripts/check_excluded_source.py" "$WORK/core"
mkdir -p "$ROOT/build/smg-probe"
cp "$WORK/core/unified-smg-source-receipt.json" "$ROOT/build/smg-probe/"
cd "$WORK/core"
python3 "$ROOT/scripts/gradle_http_retry.py" --log-dir "$ROOT/build/gradle-attempts/smg" -- \
  ./gradlew --no-daemon -PpaperApiVersion=26.3.build.273-stable compileKotlin compileJava
python3 - "$ROOT/build/smg-probe" <<'PY'
import hashlib, json, sys
from pathlib import Path
root = Path("build/classes/java/main/me/waleks/simplematerialgenerators")
names = ["SimpleMaterialGenerators", "SMGItemSetup", "SMGItems", "commands/SMGReloadCommand",
         "items/BrokenGenerator", "items/GeneratorMultiblock", "items/MaterialGenerator"]
classes = {}
for name in names:
    data = (root / (name + ".class")).read_bytes()
    if data[:4] != b"\xca\xfe\xba\xbe" or int.from_bytes(data[6:8], "big") != 69:
        raise SystemExit("Expected Java 25 class: " + name)
    classes[name] = hashlib.sha256(data).hexdigest()
out = Path(sys.argv[1])
receipt = {"java_release": 25, "classes": classes,
           "source_receipt_sha256": hashlib.sha256((out / "unified-smg-source-receipt.json").read_bytes()).hexdigest(),
           "registered": False, "runtime_qualified": False}
(out / "compile-receipt.json").write_text(json.dumps(receipt, indent=2) + "\n")
print("Seven real SMG Java 25 classes compiled; no runtime registration.")
PY
