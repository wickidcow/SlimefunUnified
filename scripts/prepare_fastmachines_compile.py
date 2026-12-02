#!/usr/bin/env python3
"""Stage pinned FastMachines in an isolated, non-packaging source compile project.

Run after prepare_ie2_compile.py in a disposable pinned core checkout. The
standalone FastMachines entrypoint is compiled, never instantiated or registered.
Three released-core Dough imports, the equivalent shared BlockPosition calls,
and an obsolete potion branch are adapted. Keys/resources remain intact.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess


PROJECT = Path(__file__).resolve().parents[1]
CHILD_NAME = "unifiedFastMachinesCompile"
CHILD_DIR = ".unified-fastmachines"
ASSET_ROOT = "src/main/resources/unified/addons/fastmachines"
KOTLIN_ROOT = "net/guizhanss/fastmachines/"
LIBRARY_PREFIX = "io.github.thebusybiscuit.slimefun4.libraries."
LIBRARY_IMPORTS = {
    "dough": "io.github.bakedlibs.dough",
}
CORE_SETTINGS = 'rootProject.name = "Slimefun"\n'


def git(root, *args):
    result = subprocess.run(
        ["git", "-C", str(root), *args], check=True, stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    return result.stdout


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def git_blob(data):
    return hashlib.sha1(b"blob " + str(len(data)).encode("ascii") + b"\0" + data).hexdigest()


def read_pin(path):
    pin = path.read_text(encoding="ascii").strip()
    if not re.fullmatch(r"[0-9a-f]{40}", pin):
        raise ValueError(f"Invalid exact source pin: {path}")
    return pin


def plain_path(root, relative, *, file=False):
    """Check every component before reading or writing across a source boundary."""
    relative = Path(relative)
    if relative.is_absolute() or any(p in (".", "..") for p in relative.parts):
        raise ValueError(f"Unsafe relative path: {relative}")
    path = root
    if path.is_symlink():
        raise ValueError(f"Symlink at source boundary: {path}")
    for component in relative.parts:
        path = path / component
        if path.is_symlink():
            raise ValueError(f"Symlink at source boundary: {path}")
    if file and not path.is_file():
        raise ValueError(f"Missing regular source file: {path}")
    return path


def verified_snapshot(addon, pin, expected_tree):
    """Validate pinned Git objects and actual bytes, including ignored additions."""
    if addon.is_symlink() or not addon.is_dir():
        raise ValueError("FastMachines input must be a regular checkout directory")
    if git(addon, "rev-parse", "HEAD").decode().strip() != pin:
        raise ValueError("FastMachines checkout does not match the exact reviewed pin")
    if git(addon, "rev-parse", "HEAD^{tree}").decode().strip() != expected_tree:
        raise ValueError("FastMachines source tree differs from its review receipt")
    entries = {}
    for entry in git(addon, "ls-tree", "-rz", "--full-tree", "HEAD").split(b"\0"):
        if not entry:
            continue
        header, raw_path = entry.split(b"\t", 1)
        mode, kind, blob = header.decode("ascii").split()
        path = raw_path.decode("utf-8")
        if path.startswith(("src/main/", "src/test/")) or path in (
            "LICENSE", "README.md", "build.gradle.kts", "settings.gradle.kts",
            "gradle.properties",
        ):
            if mode not in ("100644", "100755") or kind != "blob":
                raise ValueError(f"Unreviewed source entry type: {path}")
            data = plain_path(addon, path, file=True).read_bytes()
            if git_blob(data) != blob:
                raise ValueError(f"Pinned source bytes changed: {path}")
            entries[path] = (blob, data)
    actual = set()
    for path in plain_path(addon, "src").rglob("*"):
        if path.is_symlink():
            raise ValueError(f"Symlink in FastMachines source: {path}")
        if path.is_file():
            actual.add(path.relative_to(addon).as_posix())
        elif not path.is_dir():
            raise ValueError(f"Non-regular FastMachines source: {path}")
    expected = {path for path in entries if path.startswith(("src/main/", "src/test/"))}
    if actual != expected:
        raise ValueError(f"Untracked or missing FastMachines source entries: {sorted(actual ^ expected)}")
    return entries


def adapt_imports(data):
    text = data.decode("utf-8")
    counts = {prefix: 0 for prefix in LIBRARY_IMPORTS}
    pattern = re.compile(r"(?m)^(import\s+(?:static\s+)?)" + re.escape(LIBRARY_PREFIX) + r"([^;\s]+)")

    def replace(match):
        suffix = match.group(2)
        prefix, separator, rest = suffix.partition(".")
        if prefix not in LIBRARY_IMPORTS or not separator:
            raise ValueError(f"Unreviewed released-core library import: {match.group(0)}")
        counts[prefix] += 1
        return match.group(1) + LIBRARY_IMPORTS[prefix] + "." + rest

    return pattern.sub(replace, text).encode("utf-8"), counts


def adapt_platform(path, data):
    """Keep the modern potion comparison; 26.3 never needs pre-1.20.5 APIs."""
    if path != "src/main/kotlin/net/guizhanss/fastmachines/utils/items/ItemExt.kt":
        return data, 0
    text = data.decode("utf-8")
    import_line = "import net.guizhanss.guizhanlib.minecraft.utils.MinecraftVersionUtil\n"
    old = """        if (MinecraftVersionUtil.isAtLeast(1, 20, 5)) {
            if (this.basePotionType != other.basePotionType) return true
        } else {
            if (this.basePotionData != other.basePotionData) return true
        }
