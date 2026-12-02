#!/usr/bin/env python3
"""Stage exact MobDrops sources and the shared-host facade in a disposable core.

This stages compiler inputs only. The assembler must separately call the host
start/stop hooks and include the catalog identity before native registration.
"""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

from check_mobdrops_source import EXPECTED_PIN, check, verify_checkout_head


PROJECT = Path(__file__).resolve().parents[1]
PACKAGE = "src/main/java/dev/walshy/sfmobdrops/"
ASSET_ROOT = "src/main/resources/unified/addons/mobdrops"
SNAPSHOT = "src/main/java/com/wickidcow/slimefununified/mobdrops/DropSnapshotStore.java"
RECEIPT = ".unified-mobdrops/source-receipt.json"


def git(root, *args):
    return subprocess.run(["git", "-C", str(root), *args], check=True,
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE).stdout


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def git_blob(data):
    return hashlib.sha1(b"blob " + str(len(data)).encode("ascii") + b"\0" + data).hexdigest()


def plain_path(root, relative, *, file=False):
    path = Path(root)
    relative = Path(relative)
    if relative.is_absolute() or any(p in (".", "..") for p in relative.parts):
        raise ValueError(f"Unsafe relative path: {relative}")
    if any(p.is_symlink() for p in (path, *path.parents)):
        raise ValueError(f"Symlink at source boundary: {path}")
    for component in relative.parts:
        path = path / component
        if path.is_symlink():
            raise ValueError(f"Symlink at source boundary: {path}")
    if file and not path.is_file():
        raise ValueError(f"Missing regular file: {path}")
    return path


def replace_once(text, before, after):
    if text.count(before) != 1:
        raise ValueError(f"Pinned MobDrops adaptation anchor drift: {before!r}")
    return text.replace(before, after, 1)


def adapt_config(data):
    """Keep the upstream schemas; reject an invalid candidate before publication."""
    text = data.decode("utf-8")
    text = replace_once(text, "import org.bukkit.plugin.java.JavaPlugin;",
                        "import java.util.logging.Logger;\nimport org.bukkit.configuration.file.FileConfiguration;")
    text = replace_once(text,
        "    private final JavaPlugin instance;\n\n    public Config(JavaPlugin instance) {\n        this.instance = instance;\n    }",
        "    // Unified: parse a candidate without replacing the live drop snapshot.\n"
        "    private final FileConfiguration configuration;\n"
        "    private final Logger logger;\n    private boolean invalidEntries;\n\n"
        "    public Config(FileConfiguration configuration, Logger logger) {\n"
        "        this.configuration = configuration;\n        this.logger = logger;\n    }")
    text = replace_once(text, "    public Set<MobDrop> loadConfig() {\n",
                        "    public Set<MobDrop> loadConfig() {\n        invalidEntries = false;\n")
    text = replace_once(text, 'instance.getConfig().getList("drops")', 'configuration.getList("drops")')
    if text.count("instance.getLogger()") != 2:
        raise ValueError("MobDrops config logger anchor drift")
    text = text.replace("instance.getLogger()", "logger")
    text = replace_once(text, "        return mobDrops;\n    }\n",
        "        if (invalidEntries) {\n"
        "            throw new IllegalArgumentException(\"Invalid MobDrops rules; previous snapshot retained\");\n"
        "        }\n        return mobDrops;\n    }\n")
    text = replace_once(text, "if (chance < 0.0D || chance > 100.0D)",
                        "if (!Double.isFinite(chance) || chance < 0.0D || chance > 100.0D)")
    text = replace_once(text, "    private void logSkipMsg(@Nonnull String reason) {\n",
                        "    private void logSkipMsg(@Nonnull String reason) {\n        invalidEntries = true;\n")
    return text.encode("utf-8")


