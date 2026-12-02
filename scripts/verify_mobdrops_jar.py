#!/usr/bin/env python3
"""Verify compiled MobDrops in the real shared archive; native behavior is a separate gate."""
import argparse
import hashlib
import json
from pathlib import Path
import struct
import zipfile

from check_mobdrops_source import EXPECTED_PIN
from zip_entry_integrity import duplicate_entries


PROJECT = Path(__file__).resolve().parents[1]
ASSETS = "unified/addons/mobdrops/"
LICENSES = "unified/licenses/mobdrops/"
PACKAGE = "dev/walshy/sfmobdrops/"
BRIDGE = "com/wickidcow/slimefununified/runtime/UnifiedMobDrops"
SNAPSHOT = "com/wickidcow/slimefununified/mobdrops/DropSnapshotStore.class"
CORE = "io/github/thebusybiscuit/slimefun4/implementation/Slimefun"
MODULE_CLASSES = frozenset(PACKAGE + name + ".class" for name in (
    "Config", "Constants", "Guis", "MobDropsCommand", "SfMobDrops", "SfMobDrops$HostCommand",
    "drops/Drop", "drops/MobDrop",
))
RUNTIME_CLASSES = MODULE_CLASSES | {SNAPSHOT, BRIDGE + ".class"}


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def git_blob(data):
    return hashlib.sha1(b"blob " + str(len(data)).encode("ascii") + b"\0" + data).hexdigest()


def class_info(data):
    """Read JVM identities, interfaces and method references from the constant pool."""
    if data[:4] != b"\xca\xfe\xba\xbe":
        raise ValueError("Invalid JVM class header")
    major, count = struct.unpack_from(">HH", data, 6)
    pool, cursor, index = [None] * count, 10, 1
    while index < count:
        tag = data[cursor]
        cursor += 1
        if tag == 1:
            length = struct.unpack_from(">H", data, cursor)[0]
            cursor += 2
            pool[index] = (tag, data[cursor:cursor + length].decode("utf-8", errors="replace"))
            cursor += length
        elif tag in (7, 8, 16, 19, 20):
            pool[index] = (tag, struct.unpack_from(">H", data, cursor)[0])
            cursor += 2
        elif tag in (9, 10, 11, 12, 17, 18):
            pool[index] = (tag, *struct.unpack_from(">HH", data, cursor))
            cursor += 4
        elif tag in (3, 4):
            cursor += 4
        elif tag in (5, 6):
            cursor += 8
            index += 1
        elif tag == 15:
            cursor += 3
        else:
            raise ValueError(f"Unknown JVM constant tag: {tag}")
        index += 1
    flags, own, parent, interface_count = struct.unpack_from(">HHHH", data, cursor)
    name = lambda number: pool[pool[number][1]][1]
    interfaces = tuple(name(struct.unpack_from(">H", data, cursor + 8 + offset * 2)[0])
                       for offset in range(interface_count))
    methods = set()
    for entry in pool:
        if entry and entry[0] in (10, 11):
            _, owner, named = entry
            _, method_name, descriptor = pool[named]
            methods.add((name(owner), pool[method_name][1], pool[descriptor][1]))
    return {
        "major": major, "name": name(own), "parent": name(parent) if parent else None,
        "interfaces": interfaces, "flags": flags, "method_references": methods,
        "utf8": {entry[1] for entry in pool if entry and entry[0] == 1},
        "pool_end": cursor, "pool_count": count,
    }


