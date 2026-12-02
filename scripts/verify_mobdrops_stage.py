#!/usr/bin/env python3
"""Verify every MobDrops input even when the compiler restores cached classes."""
import argparse
import hashlib
import json
from pathlib import Path
import re


PIN = "8943594f006a443ce8a77113f76709c871d03697"
SOURCE_RECEIPT = ".unified-mobdrops/source-receipt.json"
COMPILE_RECEIPT = "build/reports/mobdrops/compile-receipt.json"
RUNTIME_RECEIPT = "build/reports/mobdrops/runtime-receipt.json"
SNAPSHOT = "src/main/java/com/wickidcow/slimefununified/mobdrops/DropSnapshotStore.java"
BRIDGE = "src/main/java/com/wickidcow/slimefununified/runtime/UnifiedMobDrops.java"
CORE_MAIN = "src/main/java/io/github/thebusybiscuit/slimefun4/implementation/Slimefun.java"
CATALOG = "src/main/java/com/wickidcow/slimefununified/policy/ModuleCatalog.java"
START = "com.wickidcow.slimefununified.runtime.UnifiedMobDrops.start(this);"
STOP = ('lifecycleService.runShutdownStep("unified-mobdrops", '
        'com.wickidcow.slimefununified.runtime.UnifiedMobDrops::stop);')
NETWORKS_STOP = "if (!com.wickidcow.slimefununified.runtime.UnifiedNetworks.stop()) return;"
CATALOG_ENTRY = '''                new AddonModule("mobdrops", "MobDrops",
                        "Daniel Walsh / WalshyDev; maintained by wickidcow",
                        "https://github.com/wickidcow/SF_MobDrops"),'''
APPLY_COMPILE = 'apply(from = ".unified-mobdrops/compile-receipt.gradle.kts")'
APPLY_RUNTIME = 'apply(from = ".unified-mobdrops/runtime.gradle.kts")'
FORMAT_EXCLUDE = ('targetExclude("src/main/java/dev/walshy/sfmobdrops/**", '
                  f'"{SNAPSHOT}", "{BRIDGE}")')
OWNED_ROOTS = ("src/main/java/dev/walshy/sfmobdrops", "src/main/resources/unified/addons/mobdrops",
               ".unified-mobdrops")


def checked_file(root, relative):
    path = Path(relative)
    if path.is_absolute() or not path.parts or any(p in (".", "..") for p in path.parts):
        raise ValueError(f"Unsafe MobDrops receipt path: {relative}")
    target = root
    for component in path.parts:
        target = target / component
        if target.is_symlink():
            raise ValueError(f"Symlink in MobDrops staged input: {relative}")
    if not target.is_file():
        raise ValueError(f"Missing MobDrops staged input: {relative}")
    return target


def normalized(text):
    return re.sub(r"\s+", "", text)


def verify_runtime_wiring(root, *, finalized=True):
    """Guard our exact wiring while allowing separately reviewed sibling modules."""
    for relative, snippets in {
        CORE_MAIN: (START, STOP), CATALOG: (CATALOG_ENTRY,),
        "build.gradle.kts": (APPLY_COMPILE, APPLY_RUNTIME, FORMAT_EXCLUDE),
    }.items():
        content = normalized(checked_file(root, relative).read_text())
        for snippet in snippets:
            if content.count(normalized(snippet)) != 1:
                raise ValueError(f"MobDrops runtime wiring changed: {relative}: {snippet}")
    main = normalized(checked_file(root, CORE_MAIN).read_text())
    if finalized and normalized(NETWORKS_STOP) in main and main.index(normalized(STOP)) > main.index(normalized(NETWORKS_STOP)):
        raise ValueError("Finalize MobDrops shutdown before the Networks worker-retention guard")


def verify_stage(root, invalidate_receipt=False, *, finalized=True):
    root = Path(root)
    if any(p.is_symlink() for p in (root, *root.parents)):
        raise ValueError("MobDrops staging root or ancestor is a symlink")
    root = root.resolve()
    if invalidate_receipt:
        for relative in (COMPILE_RECEIPT, RUNTIME_RECEIPT):
            if (root / relative).exists():
                checked_file(root, relative).unlink()
    receipt = json.loads(checked_file(root, SOURCE_RECEIPT).read_bytes())
    if receipt["commit"] != PIN or receipt["module"] != "mobdrops" or receipt["java_files"] != 7:
        raise ValueError("MobDrops staged pin or source inventory changed")
    expected = {entry["path"]: entry["sha256"] for entry in receipt["staged_files"]}
    if len(expected) != len(receipt["staged_files"]) or SNAPSHOT not in expected:
        raise ValueError("Duplicate staged inputs or missing shared snapshot receipt")
    for relative, digest in expected.items():
        data = checked_file(root, relative).read_bytes()
        if hashlib.sha256(data).hexdigest() != digest:
            raise ValueError(f"MobDrops staged input differs from reviewed bytes: {relative}")
    for relative_root in OWNED_ROOTS:
        directory = root / relative_root
        if directory.is_symlink() or not directory.is_dir():
            raise ValueError(f"Invalid MobDrops source directory: {relative_root}")
        actual = set()
        for entry in directory.rglob("*"):
            relative = entry.relative_to(root).as_posix()
            if entry.is_symlink():
                raise ValueError(f"Symlink in MobDrops staged tree: {relative}")
            if entry.is_file() and relative != SOURCE_RECEIPT:
                actual.add(relative)
            elif not entry.is_file() and not entry.is_dir():
                raise ValueError(f"Non-regular MobDrops staged input: {relative}")
        selected = {path for path in expected if path.startswith(relative_root + "/")}
        if actual != selected:
            raise ValueError(f"Unreceipted or missing MobDrops inputs: {sorted(actual ^ selected)}")
    java = [path for path in expected if path.startswith(OWNED_ROOTS[0] + "/")]
    if len(java) != 7 or any(not path.endswith(".java") for path in java):
        raise ValueError("MobDrops receipt must contain exactly seven Java inputs")
    if receipt.get("runtime_activation"):
        required = {BRIDGE, ".unified-mobdrops/runtime.gradle.kts"}
        if not required.issubset(expected):
            raise ValueError("Missing MobDrops runtime implementation or packaging guard")
        verify_runtime_wiring(root, finalized=finalized)
    print(f"Verified {len(expected)} exact MobDrops staged inputs and complete owned inventories.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("--invalidate-receipt", action="store_true")
    args = parser.parse_args()
    try:
        verify_stage(args.root, args.invalidate_receipt)
    except (ValueError, KeyError, OSError) as error:
        parser.exit(1, f"MobDrops staged-source verification rejected: {error}\n")