def adapt_command(data):
    text = data.decode("utf-8")
    text = replace_once(text,
        "            SfMobDrops.getInstance().reloadConfig();\n"
        "            SfMobDrops.getInstance().loadDrops();\n"
        '            sender.sendMessage(Component.text("Reloaded config!", NamedTextColor.DARK_GREEN));',
        "            try {\n"
        "                SfMobDrops.getInstance().reloadDrops();\n"
        '                sender.sendMessage(Component.text("Reloaded config!", NamedTextColor.DARK_GREEN));\n'
        "            } catch (java.io.IOException | org.bukkit.configuration.InvalidConfigurationException\n"
        "                     | RuntimeException exception) {\n"
        '                SfMobDrops.getInstance().getLogger().warning("MobDrops reload rejected: " + exception.getMessage());\n'
        '                sender.sendMessage(Component.text("Reload failed; previous mob drops are still active.", NamedTextColor.RED));\n'
        "            }")
    return text.encode("utf-8")


def snapshot(addon, review):
    errors = check(addon, review["commit"]) + verify_checkout_head(addon, review["commit"])
    if errors:
        raise ValueError("; ".join(errors))
    if git(addon, "rev-parse", "HEAD^{tree}").decode().strip() != review["tree"]:
        raise ValueError("MobDrops source tree differs from the reviewed pin")
    result = {}
    for record in git(addon, "ls-tree", "-rz", "--full-tree", "HEAD").split(b"\0"):
        if not record:
            continue
        header, raw_path = record.split(b"\t", 1)
        mode, kind, blob = header.decode("ascii").split()
        path = raw_path.decode("utf-8")
        if path.startswith("src/main/") or path in ("LICENSE", "pom.xml", "README.md"):
            if mode not in ("100644", "100755") or kind != "blob":
                raise ValueError(f"Unreviewed MobDrops source type: {path}")
            data = plain_path(addon, path, file=True).read_bytes()
            if git_blob(data) != blob:
                raise ValueError(f"Pinned MobDrops source bytes changed: {path}")
            result[path] = (blob, data)
    if {path: blob for path, (blob, _) in result.items()} != review["source_blobs"]:
        raise ValueError("MobDrops source inventory differs from the reviewed Git blobs")
    return result