def verify_mobdrops(archive, pin=EXPECTED_PIN, project=PROJECT):
    if pin != EXPECTED_PIN:
        raise ValueError("Unreviewed MobDrops source pin")
    names = set(archive.namelist())
    duplicates = duplicate_entries(archive)
    if duplicates:
        raise ValueError("Duplicate or unsafe archive entries: " + repr(duplicates[:8]))
    if sorted(name for name in names if name == "plugin.yml" or name.endswith("/plugin.yml")) != ["plugin.yml"]:
        raise ValueError("MobDrops must use the single shared plugin descriptor")
    if any(name.endswith(".jar") for name in names):
        raise ValueError("A nested addon or library JAR cannot implement MobDrops")
    if "name: Slimefun" not in archive.read("plugin.yml").decode():
        raise ValueError("The shared Slimefun plugin descriptor is absent")
    required = RUNTIME_CLASSES | {CORE + ".class", "com/wickidcow/slimefununified/policy/ModuleCatalog.class"}
    required |= {ASSETS + name for name in (
        "config.yml", "source.sha", "COPYING-MIT", "NOTICE.md", "upstream-plugin.yml",
        "source-receipt.json", "compile-receipt.json", "runtime-receipt.json",
    )}
    if required - names:
        raise ValueError("Missing MobDrops runtime entries: " + repr(sorted(required - names)))
    actual = {name for name in names if name.startswith(PACKAGE) and name.endswith(".class")}
    if actual != MODULE_CLASSES:
        raise ValueError("MobDrops implementation class inventory differs: " + repr(sorted(actual ^ MODULE_CLASSES)))
    if archive.read(ASSETS + "source.sha").decode().strip() != pin:
        raise ValueError("MobDrops source pin differs")
    facade = class_info(archive.read(PACKAGE + "SfMobDrops.class"))
    interfaces = {"io/github/thebusybiscuit/slimefun4/api/SlimefunAddon", "org/bukkit/event/Listener", "java/lang/AutoCloseable"}
    if facade["parent"] != "java/lang/Object" or not interfaces.issubset(facade["interfaces"]):
        raise ValueError("MobDrops is not the real shared-host facade")
    if not {"SFMobDrops", "1.0.4", "SFMobDrops/config.yml", "sfmobdrops.admin", "mobdrops", "sfmobdrops", "mobdrop", "sfmd"}.issubset(facade["utf8"]):
        raise ValueError("MobDrops historical identity/data/command constants differ")
    core = class_info(archive.read(CORE + ".class"))
    required_calls = {(BRIDGE, "start", "(L" + CORE + ";)V"), (BRIDGE, "stop", "()V")}
    if not required_calls.issubset(core["method_references"]):
        raise ValueError("Shared core does not reference actual MobDrops startup and shutdown")
    bridge = class_info(archive.read(BRIDGE + ".class"))
    if "dev.walshy.sfmobdrops.SfMobDrops" not in bridge["utf8"]:
        raise ValueError("MobDrops bridge does not activate the real source entrypoint")
    catalog = class_info(archive.read("com/wickidcow/slimefununified/policy/ModuleCatalog.class"))
    if not {"mobdrops", "MobDrops", "Daniel Walsh / WalshyDev; maintained by wickidcow",
            "https://github.com/wickidcow/SF_MobDrops"}.issubset(catalog["utf8"]):
        raise ValueError("MobDrops catalog identity or original attribution is absent")

    review = json.loads((Path(project) / "licenses/mobdrops/sources.json").read_bytes())["mobdrops"]
    for filename in ("COPYING-MIT.txt", "NOTICE.md", "sources.json", "ACTIVATION-NOTICE.md"):
        if archive.read(LICENSES + filename) != (Path(project) / "licenses/mobdrops" / filename).read_bytes():
            raise ValueError("Changed MobDrops license/provenance resource: " + filename)
    if sha256(archive.read(ASSETS + "COPYING-MIT")) != review["license_sha256"]:
        raise ValueError("Original MobDrops MIT license bytes differ")
    for original, packaged in ("src/main/resources/config.yml", "config.yml"), ("src/main/resources/plugin.yml", "upstream-plugin.yml"):
        if git_blob(archive.read(ASSETS + packaged)) != review["source_blobs"][original]:
            raise ValueError("Original MobDrops resource bytes differ: " + packaged)

    source_bytes = archive.read(ASSETS + "source-receipt.json")
    compile_bytes = archive.read(ASSETS + "compile-receipt.json")
    source, compiled = json.loads(source_bytes), json.loads(compile_bytes)
    runtime = json.loads(archive.read(ASSETS + "runtime-receipt.json"))
    if (source.get("commit") != pin or source.get("tree") != review["tree"]
            or source.get("module") != "mobdrops" or source.get("java_files") != 7
            or source.get("runtime_activation") is not True):
        raise ValueError("Missing exact MobDrops runtime source receipt")
    if {entry["upstream_path"]: entry["git_blob"] for entry in source["files"]} != review["source_blobs"]:
        raise ValueError("MobDrops original source inventory differs from the pin")
    if (compiled.get("source_pin") != pin or compiled.get("compile_status") != "passed"
            or compiled.get("configuration_snapshot_tests") != "passed" or compiled.get("java_release") != 25
            or compiled.get("source_receipt_sha256") != sha256(source_bytes)):
        raise ValueError("MobDrops compiler/test receipt does not bind the source receipt")
    if (runtime.get("source_pin") != pin or runtime.get("status") != "compiled-runtime-candidate"
            or runtime.get("java_release") != 25 or runtime.get("new_runtime_dependencies") != []
            or runtime.get("source_receipt_sha256") != sha256(source_bytes)
            or runtime.get("compile_receipt_sha256") != sha256(compile_bytes)):
        raise ValueError("MobDrops runtime class receipt does not bind the compiled candidate")
    entries = runtime.get("compiled_classes", [])
    by_name = {entry["path"]: entry["sha256"] for entry in entries}
    if set(by_name) != RUNTIME_CLASSES or len(entries) != len(by_name):
        raise ValueError("Incomplete or duplicate MobDrops runtime class receipt")
    for name, digest in by_name.items():
        data = archive.read(name)
        info = class_info(data)
        if info["major"] != 69 or info["name"] + ".class" != name:
            raise ValueError("MobDrops class identity/Java25 release differs: " + name)
        # These classes reference no relocated library namespace. Bind exactly
        # the genuine javac output, including nested HostCommand and the snapshot.
        if sha256(data) != digest:
            raise ValueError("Packaged MobDrops class differs from compiler output: " + name)
    staged_resources = {
        entry["path"].removeprefix("src/main/resources/"): entry["sha256"]
        for entry in source["staged_files"] if entry["path"].startswith("src/main/resources/")
    }
    for name, digest in staged_resources.items():
        if sha256(archive.read(name)) != digest:
            raise ValueError("MobDrops packaged resource differs from staged receipt: " + name)
    expected_assets = {name for name in staged_resources if name.startswith(ASSETS)}
    expected_assets |= {ASSETS + name for name in ("source-receipt.json", "compile-receipt.json", "runtime-receipt.json")}
    actual_assets = {name for name in names if name.startswith(ASSETS) and not name.endswith("/")}
    if actual_assets != expected_assets:
        raise ValueError("Unreceipted or missing MobDrops packaged resources")
    return len(entries)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("jar", type=Path)
    parser.add_argument("pin", nargs="?", default=EXPECTED_PIN)
    args = parser.parse_args()
    try:
        with zipfile.ZipFile(args.jar) as archive:
            count = verify_mobdrops(archive, args.pin)
    except (ValueError, KeyError, IndexError, TypeError, OSError, zipfile.BadZipFile, struct.error) as error:
        parser.exit(1, f"MobDrops archive rejected: {error}\n")
    print(f"Verified {count} genuine MobDrops Java25 runtime classes; native behavior remains a separate gate.")
