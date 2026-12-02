#!/usr/bin/env python3
"""Verify every MobDrops input even when the compiler restores cached classes."""
import argparse
import hashlib
import json
from pathlib import Path


PIN = "8943594f006a443ce8a77113f76709c871d03697"
SOURCE_RECEIPT = ".unified-mobdrops/source-receipt.json"
COMPILE_RECEIPT = "build/reports/mobdrops/compile-receipt.json"
SNAPSHOT = "src/main/java/com/wickidcow/slimefununified/mobdrops/DropSnapshotStore.java"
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


def verify_stage(root, invalidate_receipt=False):
    root = Path(root)
    if any(p.is_symlink() for p in (root, *root.parents)):
        raise ValueError("MobDrops staging root or ancestor is a symlink")
    root = root.resolve()
    if invalidate_receipt and (root / COMPILE_RECEIPT).exists():
        checked_file(root, COMPILE_RECEIPT).unlink()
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