def stage(core, addon, project=PROJECT):
    core, addon, project = Path(core), Path(addon), Path(project)
    for root in (core, addon, project):
        plain_path(root, "")
    core, addon, project = core.resolve(), addon.resolve(), project.resolve()
    if core == project or core == addon or core in addon.parents or addon in core.parents:
        raise ValueError("Use separate disposable core and read-only MobDrops checkouts")
    review = json.loads(plain_path(project, "licenses/mobdrops/sources.json", file=True).read_bytes())["mobdrops"]
    pin = plain_path(project, "upstream/mobdrops.sha", file=True).read_text().strip()
    if pin != EXPECTED_PIN or pin != review["commit"] or review["repository"] != "wickidcow/SF_MobDrops":
        raise ValueError("MobDrops exact pin and review receipt disagree")
    core_pin = plain_path(project, "upstream/legacy-core.sha", file=True).read_text().strip()
    if git(core, "rev-parse", "HEAD").decode().strip() != core_pin:
        raise ValueError("Disposable core does not match the exact core pin")
    entries = snapshot(addon, review)
    build = plain_path(core, "build.gradle.kts", file=True).read_bytes()
    if b"sourceCompatibility = JavaVersion.VERSION_25" not in build:
        raise ValueError("Prepare the Java 25 shared core/IE2 compiler inputs first")
    plain_path(core, "src/main/kotlin/net/guizhanss/infinityexpansion2/InfinityExpansion2.kt", file=True)
    if plain_path(core, RECEIPT).exists():
        raise ValueError("MobDrops is already staged; use a fresh disposable core")

    planned, verified_inputs, records, seen = [], [], [], set()
    existing = {path.relative_to(core).as_posix().casefold(): path for path in core.rglob("*")}

    def plan(relative, data, *, allow_identical=False):
        target = plain_path(core, relative)
        folded = relative.casefold()
        if folded in seen:
            raise ValueError(f"Duplicate MobDrops stage destination: {relative}")
        seen.add(folded)
        if relative != RECEIPT:
            verified_inputs.append({"path": relative, "sha256": sha256(data)})
        parent = Path(relative).parent
        while parent != Path("."):
            occupied = existing.get(parent.as_posix().casefold())
            expected_parent = core / parent
            if occupied is not None and (occupied != expected_parent or not occupied.is_dir()):
                raise ValueError(f"MobDrops staging parent collision: {parent}")
            parent = parent.parent
        if folded in existing:
            if allow_identical and existing[folded] == target and target.is_file() and target.read_bytes() == data:
                return
            raise ValueError(f"MobDrops staging would overwrite existing file: {relative}")
        planned.append((relative, data))

    java_count = 0
    for path, (blob, data) in sorted(entries.items()):
        adapted = data
        if path.startswith(PACKAGE):
            if not path.endswith(".java"):
                raise ValueError(f"Unreviewed MobDrops source extension: {path}")
            java_count += 1
            target = path
            if path == PACKAGE + "SfMobDrops.java":
                adapted = plain_path(project, "overlay/mobdrops/" + path, file=True).read_bytes()
            elif path == PACKAGE + "Config.java":
                adapted = adapt_config(data)
            elif path == PACKAGE + "MobDropsCommand.java":
                adapted = adapt_command(data)
        elif path == "src/main/resources/config.yml":
            target = ASSET_ROOT + "/config.yml"
        elif path == "LICENSE":
            if data != plain_path(project, "licenses/mobdrops/COPYING-MIT.txt", file=True).read_bytes():
                raise ValueError("Checked-in MIT license differs from the pinned source")
            target = ASSET_ROOT + "/COPYING-MIT"
        elif path in ("src/main/resources/plugin.yml", "pom.xml", "README.md"):
            target = ".unified-mobdrops/upstream/" + path
        else:
            raise ValueError(f"Unreviewed MobDrops source root: {path}")
        plan(target, adapted)
        records.append({"upstream_path": path, "git_blob": blob,
                        "upstream_sha256": sha256(data), "staged_path": target,
                        "staged_sha256": sha256(adapted), "adapted": adapted != data})
    if java_count != review["java_files"]:
        raise ValueError("MobDrops Java inventory drift")
    plan(SNAPSHOT, plain_path(project, SNAPSHOT, file=True).read_bytes(), allow_identical=True)
    plan(ASSET_ROOT + "/source.sha", (pin + "\n").encode("ascii"))
    plan(ASSET_ROOT + "/NOTICE.md", plain_path(project, "licenses/mobdrops/NOTICE.md", file=True).read_bytes())
    plan(".unified-mobdrops/compile-receipt.gradle.kts",
         plain_path(project, "overlay/mobdrops/compile-receipt.gradle.kts", file=True).read_bytes())
    plan(".unified-mobdrops/verify-staged-source.py",
         plain_path(project, "scripts/verify_mobdrops_stage.py", file=True).read_bytes())
    plan(".unified-mobdrops/tests/dev/walshy/sfmobdrops/MobDropsConfigSelfTest.java",
         plain_path(project, "overlay/mobdrops/tests/dev/walshy/sfmobdrops/MobDropsConfigSelfTest.java", file=True).read_bytes())
    receipt = {
        "schema": 1, "module": "mobdrops", "addon_name": "MobDrops", "historical_plugin_name": "SFMobDrops",
        "commit": pin, "tree": review["tree"], "java_files": java_count, "compile_status": "not-run",
        "runtime_registered": False, "artifact_built": False, "files": records,
        "core_source_pin": core_pin, "shared_build_sha256": sha256(build),
        "staged_files": verified_inputs,
    }
    plan(RECEIPT, (json.dumps(receipt, indent=2, sort_keys=True) + "\n").encode())

    # No destination is changed until every source byte, license and collision is checked.
    for relative, data in planned:
        target = plain_path(core, relative)
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("xb") as output:
            output.write(data)
    print(f"Staged {java_count} pinned MobDrops Java inputs and the existing immutable snapshot store.")
    print("Compilation, host bootstrap wiring and native registration have not yet run.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("core", type=Path)
    parser.add_argument("addon", type=Path)
    args = parser.parse_args()
    try:
        stage(args.core, args.addon)
    except (ValueError, KeyError, OSError, subprocess.CalledProcessError) as error:
        parser.exit(1, f"MobDrops source staging rejected: {error}\n")
