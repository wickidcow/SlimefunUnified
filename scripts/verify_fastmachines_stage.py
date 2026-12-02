#!/usr/bin/env python3
"""Reject source/receipt drift before compiling a retained FastMachines probe."""
import argparse
import hashlib
import json
from pathlib import Path


def checked_file(root, relative):
    path = Path(relative)
    if path.is_absolute() or not path.parts or any(p in (".", "..") for p in path.parts):
        raise ValueError(f"Unsafe receipt path: {relative}")
    target = root
    for component in path.parts:
        target = target / component
        if target.is_symlink():
            raise ValueError(f"Symlink in staged input: {relative}")
    if not target.is_file():
        raise ValueError(f"Missing staged input: {relative}")
    return target


def verify_stage(root, invalidate_receipt=False):
    root = Path(root)
    if root.is_symlink():
        raise ValueError("Staged source root is a symlink")
    root = root.resolve()
    for directory in ("build", ".gradle"):
        if (root / directory).is_symlink():
            raise ValueError("Symlink at staged build boundary: " + directory)
    if invalidate_receipt:
        old = root / "build/reports/fastmachines/compile-receipt.json"
        if old.exists():
            checked_file(root, "build/reports/fastmachines/compile-receipt.json").unlink()
    receipt = json.loads(checked_file(root, "source-receipt.json").read_bytes())
    expected = {entry["path"]: entry["sha256"] for entry in receipt["staged_files"]}
    if len(expected) != len(receipt["staged_files"]):
        raise ValueError("Duplicate staged input in receipt")
    for relative, digest in expected.items():
        data = checked_file(root, relative).read_bytes()
        if hashlib.sha256(data).hexdigest() != digest:
            raise ValueError(f"Staged input differs from reviewed bytes: {relative}")
    actual = set()
    for path in root.rglob("*"):
        relative = path.relative_to(root)
        if relative.parts[0] in ("build", ".gradle") or relative.as_posix() == "source-receipt.json":
            continue
        if path.is_symlink():
            raise ValueError(f"Symlink in staged inputs: {relative}")
        if path.is_file():
            actual.add(relative.as_posix())
        elif not path.is_dir():
            raise ValueError(f"Non-regular staged input: {relative}")
    if actual != set(expected):
        raise ValueError(f"Unreceipted or missing staged inputs: {sorted(actual ^ set(expected))}")
    review = json.loads(checked_file(root, "provenance/licenses/sources.json").read_bytes())
    if receipt["commit"] != review["fastmachines"]["commit"]:
        raise ValueError("Staged source pin differs from reviewed metadata")
    if (receipt["module"] != "fastmachines" or receipt["runtime_registered"] is not False
            or receipt["artifact_built"] is not False or receipt["compile_status"] != "not-run"
            or receipt["shared_source_pins"] != review["shared_inputs"]):
        raise ValueError("Invalid source-only FastMachines receipt state")
    shared_build = checked_file(root.parent, "build.gradle.kts").read_bytes()
    if hashlib.sha256(shared_build).hexdigest() != receipt["shared_root_build_sha256"]:
        raise ValueError("Shared root build changed after FastMachines staging")
    shared_settings = checked_file(root.parent, "settings.gradle.kts").read_bytes()
    if hashlib.sha256(shared_settings).hexdigest() != receipt["shared_root_settings_sha256"]:
        raise ValueError("Shared root settings changed after FastMachines staging")
    print(f"Verified {len(expected)} exact FastMachines staged inputs before compilation.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("--invalidate-receipt", action="store_true")
    args = parser.parse_args()
    try:
        verify_stage(args.root, args.invalidate_receipt)
    except (ValueError, KeyError, OSError) as error:
        parser.exit(1, f"FastMachines staged-source verification rejected: {error}\n")
