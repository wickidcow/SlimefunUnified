#!/usr/bin/env python3
"""Stage pinned Networks in an isolated, non-packaging source compile project.

Run after prepare_ie2_compile.py in a disposable pinned core checkout. The
standalone Networks entrypoint is compiled, never instantiated or registered.
Released-core library imports and two shared-host ownership boundaries are
adapted; upstream headers, gameplay logic and resource bytes remain intact.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess


PROJECT = Path(__file__).resolve().parents[1]
CHILD_NAME = "unifiedNetworksCompile"
CHILD_DIR = ".unified-networksexp"
ASSET_ROOT = "src/main/resources/unified/addons/networksexp"
JAVA_ROOTS = (
    "com/balugaq/netex/",
    "com/ytdd9527/networksexpansion/",
    "io/github/sefiraat/networks/",
)
LIBRARY_PREFIX = "io.github.thebusybiscuit.slimefun4.libraries."
LIBRARY_IMPORTS = {
    "dough": "io.github.bakedlibs.dough",
    "paperlib": "io.papermc.lib",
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
        raise ValueError("Networks input must be a regular checkout directory")
    if git(addon, "rev-parse", "HEAD").decode().strip() != pin:
        raise ValueError("Networks checkout does not match the exact reviewed pin")
    if git(addon, "rev-parse", "HEAD^{tree}").decode().strip() != expected_tree:
        raise ValueError("Networks source tree differs from its review receipt")
    entries = {}
    for entry in git(addon, "ls-tree", "-rz", "--full-tree", "HEAD").split(b"\0"):
        if not entry:
            continue
        header, raw_path = entry.split(b"\t", 1)
        mode, kind, blob = header.decode("ascii").split()
        path = raw_path.decode("utf-8")
        if path.startswith("src/main/") or path in (
            "LICENSE", "README.md", "build.gradle.kts", "settings.gradle.kts",
            "compatibility/item-ids-2.1.111.txt",
        ):
            if mode not in ("100644", "100755") or kind != "blob":
                raise ValueError(f"Unreviewed source entry type: {path}")
            data = plain_path(addon, path, file=True).read_bytes()
            if git_blob(data) != blob:
                raise ValueError(f"Pinned source bytes changed: {path}")
            entries[path] = (blob, data)
    main = plain_path(addon, "src/main")
    actual = set()
    for path in main.rglob("*"):
        if path.is_symlink():
            raise ValueError(f"Symlink in Networks source: {path}")
        if path.is_file():
            actual.add(path.relative_to(addon).as_posix())
        elif not path.is_dir():
            raise ValueError(f"Non-regular Networks source: {path}")
    expected = {path for path in entries if path.startswith("src/main/")}
    if actual != expected:
        raise ValueError(f"Untracked or missing Networks source entries: {sorted(actual ^ expected)}")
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



DOCTOR_PATH = "src/main/java/io/github/sefiraat/networks/diagnostics/LegacyDoctorBridge.java"
KEYS_PATH = "src/main/java/io/github/sefiraat/networks/utils/Keys.java"


def replace_once(text, old, new):
    if text.count(old) != 1:
        raise ValueError("Networks ownership anchor drift: " + old)
    return text.replace(old, new, 1)


def adapt_shared_host_boundary(path, data):
    """Make scoped provider cleanup and primary key identity independent of host."""
    if path not in (DOCTOR_PATH, KEYS_PATH):
        return data
    text = data.decode("utf-8")
    if path == DOCTOR_PATH:
        text = replace_once(text, "import java.util.List;",
            "import java.util.ArrayList;\nimport java.util.IdentityHashMap;\n"
            "import java.util.List;\nimport java.util.Map;")
        text = replace_once(text, "    private LegacyDoctorBridge() {",
            "    // Unified: a host plugin can own services for multiple modules.\n"
            "    private static final Map<Networks, List<Object>> OWNED_PROVIDERS = new IdentityHashMap<>();\n\n"
            "    private LegacyDoctorBridge() {")
        text = replace_once(text,
            "public static void register(@NotNull Networks plugin) {",
            "public static synchronized void register(@NotNull Networks plugin) {\n"
            "        if (OWNED_PROVIDERS.containsKey(plugin)) {\n"
            "            return;\n"
            "        }")
        text = replace_once(text,
            "public static void unregister(@NotNull Networks plugin) {\n"
            "        Bukkit.getServicesManager().unregisterAll(plugin);",
            "public static synchronized void unregister(@NotNull Networks plugin) {\n"
            "        List<Object> providers = OWNED_PROVIDERS.get(plugin);\n"
            "        if (providers == null) {\n"
            "            return;\n"
            "        }\n"
            "        for (Object provider : providers) {\n"
            "            Bukkit.getServicesManager().unregister(provider);\n"
            "        }\n"
            "        OWNED_PROVIDERS.remove(plugin);")
        text = replace_once(text,
            "services.register(service, provider, plugin, ServicePriority.Normal);",
            "services.register(service, provider, plugin.getJavaPlugin(), ServicePriority.Normal);\n"
            "        OWNED_PROVIDERS.computeIfAbsent(plugin, ignored -> new ArrayList<>()).add(provider);")
    else:
        text = replace_once(text,
            "return new NamespacedKey(Networks.getInstance(), key);",
            "// Unified: preserve the historical Networks namespace, not the host name.\n"
            "        return new NamespacedKey(NETWORKS_ID, key);")
    return text.encode("utf-8")


def stage(core, addon, project=PROJECT):
    core, addon, project = Path(core), Path(addon), Path(project)
    if core.is_symlink() or addon.is_symlink():
        raise ValueError("Source checkout roots must not be symlinks")
    core, addon, project = core.resolve(), addon.resolve(), project.resolve()
    if core == project or core == addon or core in addon.parents or addon in core.parents:
        raise ValueError("Use separate disposable core and read-only Networks checkouts")

    review = json.loads(plain_path(project, "licenses/networksexp/sources.json", file=True).read_bytes())
    networks = review["networks"]
    pin = read_pin(project / "upstream/networksexp.sha")
    if pin != networks["commit"] or networks["repository"] != "wickidcow/SF_NetworksExp":
        raise ValueError("Networks pin and reviewed source receipt disagree")
    if git(core, "rev-parse", "HEAD").decode().strip() != read_pin(project / "upstream/legacy-core.sha"):
        raise ValueError("Disposable core does not match the exact core source pin")
    entries = verified_snapshot(addon, pin, networks["tree"])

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
        raise ValueError("Stage the pinned shared core/IE2 sources before Networks")
    plain_path(core, "src/main/kotlin/net/guizhanss/infinityexpansion2/InfinityExpansion2.kt", file=True)
    settings = plain_path(core, "settings.gradle.kts", file=True)
    if settings.read_bytes() != CORE_SETTINGS.encode():
        raise ValueError("Pinned core settings anchor drift; refusing project overwrite")
    child = plain_path(core, CHILD_DIR)
    if child.exists():
        raise ValueError("Networks compile project already exists; use a fresh disposable core")

    planned = []
    counts = {prefix: 0 for prefix in LIBRARY_IMPORTS}
    java_count = 0
    resources = []
    seen = set()
    source_records = []
    core_java = plain_path(core, "src/main/java")
    existing = {p.relative_to(core_java).as_posix().casefold() for p in core_java.rglob("*")}

    def plan(relative, data):
        key = relative.casefold()
        if key in seen:
            raise ValueError(f"Case-insensitive Networks staging collision: {relative}")
        seen.add(key)
        planned.append((relative, data))

    for path, (blob, data) in sorted(entries.items()):
        if path.startswith("src/main/java/"):
            relative = path.removeprefix("src/main/java/")
            if not path.endswith(".java") or not relative.startswith(JAVA_ROOTS):
                raise ValueError(f"Unreviewed Networks Java source root: {path}")
            if relative.casefold() in existing:
                raise ValueError(f"Networks/core Java source collision: {relative}")
            adapted, changes = adapt_imports(data)
            adapted = adapt_shared_host_boundary(path, adapted)
            for prefix, count in changes.items():
                counts[prefix] += count
            java_count += 1
            target = path
        elif path.startswith("src/main/resources/"):
            relative = path.removeprefix("src/main/resources/")
            resources.append(relative)
            target, adapted = f"{ASSET_ROOT}/{relative}", data
        elif path.startswith("src/main/"):
            raise ValueError(f"Unreviewed Networks source language: {path}")
        else:
            target, adapted = f"provenance/upstream/{path}", data
        plan(target, adapted)
        source_records.append({
            "upstream_path": path, "git_blob": blob, "upstream_sha256": sha256(data),
            "staged_path": target, "staged_sha256": sha256(adapted),
        })
    if not {DOCTOR_PATH, KEYS_PATH}.issubset(entries):
        raise ValueError("Missing reviewed Networks shared-host ownership sources")
    if java_count != networks["java_files"] or sorted(resources) != sorted(networks["resources"]):
        raise ValueError("Networks source/resource inventory drift")
    if counts != networks["adapted_import_counts"]:
        raise ValueError(f"Networks released-core import inventory drift: {counts}")
    license_data = entries["LICENSE"][1]
    if git_blob(license_data) != networks["license_git_blob"]:
        raise ValueError("Networks license differs from its exact review receipt")
    checked_license = plain_path(project, "licenses/networksexp/COPYING-GPLv3.txt", file=True).read_bytes()
    if checked_license != license_data:
        raise ValueError("Checked-in Networks/SefiLib license text changed")
    plan(f"{ASSET_ROOT}/COPYING-GPLv3", license_data)
    for name in ("NOTICE.md", "sources.json", "compile-api-inputs.json"):
        plan(f"provenance/licenses/{name}", plain_path(project, f"licenses/networksexp/{name}", file=True).read_bytes())
    plan("build.gradle.kts", plain_path(project, "overlay/networksexp/compile.gradle.kts", file=True).read_bytes())
    plan("verify-staged-source.py", plain_path(project, "scripts/verify_networks_stage.py", file=True).read_bytes())
    receipt = {
        "schema": 1, "module": "networksexp", "addon_name": "Networks", "commit": pin,
        "source_tree": networks["tree"], "java_files": java_count, "adapted_import_counts": counts,
        "resources": sorted(resources), "runtime_registered": False, "artifact_built": False,
        "shared_host_adaptations": [DOCTOR_PATH, KEYS_PATH],
        "compile_status": "not-run", "files": source_records,
        "shared_root_build_sha256": sha256(build.encode("utf-8")),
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
    settings.write_text(
        CORE_SETTINGS + '\n// Unified Networks source compilation only; no runtime registration.\n'
        + f'include(":{CHILD_NAME}")\nproject(":{CHILD_NAME}").projectDir = file("{CHILD_DIR}")\n',
        encoding="utf-8",
    )
    print(f"Staged {java_count} pinned Networks Java files and {len(resources)} resources in :{CHILD_NAME}.")
    print("Runtime registration and artifact packaging remain disabled.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("core", type=Path)
    parser.add_argument("addon", type=Path)
    args = parser.parse_args()
    try:
        stage(args.core, args.addon)
    except (ValueError, KeyError, OSError, subprocess.CalledProcessError) as error:
        parser.exit(1, f"Networks source staging rejected: {error}\n")
