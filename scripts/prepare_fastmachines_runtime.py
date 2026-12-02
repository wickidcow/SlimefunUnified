#!/usr/bin/env python3
"""Adapt a freshly staged, pinned FastMachines compile child for a shared host.

This does not activate or package the module. The original source-only receipt
and every changed pre-adapter file are retained in the disposable provenance.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re

from prepare_fastmachines_compile import CHILD_DIR, PROJECT, plain_path, sha256
from verify_fastmachines_stage import verify_stage

PACKAGE = "src/main/kotlin/net/guizhanss/fastmachines/"
RUNTIME = "overlay/fastmachines/runtime"
REPLACED = {
    PACKAGE + "FastMachines.kt",
    PACKAGE + "core/services/LocalizationService.kt",
    PACKAGE + "core/services/IntegrationService.kt",
}
HELPERS = {
    PACKAGE + "unified/" + name + ".kt" for name in (
        "FastMachinesAssets", "FastMachinesIntegrationListener", "FastMachinesLifecycle",
        "FastMachinesMessages", "FastMachinesScheduler",
    )
}
TEST = "src/test/kotlin/net/guizhanss/fastmachines/unified/FastMachinesLifecycleTest.kt"
LISTENERS = {
    "CauldronListener", "GravityListener", "HopperListener", "PlayerProfileListener",
    "SlimefunRegistryListener", "TranslationListener",
}
APPLY = '\napply(from = "runtime-adapter.gradle.kts")\n'
GRADLE = '''// FastMachines shared-host adapter remains outside the root artifact.
val verifyRuntimeAdapter = tasks.register<Exec>("verifyFastMachinesRuntimeAdapter") {
    outputs.upToDateWhen { false }
    workingDir(layout.projectDirectory)
    commandLine("python3", "verify-runtime-adapter.py", ".", "--invalidate-receipt")
}
tasks.named("compileKotlin") { dependsOn(verifyRuntimeAdapter) }
tasks.named("test") { dependsOn(verifyRuntimeAdapter) }
'''


def replace_once(text, old, new):
    if text.count(old) != 1:
        raise ValueError("FastMachines runtime anchor drift: " + old[:100])
    return text.replace(old, new)


def adapt(path, data):
    text = data.decode("utf-8")
    if path == PACKAGE + "core/services/ConfigService.kt":
        text = replace_once(text, "import net.guizhanss.guizhanlib.kt.slimefun.config.addonConfig\n",
                            "import net.guizhanss.fastmachines.unified.FastMachinesPrimaryConfig\n")
        text = replace_once(text, 'addonConfig(plugin, "config.yml") {', 'FastMachinesPrimaryConfig(plugin.dataFolder) {')
    elif path == PACKAGE + "utils/constants/Keys.kt":
        text = replace_once(text, "import net.guizhanss.fastmachines.FastMachines\n", "")
        text = replace_once(text, "NamespacedKey(FastMachines.instance, key)",
                            'requireNotNull(NamespacedKey.fromString("fastmachines:$key"))')
    elif path == PACKAGE + "implementation/tasks/FastMachineTickingTask.kt":
        text = replace_once(text, "import org.bukkit.Bukkit\n", "")
        text = replace_once(text, "Bukkit.getScheduler().runTaskTimer(FastMachines.instance, Runnable {",
                            "FastMachines.scheduler().repeat(Runnable {")
    elif path.startswith(PACKAGE + "implementation/listeners/") and Path(path).stem in LISTENERS:
        text = replace_once(text, "plugin.server.pluginManager.registerEvents(this, plugin)",
                            "plugin.registerListener(this)")
        if Path(path).stem == "TranslationListener":
            text = replace_once(text, "FastMachines.scheduler().runAsync {", "FastMachines.scheduler().run {")
    return text.encode("utf-8")


def stage(core, project=PROJECT):
    core, project = Path(core), Path(project)
    child = plain_path(core, CHILD_DIR)
    verify_stage(child)
    original_bytes = plain_path(child, "source-receipt.json", file=True).read_bytes()
    source = json.loads(original_bytes)
    if source.get("runtime_adapter") is not None:
        raise ValueError("FastMachines runtime adapter already staged")
    if (source["commit"] != "695ac4e5a8a0b3dcfc114c97b6a4f43c6254d1b6"
            or source["kotlin_files"] != 72 or source["test_kotlin_files"] != 1):
        raise ValueError("FastMachines runtime adapter requires the reviewed 72-source pin")
    if (child / "build").exists():
        raise ValueError("Stage the runtime adapter before any compiler output exists")
    planned = {}
    original_inventory = {item["path"]: item["sha256"] for item in source["staged_files"]}
    backup = {}
    changes = []

    def plan(path, data, *, replace=False):
        plain_path(child, path)
        if path in planned or (path not in original_inventory and (child / path).exists()):
            raise ValueError("Runtime staging collision: " + path)
        if path in original_inventory and not replace:
            raise ValueError("Runtime helper overwrites existing input: " + path)
        if replace:
            old = plain_path(child, path, file=True).read_bytes()
            backup["provenance/source-only/" + path] = old
            changes.append({"path": path, "before_sha256": sha256(old), "after_sha256": sha256(data)})
        planned[path] = data

    overlay = plain_path(project, RUNTIME)
    actual = set()
    for path in overlay.rglob("*"):
        if path.is_symlink():
            raise ValueError("Symlink in FastMachines runtime overlay")
        if path.is_file():
            actual.add(path.relative_to(overlay).as_posix())
    expected = REPLACED | HELPERS | {TEST}
    if actual != expected:
        raise ValueError("FastMachines runtime overlay inventory differs: " + repr(sorted(actual ^ expected)))
    for path in sorted(expected):
        plan(path, plain_path(overlay, path, file=True).read_bytes(), replace=path in REPLACED)
    for entry in source["files"]:
        path = entry["staged_path"]
        if path in REPLACED or not path.endswith(".kt"):
            continue
        before = plain_path(child, path, file=True).read_bytes()
        after = adapt(path, before)
        if before != after:
            plan(path, after, replace=True)
    # The original item declaration remains unchanged; its exact IDs are the startup collision census.
    item_text = plain_path(child, PACKAGE + "implementation/items/FMItems.kt", file=True).read_text()
    ids = ["FM_" + name for name in re.findall(r"(?m)^    val ([A-Z0-9_]+) by buildSlimefunItem<", item_text)]
    if len(ids) != len(set(ids)) or len(ids) != 24:
        raise ValueError("Pinned FastMachines item ID declaration inventory drift")
    plan("src/main/resources/unified/addons/fastmachines/item-ids-1.0.4.txt", ("\n".join(ids) + "\n").encode())
    for path, data in sorted(backup.items()):
        plan(path, data)
    plan("provenance/source-only-receipt.json", original_bytes)
    plan("runtime-adapter.gradle.kts", GRADLE.encode())
    plan("verify-runtime-adapter.py", plain_path(project, "scripts/verify_fastmachines_runtime.py", file=True).read_bytes())
    compiler = plain_path(child, "build.gradle.kts", file=True).read_bytes()
    if APPLY.encode() in compiler:
        raise ValueError("FastMachines runtime compiler hook already present")
    plan("build.gradle.kts", compiler + APPLY.encode(), replace=True)
    # The compiler script's pre-adaptation bytes are also explicit provenance.
    compiler_backup = "provenance/source-only/build.gradle.kts"
    if compiler_backup not in planned:
        plan(compiler_backup, backup[compiler_backup])
    source["runtime_adapter"] = {
        "schema": 1, "stage": "shared-host-adapter-compile-only", "activation_enabled": False,
        "runtime_registered": False, "runtime_qualified": False, "artifact_built": False,
        "source_only_receipt_sha256": sha256(original_bytes), "upstream_kotlin_sources": 72,
        "added_kotlin_sources": len(HELPERS), "added_test_sources": 1,
        "declared_item_ids": ids, "changed_files": sorted(changes, key=lambda entry: entry["path"]),
        "api_signatures": {
            "guizhanlib-all-2.5.0.jar": "c01f1a95fee2e075fe4040a78ffae87c81d6287a34acbb12eee837c5ef142080",
            "guizhanlib-kt-all-0.2.0.jar": "98c18aca891f7971fae970166e5510bd528b90af6e09c173a6f33f34423be61a",
            "SlimefunTranslation-e03b01a7b7.jar": "521d3c3dceb4e85bfc558594d6269bce0368506bb43d13f875ead4e41d01f856",
        },
    }
    for entry in source["files"]:
        if entry["staged_path"] in planned:
            entry["staged_sha256"] = sha256(planned[entry["staged_path"]])
    for path, data in planned.items():
        original_inventory[path] = sha256(data)
    source["staged_files"] = [{"path": path, "sha256": digest} for path, digest in sorted(original_inventory.items())]
    # All anchors, IDs, overlay inventory and receipt checks finish before any mutation.
    for path, data in planned.items():
        destination = plain_path(child, path)
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(data)
    (child / "source-receipt.json").write_text(json.dumps(source, indent=2, sort_keys=True) + "\n")
    verify_stage(child)
    print("FastMachines shared-host adapter staged; activation and artifact packaging remain disabled.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("core", type=Path)
    args = parser.parse_args()
    try:
        stage(args.core)
    except (ValueError, KeyError, OSError) as error:
        parser.exit(1, f"FastMachines runtime staging rejected: {error}\n")
