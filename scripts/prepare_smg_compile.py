#!/usr/bin/env python3
"""Stage exact SMG sources and a dormant shared-host facade."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

from check_source_collisions import collisions
from prepare_ie2_compile import checked_tree

PROJECT = Path(__file__).resolve().parents[1]
PIN = "014a7e55a832255e6dd7fc4677b05480624a0fd7"
PACKAGE = "src/main/java/me/waleks/simplematerialgenerators/"
BLOBS = {
    "LICENSE": "f288702d2fa16d3cdf0035b15a9fcbc552cd88e7",
    "README.md": "77d7c13f4d64dd5d57495ed7f9016dc271d5412f",
    "pom.xml": "5cafb90ea220ab9d0836ea5d08030b7d3f0ca313",
    "src/main/java/me/waleks/simplematerialgenerators/SMGItemSetup.java": "7c071aa366f5a8933c3b56bf09f4063983b0ac49",
    "src/main/java/me/waleks/simplematerialgenerators/SMGItems.java": "6272fd7f6d97a2faf047d927c7b119e23f7d7799",
    "src/main/java/me/waleks/simplematerialgenerators/SimpleMaterialGenerators.java": "f77e571639af11f7eb0e62a246d344dbc308bb2c",
    "src/main/java/me/waleks/simplematerialgenerators/commands/SMGReloadCommand.java": "3a5dc0a9c91d199316d00f478c73d589134369a3",
    "src/main/java/me/waleks/simplematerialgenerators/items/BrokenGenerator.java": "6ea7d6a8609dbcf28b1fb4c5ced6a9923a52724a",
    "src/main/java/me/waleks/simplematerialgenerators/items/GeneratorMultiblock.java": "fd355de44cac8a6f6cda6240e71d3f0bed7ff50b",
    "src/main/java/me/waleks/simplematerialgenerators/items/MaterialGenerator.java": "1c69b0dc1c9db1255288dc23ab3d6fa792d519af",
    "src/main/resources/config.yml": "dca2aa7d46d55e9bcf4dc37bcd03467d9a8e3428",
    "src/main/resources/plugin.yml": "9f1878735346ac57c9f7efd9ec4f020ab3628987"
}
ASSETS = "src/main/resources/unified/addons/smg"
NOTICE = "// Modified for SlimefunUnified (2026-12-02); original authors waleks and wickidcow; GPL-3.0.\n"


def git_blob(data):
    return hashlib.sha1(b"blob " + str(len(data)).encode("ascii") + b"\0" + data).hexdigest()


def checked_file(root, relative):
    path = root
    for part in Path(relative).parts:
        path = path / part
        if path.is_symlink():
            raise ValueError(f"Symlink at SMG boundary: {path}")
    if not path.is_file():
        raise ValueError(f"Missing pinned SMG file: {path}")
    data = path.read_bytes()
    if git_blob(data) != BLOBS[relative]:
        raise ValueError(f"SMG source drift: {relative}")
    return data


def replace_once(source, old, new):
    if source.count(old) != 1:
        raise ValueError(f"SMG anchor drift: {old}")
    return source.replace(old, new, 1)


def adapt_items(source):
    source = replace_once(source,
        'new NamespacedKey(SimpleMaterialGenerators.getInstance(), "simple_material_generators")',
        'new NamespacedKey("simplematerialgenerators", "simple_material_generators")')
    source = replace_once(source,
        "// New modern-Minecraft generators. Newer materials are resolved by name so the\n"
        "    // same Java 21 JAR can still load on the 1.21.11 compatibility floor.",
        "// Optional future materials remain dynamically resolved; Unified targets 26.3+ only.")
    return NOTICE + source


def adapt_command(source):
    return NOTICE + replace_once(source, "            plugin.safeReloadConfig();",
        '            try {\n'
        '                plugin.safeReloadConfig();\n'
        '            } catch (IllegalStateException failure) {\n'
        '                plugin.getLogger().log(java.util.logging.Level.WARNING, "SMG reload failed", failure);\n'
        '                sender.sendMessage(Component.text("SMG reload failed; check the console.", NamedTextColor.RED));\n'
        '                return true;\n'
        '            }')


def stage(core, addon, project=PROJECT):
    for root in (core, addon):
        if any(p.is_symlink() for p in (root, *root.parents)):
            raise ValueError("Symlinked checkout")
    core, addon = core.resolve(), addon.resolve()
    if core == addon or core in addon.parents or addon in core.parents:
        raise ValueError("Require independent disposable checkouts")
    actual = subprocess.check_output(["git", "-C", str(addon), "rev-parse", "HEAD"], text=True).strip()
    if actual != PIN:
        raise ValueError("Unreviewed SMG checkout")
    roster = json.loads((project / "integration/addons.json").read_text())
    rows = [a for a in roster["addons"] if a["repository"] == "wickidcow/SF_SMG"]
    if len(rows) != 1 or rows[0]["baseline_source_sha"] != PIN:
        raise ValueError("SMG roster pin mismatch")
    if (project / "upstream/smg.sha").read_text().strip() != PIN:
        raise ValueError("SMG staging pin mismatch")
    for directory in ("src/main/java", "src/main/resources"):
        _, files = checked_tree(addon, directory)
        if {p.relative_to(addon).as_posix() for p in files} != {
                p for p in BLOBS if p.startswith(directory + "/")}:
            raise ValueError("Unreviewed SMG inventory")
    if collisions(core, addon):
        raise ValueError("SMG Java path collision")
    reviewed = {p: checked_file(addon, p) for p in BLOBS}
    if (project / "licenses/smg/COPYING-GPLv3").read_bytes() != reviewed["LICENSE"]:
        raise ValueError("SMG retained license differs from upstream")
    plan = {p: data for p, data in reviewed.items() if p.startswith(PACKAGE)}
    plan[PACKAGE + "SMGItems.java"] = adapt_items(plan[PACKAGE + "SMGItems.java"].decode()).encode()
    command = PACKAGE + "commands/SMGReloadCommand.java"
    plan[command] = adapt_command(plan[command].decode()).encode()
    facade = (project / "overlay/smg/SimpleMaterialGenerators.java").read_bytes()
    if b"extends JavaPlugin" in facade or b"cancelTasks(" in facade or b"getCommand(" in facade:
        raise ValueError("Standalone or host-wide ownership in SMG facade")
    plan[PACKAGE + "SimpleMaterialGenerators.java"] = facade
    plan[ASSETS + "/config.yml"] = reviewed["src/main/resources/config.yml"]
    plan[ASSETS + "/COPYING-GPLv3"] = reviewed["LICENSE"]
    existing = {p.relative_to(core).as_posix().casefold()
                for p in core.rglob("*") if p.is_file() or p.is_symlink()}
    for relative in plan:
        target = core / relative
        if relative.casefold() in existing or target.exists():
            raise ValueError(f"SMG destination collision: {relative}")
        for parent in target.parents:
            if parent == core:
                break
            if parent.is_symlink() or (parent.exists() and not parent.is_dir()):
                raise ValueError(f"Unsafe destination parent: {parent}")
    for relative, data in plan.items():
        target = core / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("xb") as output:
            output.write(data)
    receipt = {"source_sha": PIN, "upstream_blobs": BLOBS,
               "staged_sha256": {p: hashlib.sha256(data).hexdigest() for p, data in plan.items()},
               "registered": False, "runtime_qualified": False}
    (core / "unified-smg-source-receipt.json").write_text(json.dumps(receipt, indent=2) + "\n")
    print("Staged seven pinned SMG implementation sources and exact config/license; not registered.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("core", type=Path)
    parser.add_argument("addon", type=Path)
    args = parser.parse_args()
    stage(args.core, args.addon)