"""
    if text.count(import_line) != 1 or text.count(old) != 1:
        raise ValueError("FastMachines potion compatibility anchor drift")
    text = text.replace(import_line, "").replace(
        old, "        if (this.basePotionType != other.basePotionType) return true\n"
    )
    return text.encode("utf-8"), 1


def adapt_position(path, data):
    """Use the exact operations in GuizhanLib's relocated position extensions."""
    if path != "src/main/kotlin/net/guizhanss/fastmachines/implementation/items/machines/base/FastMachineCache.kt":
        return data, 0
    text = data.decode("utf-8")
    replacements = (
        ("import net.guizhanss.guizhanlib.kt.slimefun.extensions.position\n",
         "import io.github.bakedlibs.dough.blocks.BlockPosition\n", 1),
        ("import net.guizhanss.guizhanlib.kt.slimefun.extensions.location\n", "", 1),
        ("private val pos = menu.location.position", "private val pos = BlockPosition(menu.location)", 1),
        ("pos.location", "pos.toLocation()", 2),
    )
    for old, new, count in replacements:
        if text.count(old) != count:
            raise ValueError("FastMachines shared position anchor drift")
        text = text.replace(old, new)
    return text.encode("utf-8"), 1


def stage(core, addon, project=PROJECT):
    core, addon, project = Path(core), Path(addon), Path(project)
    if core.is_symlink() or addon.is_symlink():
        raise ValueError("Source checkout roots must not be symlinks")
    core, addon, project = core.resolve(), addon.resolve(), project.resolve()
    if core == project or core == addon or core in addon.parents or addon in core.parents:
        raise ValueError("Use separate disposable core and read-only FastMachines checkouts")

    review = json.loads(plain_path(project, "licenses/fastmachines/sources.json", file=True).read_bytes())
    fastmachines = review["fastmachines"]
    pin = read_pin(project / "upstream/fastmachines.sha")
    if pin != fastmachines["commit"] or fastmachines["repository"] != "wickidcow/SF_FastMachines":
        raise ValueError("FastMachines pin and reviewed source receipt disagree")
    if git(core, "rev-parse", "HEAD").decode().strip() != read_pin(project / "upstream/legacy-core.sha"):
        raise ValueError("Disposable core does not match the exact core source pin")
    shared = review["shared_inputs"]
    if (shared["core"] != read_pin(project / "upstream/legacy-core.sha")
            or shared["infinityexpansion2"] != read_pin(project / "upstream/infinityexpansion2.sha")
            or shared["java_release"] != 25 or shared["kotlin_compiler"] != "2.3.21"):
        raise ValueError("FastMachines shared source/toolchain pins differ from reviewed inputs")
    for dependency in review["optional_api_sources"]:
        data = plain_path(project, "licenses/fastmachines/" + dependency["license_file"], file=True).read_bytes()
        if git_blob(data) != dependency["license_git_blob"]:
            raise ValueError("Optional compile API license text changed: " + dependency["license_file"])
    entries = verified_snapshot(addon, pin, fastmachines["tree"])

    # This child consumes the real compiled shared source set. It never accepts a
    # released Slimefun JAR or modifies root source/dependency/package wiring.
    build = plain_path(core, "build.gradle.kts", file=True).read_text(encoding="utf-8")
    required = (
        'kotlin("jvm") version "2.3.21"',
        "sourceCompatibility = JavaVersion.VERSION_25",
        'implementation("net.guizhanss:guizhanlib-all:2.5.0")',
        'implementation("com.jeff-media:MorePersistentDataTypes:2.4.0")',
    )
    if any(marker not in build for marker in required):
        raise ValueError("Stage the pinned shared core/IE2 sources before FastMachines")
    plain_path(core, "src/main/kotlin/net/guizhanss/infinityexpansion2/InfinityExpansion2.kt", file=True)
    settings = plain_path(core, "settings.gradle.kts", file=True)
    if settings.read_bytes() != CORE_SETTINGS.encode():
        raise ValueError("Pinned core settings anchor drift; refusing project overwrite")
    staged_settings = (
        CORE_SETTINGS + '\n// Unified FastMachines source compilation only; no runtime registration.\n'
        + f'include(":{CHILD_NAME}")\nproject(":{CHILD_NAME}").projectDir = file("{CHILD_DIR}")\n'
    )
    child = plain_path(core, CHILD_DIR)
    if child.exists():
        raise ValueError("FastMachines compile project already exists; use a fresh disposable core")

    planned = []
    counts = {prefix: 0 for prefix in LIBRARY_IMPORTS}
    kotlin_count = 0
    test_count = 0
    potion_branches = 0
    shared_positions = 0
    resources = []
    seen = set()
    source_records = []
    existing = set()
    for language in ("java", "kotlin"):
        source_root = plain_path(core, f"src/main/{language}")
        for path in source_root.rglob("*"):
            if path.is_symlink():
                raise ValueError("Symlink in shared source boundary")
            relative = path.relative_to(source_root).as_posix().casefold()
            if path.is_file() and relative.startswith(KOTLIN_ROOT.casefold()):
                raise ValueError(f"FastMachines/core source collision: {path}")
            existing.add(relative)

    def plan(relative, data):
        key = relative.casefold()
        if key in seen:
            raise ValueError(f"Case-insensitive FastMachines staging collision: {relative}")
        seen.add(key)
        planned.append((relative, data))

    for path, (blob, data) in sorted(entries.items()):
        if path.startswith(("src/main/kotlin/", "src/test/kotlin/")):
            is_test = path.startswith("src/test/")
            relative = path.split("/kotlin/", 1)[1]
            if not path.endswith(".kt") or not relative.startswith(KOTLIN_ROOT):
                raise ValueError(f"Unreviewed FastMachines Kotlin source root: {path}")
            if relative.casefold() in existing:
                raise ValueError(f"FastMachines/core source collision: {relative}")
            adapted, changes = adapt_imports(data)
            adapted, removed = adapt_platform(path, adapted)
            potion_branches += removed
            adapted, changed = adapt_position(path, adapted)
            shared_positions += changed
            for prefix, count in changes.items():
                counts[prefix] += count
            if is_test:
                test_count += 1
            else:
                kotlin_count += 1
            target = path
        elif path.startswith("src/main/resources/"):
            relative = path.removeprefix("src/main/resources/")
            resources.append(relative)
            target, adapted = f"{ASSET_ROOT}/{relative}", data
        elif path.startswith(("src/main/", "src/test/")):
            raise ValueError(f"Unreviewed FastMachines source language: {path}")
        else:
            target, adapted = f"provenance/upstream/{path}", data
        plan(target, adapted)
        source_records.append({
            "upstream_path": path, "git_blob": blob, "upstream_sha256": sha256(data),
            "staged_path": target, "staged_sha256": sha256(adapted),
        })
    if (kotlin_count != fastmachines["kotlin_files"] or test_count != fastmachines["test_kotlin_files"]
            or sorted(resources) != sorted(fastmachines["resources"])):
        raise ValueError("FastMachines source/resource inventory drift")
    if counts != fastmachines["adapted_import_counts"]:
        raise ValueError(f"FastMachines released-core import inventory drift: {counts}")
    if potion_branches != fastmachines["removed_legacy_potion_branches"]:
        raise ValueError("FastMachines legacy potion adaptation inventory drift")
    if shared_positions != fastmachines["shared_position_adapters"]:
        raise ValueError("FastMachines shared position adaptation inventory drift")
    license_data = entries["LICENSE"][1]
    if git_blob(license_data) != fastmachines["license_git_blob"]:
        raise ValueError("FastMachines license differs from its exact review receipt")
    checked_license = plain_path(project, "licenses/fastmachines/COPYING-GPLv3.txt", file=True).read_bytes()
    if checked_license != license_data:
        raise ValueError("Checked-in FastMachines license text changed")
    plan(f"{ASSET_ROOT}/COPYING-GPLv3", license_data)
    for name in ("NOTICE.md", "sources.json", "compile-api-inputs.json", "COPYING-GPLv3.txt",
                 "InfinityExpansion-GPLv3.txt", "SlimeFrame-GPLv3.txt", "SlimefunTranslation-GPLv3.txt"):
        plan(f"provenance/licenses/{name}", plain_path(project, f"licenses/fastmachines/{name}", file=True).read_bytes())
    plan("build.gradle.kts", plain_path(project, "overlay/fastmachines/compile.gradle.kts", file=True).read_bytes())
    plan("verify-staged-source.py", plain_path(project, "scripts/verify_fastmachines_stage.py", file=True).read_bytes())
    receipt = {
        "schema": 1, "module": "fastmachines", "addon_name": "FastMachines", "commit": pin,
        "source_tree": fastmachines["tree"], "kotlin_files": kotlin_count, "test_kotlin_files": test_count,
        "adapted_import_counts": counts, "shared_source_pins": review["shared_inputs"],
        "removed_legacy_potion_branches": potion_branches,
        "shared_position_adapters": shared_positions,
        "resources": sorted(resources), "runtime_registered": False, "artifact_built": False,
        "compile_status": "not-run", "files": source_records,
        "shared_root_build_sha256": sha256(build.encode("utf-8")),
        "shared_root_settings_sha256": sha256(staged_settings.encode("utf-8")),
        "staged_files": [{"path": relative, "sha256": sha256(data)} for relative, data in planned],
    }
    plan("source-receipt.json", (json.dumps(receipt, indent=2, sort_keys=True) + "\n").encode())

    # All pin, byte, inventory, collision and anchor checks precede any write.
    child.mkdir()
    for relative, data in planned:
        target = plain_path(child, relative)
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("xb") as output:
            output.write(data)
    settings.write_text(staged_settings, encoding="utf-8")
    print(f"Staged {kotlin_count} pinned FastMachines Kotlin files, {test_count} test file(s) and {len(resources)} resources in :{CHILD_NAME}.")
    print("Runtime registration and artifact packaging remain disabled.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("core", type=Path)
    parser.add_argument("addon", type=Path)
    args = parser.parse_args()
    try:
        stage(args.core, args.addon)
    except (ValueError, KeyError, OSError, subprocess.CalledProcessError) as error:
        parser.exit(1, f"FastMachines source staging rejected: {error}\n")
