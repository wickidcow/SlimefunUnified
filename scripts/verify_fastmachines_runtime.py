#!/usr/bin/env python3
"""Verify dormant FastMachines shared-host inputs and actual compiler/lifecycle output."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import struct
import xml.etree.ElementTree as ET

PREFIX = "net/guizhanss/fastmachines/"
MAIN = "src/main/kotlin/" + PREFIX
SOURCE_PIN = "695ac4e5a8a0b3dcfc114c97b6a4f43c6254d1b6"
LIFECYCLE_CLASS = "net.guizhanss.fastmachines.unified.FastMachinesLifecycleTest"
LIFECYCLE_TESTS = {
    "startup failure closes only owned resources and keeps original failure()",
    "cleanup continues after failure and preserves startup exception()",
    "detaching a provider releases its listener exactly once()",
    "closed scope rejects registration restart and queued callbacks()",
    "lifecycle changes require the owning server thread()",
    "reentrant close during startup cannot publish a running module()",
    "failed cleanup stays owned while callbacks close and successful owners are not retried()",
    "failed provider detach remains owned until retry succeeds()",
    "reentrant cleanup closes every owner exactly once()",
}
COMPILE = "build/reports/fastmachines/compile-receipt.json"
RECEIPT = "build/reports/fastmachines/runtime-adapter-compile-receipt.json"
SENTINELS = {
    PREFIX + name + ".class" for name in (
        "FastMachines", "implementation/items/FMItems", "core/recipes/AllocationPlannerKt",
        "unified/FastMachinesLifecycle", "unified/FastMachinesScheduler", "unified/FastMachinesAssets",
        "unified/FastMachinesMessages", "unified/FastMachinesIntegrationListener",
    )
}


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def checked(root, relative):
    path = root
    require(not Path(relative).is_absolute() and ".." not in Path(relative).parts, "Unsafe runtime receipt path")
    for part in Path(relative).parts:
        path = path / part
        require(not path.is_symlink(), "Symlink in runtime input: " + relative)
    require(path.is_file(), "Missing runtime input: " + relative)
    return path


def class_identity(data):
    """Read class ownership from actual Java bytecode, without loading Bukkit classes."""
    require(len(data) >= 10 and data[:4] == b"\xca\xfe\xba\xbe", "Invalid compiled class")
    require(struct.unpack_from(">H", data, 6)[0] == 69, "Runtime adapter must compile for Java25")
    count = struct.unpack_from(">H", data, 8)[0]
    pool, offset, index = {}, 10, 1
    try:
        while index < count:
            tag, offset = data[offset], offset + 1
            if tag == 1:
                size = struct.unpack_from(">H", data, offset)[0]
                offset += 2
                pool[index] = data[offset:offset + size].decode("utf-8", errors="surrogateescape")
                offset += size
            elif tag in (7, 8, 16, 19, 20):
                pool[index] = struct.unpack_from(">H", data, offset)[0]
                offset += 2
            elif tag in (3, 4, 9, 10, 11, 12, 17, 18):
                offset += 4
            elif tag in (5, 6):
                offset += 8
                index += 1
            elif tag == 15:
                offset += 3
            else:
                raise ValueError("Unknown class constant tag")
            index += 1
        _, this, parent, interface_count = struct.unpack_from(">HHHH", data, offset)
        offset += 8
        interfaces = [struct.unpack_from(">H", data, offset + 2 * index)[0] for index in range(interface_count)]
        return pool[pool[this]], pool[pool[parent]], {pool[pool[index]] for index in interfaces}
    except (IndexError, KeyError, struct.error) as error:
        raise ValueError("Truncated class identity") from error


def verify(root, invalidate=False):
    root = Path(root)
    require(not root.is_symlink(), "Runtime adapter root is a symlink")
    root = root.resolve()
    # A failed recheck must not leave an older success claim in a retained child.
    if invalidate and (root / RECEIPT).exists():
        checked(root, RECEIPT).unlink()
    # Reuse the exact staged verifier copied by the reviewed source stager.
    script = checked(root, "verify-staged-source.py")
    # Execute the checked source directly: importing it would create an unreceipted
    # __pycache__ inside the deliberately exact staged-input boundary.
    namespace = {"__name__": "fastmachines_staged_verifier", "__file__": str(script)}
    exec(compile(script.read_bytes(), str(script), "exec"), namespace)
    namespace["verify_stage"](root)
    source = json.loads(checked(root, "source-receipt.json").read_bytes())
    runtime = source["runtime_adapter"]
    require(source["commit"] == SOURCE_PIN and runtime["schema"] == 1
            and runtime["stage"] == "shared-host-adapter-compile-only"
            and all(runtime[key] is False for key in ("activation_enabled", "runtime_registered", "runtime_qualified", "artifact_built"))
            and runtime["upstream_kotlin_sources"] == 72 and runtime["added_kotlin_sources"] == 5
            and runtime["added_test_sources"] == 1, "Invalid dormant runtime adapter state")
    original_bytes = checked(root, "provenance/source-only-receipt.json").read_bytes()
    original = json.loads(original_bytes)
    require(runtime["source_only_receipt_sha256"] == sha256(original_bytes) and original["commit"] == SOURCE_PIN
            and original["runtime_registered"] is False and original["artifact_built"] is False,
            "Original source-only provenance changed")
    before = {entry["upstream_path"]: entry for entry in original["files"]}
    after = {entry["upstream_path"]: entry for entry in source["files"]}
    require(set(before) == set(after), "An upstream implementation/resource disappeared")
    for path, entry in before.items():
        require(all(entry[key] == after[path][key] for key in ("upstream_path", "git_blob", "upstream_sha256", "staged_path")),
                "Upstream provenance or identity changed: " + path)
    changed = runtime["changed_files"]
    require(len(changed) == 13 and len({item["path"] for item in changed}) == 13,
            "Unexpected FastMachines lifecycle adaptation inventory")
    for entry in changed:
        old = checked(root, "provenance/source-only/" + entry["path"]).read_bytes()
        new = checked(root, entry["path"]).read_bytes()
        require(sha256(old) == entry["before_sha256"] and sha256(new) == entry["after_sha256"],
                "Lifecycle adaptation provenance changed: " + entry["path"])
    require(len(list((root / "src/main/kotlin").rglob("*.kt"))) == 77
            and len(list((root / "src/test/kotlin").rglob("*.kt"))) == 2,
            "Actual Kotlin source/test inventory differs")
    ids = checked(root, "src/main/resources/unified/addons/fastmachines/item-ids-1.0.4.txt").read_text().splitlines()
    declarations = checked(root, MAIN + "implementation/items/FMItems.kt").read_text()
    actual_ids = ["FM_" + name for name in re.findall(r"(?m)^    val ([A-Z0-9_]+) by buildSlimefunItem<", declarations)]
    require(ids == runtime["declared_item_ids"] == actual_ids and len(set(ids)) == 24,
            "Historical FastMachines item declarations changed")
    # Provider API classfiles stay compiler inputs, not source or packaging input.
    require(not any(path.suffix in (".jar", ".class") for path in (root / "src").rglob("*")),
            "Binary implementation included as runtime source")
    return source


def write_receipt(root):
    root = Path(root).resolve()
    source = verify(root)
    compiler_bytes = checked(root, COMPILE).read_bytes()
    compiler = json.loads(compiler_bytes)
    require(compiler["source_pin"] == SOURCE_PIN and compiler["compile_status"] == "passed"
            and compiler["source_receipt_sha256"] == sha256(checked(root, "source-receipt.json").read_bytes())
            and compiler["java_release"] == 25
            and all(compiler[key] is False for key in ("runtime_registered", "artifact_built", "runtime_qualified")),
            "Missing successful actual runtime-adapter compiler receipt")
    class_root = root / "build/classes/kotlin/main"
    require(not class_root.is_symlink() and not any(path.is_symlink() for path in class_root.rglob("*")),
            "Symlink in compiled runtime classes")
    actual = {path.relative_to(class_root).as_posix(): sha256(path.read_bytes()) for path in class_root.rglob("*.class")}
    recorded = {entry["path"]: entry["sha256"] for entry in compiler["compiled_classes"]}
    require(actual == recorded and len(recorded) == len(compiler["compiled_classes"])
            and SENTINELS.issubset(actual), "Compiled class inventory differs")
    facade = checked(root, "build/classes/kotlin/main/" + PREFIX + "FastMachines.class").read_bytes()
    name, parent, interfaces = class_identity(facade)
    require(name == PREFIX + "FastMachines" and parent == "java/lang/Object"
            and interfaces == {"io/github/thebusybiscuit/slimefun4/api/SlimefunAddon", "java/lang/AutoCloseable"},
            "FastMachines still inherits standalone plugin lifecycle")
    xml = checked(root, "build/test-results/test/TEST-" + LIFECYCLE_CLASS + ".xml").read_bytes()
    try:
        suite = ET.fromstring(xml)
    except ET.ParseError as error:
        raise ValueError("Invalid actual lifecycle test XML") from error
    cases = suite.findall("testcase")
    require(suite.get("name") == LIFECYCLE_CLASS and suite.get("tests") == str(len(LIFECYCLE_TESTS))
            and all(suite.get(key) == "0" for key in ("failures", "errors", "skipped"))
            and len(cases) == len(LIFECYCLE_TESTS) and {case.get("name") for case in cases} == LIFECYCLE_TESTS
            and all(case.get("classname") == LIFECYCLE_CLASS and len(case) == 0 for case in cases),
            "All actual lifecycle cases must pass without skips")
    receipt = {
        "schema": 1, "module": "fastmachines", "stage": "shared-host-adapter-compile-only",
        "source_pin": SOURCE_PIN, "shared_source_pins": source["shared_source_pins"],
        "compile_status": "passed", "activation_enabled": False, "runtime_registered": False,
        "runtime_qualified": False, "artifact_built": False, "java_release": 25,
        "upstream_kotlin_sources": 72, "added_kotlin_sources": 5,
        "compiled_class_count": len(actual), "compiled_classes": compiler["compiled_classes"],
        "source_receipt_sha256": compiler["source_receipt_sha256"],
        "compiler_receipt_sha256": sha256(compiler_bytes), "facade_class_sha256": sha256(facade),
        "facade_superclass": parent, "facade_interfaces": sorted(interfaces),
        "lifecycle_tests": {"passed": len(LIFECYCLE_TESTS), "failed": 0, "skipped": 0, "names": sorted(LIFECYCLE_TESTS), "xml_sha256": sha256(xml)},
        "upstream_allocation_tests": compiler["upstream_allocation_tests"],
    }
    target = root / RECEIPT
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n")
    print(f"Actual FastMachines shared-host adapter compiled; {len(LIFECYCLE_TESTS)} lifecycle and four upstream allocation tests passed. No activation or artifact.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("--invalidate-receipt", action="store_true")
    parser.add_argument("--write-compile-receipt", action="store_true")
    args = parser.parse_args()
    try:
        if args.write_compile_receipt:
            write_receipt(args.root)
        else:
            verify(args.root, args.invalidate_receipt)
    except (ValueError, KeyError, TypeError, OSError) as error:
        parser.exit(1, f"FastMachines runtime adapter verification rejected: {error}\n")
