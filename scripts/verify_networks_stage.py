#!/usr/bin/env python3
"""Reject source/receipt drift before compiling a retained Networks probe."""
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
    if invalidate_receipt:
        old = root / "build/reports/networksexp/compile-receipt.json"
        if old.exists():
            checked_file(root, "build/reports/networksexp/compile-receipt.json").unlink()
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
    if receipt["commit"] != review["networks"]["commit"]:
        raise ValueError("Staged source pin differs from reviewed metadata")
    shared_build = checked_file(root.parent, "build.gradle.kts").read_bytes()
    if hashlib.sha256(shared_build).hexdigest() != receipt["shared_root_build_sha256"]:
        raise ValueError("Shared root build changed after Networks staging")
    # Runtime candidates additionally bind root packaging/descriptor inputs. Root
    # Java goes through the existing formatter and its actual Gradle source task;
    # its pre-format transform hashes remain separate provenance, not this guard.
    if receipt.get("runtime_overlay"):
        guarded = receipt.get("runtime_root_guarded_inputs")
        if not guarded:
            raise ValueError("Missing Networks runtime root wiring guard")
        for entry in guarded:
            data = checked_file(root.parent, entry["path"]).read_bytes()
            if hashlib.sha256(data).hexdigest() != entry["sha256"]:
                raise ValueError("Networks runtime root wiring changed: " + entry["path"])
    print(f"Verified {len(expected)} exact Networks staged inputs before compilation.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("--invalidate-receipt", action="store_true")
    args = parser.parse_args()
    try:
        verify_stage(args.root, args.invalidate_receipt)
    except (ValueError, KeyError, OSError) as error:
        parser.exit(1, f"Networks staged-source verification rejected: {error}\n")
