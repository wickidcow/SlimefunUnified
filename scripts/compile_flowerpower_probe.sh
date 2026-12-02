#!/usr/bin/env bash
# Actual source compilation only. No assembled server artifact or registration.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
WORK="${FLOWERPOWER_PROBE_WORK_DIR:-}"
if [[ -z "$WORK" ]]; then
  WORK="$(mktemp -d)"
else
  mkdir "$WORK"
fi
checkout_pin() {
  local repo="$1" pinfile="$2" dest="$3" pin
  pin="$(tr -d '[:space:]' < "$ROOT/upstream/$pinfile")"
  [[ "$pin" =~ ^[0-9a-f]{40}$ ]]
  git init -q "$dest"
  git -C "$dest" fetch --no-tags --depth=1 "https://github.com/wickidcow/$repo.git" "$pin"
  git -C "$dest" checkout --detach "$pin"
  [[ "$(git -C "$dest" rev-parse HEAD)" == "$pin" ]]
}
checkout_pin Slimefun-Legacy legacy-core.sha "$WORK/core"
checkout_pin SF_InfinityExpansion2 infinityexpansion2.sha "$WORK/ie2"
checkout_pin SF_FlowerPower flowerpower.sha "$WORK/flowerpower"
python3 "$ROOT/scripts/prepare_ie2_compile.py" "$WORK/core" "$WORK/ie2"
python3 "$ROOT/scripts/prepare_flowerpower_compile.py" "$WORK/core" "$WORK/flowerpower"
python3 "$ROOT/scripts/check_excluded_source.py" "$WORK/core"
python3 - "$WORK/core/build.gradle.kts" <<'PY'
import pathlib, sys
p = pathlib.Path(sys.argv[1])
p.write_text("import java.util.zip.ZipFile\n" + p.read_text() + '''
tasks.register("verifyFlowerPowerCompilerClasspath") {
    doLast {
        configurations.named("compileClasspath").get().files.filter { it.extension == "jar" }.forEach { jar ->
            ZipFile(jar).use { zip ->
                check(zip.getEntry("io/ncbpfluffybear/flowerpower/FlowerPowerPlugin.class") == null)
                check(zip.getEntry("io/github/thebusybiscuit/slimefun4/implementation/Slimefun.class") == null)
            }
        }
    }
}
tasks.named("compileJava") { dependsOn("verifyFlowerPowerCompilerClasspath") }
''')
PY
cd "$WORK/core"
./gradlew --no-daemon --no-configuration-cache -PpaperApiVersion=26.3.build.273-stable compileJava
python3 "$ROOT/scripts/prepare_flowerpower_compile.py" "$WORK/core" --verify-compiled
