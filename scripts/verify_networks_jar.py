#!/usr/bin/env python3
"""Verify the actual Networks candidate archive; this does not claim native registration."""
import argparse
import hashlib
import json
from pathlib import Path
import struct
import zipfile

from zip_entry_integrity import duplicate_entries


PIN = "9757e25a9e7f63588c7d94813dd02323bf3054d9"
ROOT = "io/github/sefiraat/networks/"
ASSETS = "unified/addons/networksexp/"
SEFI_SHA = "2f3c4d7c530504321462ccc4c710040b8db22a4564ed9c164248484fdee426c3"


def class_header(data):
    """Read declared class/superclass from real JVM structure, not substring guesses."""
    if data[:4] != b"\xca\xfe\xba\xbe":
        raise ValueError("Invalid JVM class header")
    major, count = struct.unpack_from(">HH", data, 6)
    pool = [None] * count
    cursor, index = 10, 1
    while index < count:
        tag = data[cursor]
        cursor += 1
        if tag == 1:
            length = struct.unpack_from(">H", data, cursor)[0]
            cursor += 2
            pool[index] = data[cursor:cursor + length].decode("utf-8", errors="replace")
            cursor += length
        elif tag in (7, 8, 16, 19, 20):
            pool[index] = struct.unpack_from(">H", data, cursor)[0]
            cursor += 2
        elif tag in (3, 4, 9, 10, 11, 12, 17, 18):
            cursor += 4
        elif tag in (5, 6):
            cursor += 8
            index += 1
        elif tag == 15:
            cursor += 3
        else:
            raise ValueError(f"Unknown JVM constant tag: {tag}")
        index += 1
    _, this_class, super_class = struct.unpack_from(">HHH", data, cursor)
    return major, pool[pool[this_class]], pool[pool[super_class]] if super_class else None


def verify_networks(archive, pin=PIN):
    if pin != PIN:
        raise ValueError("Unreviewed Networks source pin")
    names = set(archive.namelist())
    duplicates = duplicate_entries(archive)
    if duplicates:
        raise ValueError("Duplicate archive entries: " + repr(duplicates[:8]))
    required = {
        ROOT + "Networks.class", ROOT + "unified/NetworksHostContext.class",
        ROOT + "unified/NetworksAssets.class", ROOT + "unified/NetworksScheduler.class",
        ROOT + "unified/NetworksDiagnostics.class", ROOT + "unified/NetworksChatInput.class",
        ROOT + "unified/NetworksHudHandlers.class", ROOT + "unified/NetworksOptionalPlugins.class",
        ROOT + "integrations/infinityexpansion2/InfinityExpansion2Integration.class",
        ROOT + "internal/ie1link/StorageUnit.class", ROOT + "internal/ie1link/StorageCache.class",
        "com/wickidcow/slimefununified/runtime/UnifiedNetworks.class",
        "com/ytdd9527/networksexpansion/utils/databases/DataSource.class",
        "com/ytdd9527/networksexpansion/utils/databases/DataStorage.class",
        "com/ytdd9527/networksexpansion/utils/databases/QueryQueue.class",
        "com/balugaq/netex/utils/GuideUtil.class",
        ASSETS + "source.sha", ASSETS + "source-receipt.json", ASSETS + "compile-receipt.json",
        ASSETS + "COPYING-GPLv3", ASSETS + "config.yml", ASSETS + "lang/en-US.yml",
        ASSETS + "wiki.json", ASSETS + "textures/layer/terminal.png", ASSETS + "upstream-plugin.yml",
        ASSETS + "item-ids-2.1.111.txt",
        "unified/licenses/networksexp/COPYING-GPLv3.txt", "unified/licenses/networksexp/NOTICE.md",
        "unified/licenses/networksexp/RUNTIME-NOTICE.md", "unified/licenses/networksexp/sources.json",
    }
    if required - names:
        raise ValueError("Missing Networks runtime entries: " + repr(sorted(required - names)))
    if sorted(name for name in names if name == "plugin.yml" or name.endswith("/plugin.yml")) != ["plugin.yml"]:
        raise ValueError("Networks must share the single root plugin descriptor")
    if archive.read(ASSETS + "source.sha").decode().strip() != pin:
        raise ValueError("Networks source pin mismatch")
    major, name, parent = class_header(archive.read(ROOT + "Networks.class"))
    if major != 69 or name != ROOT + "Networks" or parent != ROOT + "unified/NetworksHostContext":
        raise ValueError("Networks must be the actual Java25 shared-host facade")
    context = archive.read(ROOT + "unified/NetworksHostContext.class")
    context_major, context_name, context_parent = class_header(context)
    if (context_major != 69 or context_name != ROOT + "unified/NetworksHostContext"
            or context_parent != "java/lang/Object"
            or b"slimefun4/api/SlimefunAddon" not in context or b"1.0.68" not in context):
        raise ValueError("Networks addon/version identity is absent")
    core = archive.read("io/github/thebusybiscuit/slimefun4/implementation/Slimefun.class")
    if b"slimefununified/runtime/UnifiedNetworks" not in core:
        raise ValueError("Networks bootstrap/shutdown bridge missing from shared core")
    for class_name in (ROOT + "utils/Keys.class",
                       "com/balugaq/netex/core/guide/GridNewStyleCustomAmountGuideOption.class",
                       ROOT + "utils/QuantumStorageDisplayManager.class"):
        if b"networks" not in archive.read(class_name):
            raise ValueError("Networks historical namespace is missing: " + class_name)
    descriptor = archive.read("plugin.yml").decode()
    for token in ("  networks:", "aliases: networksexpansion", "  networks.commands.doctor:", "  networks.admin:"):
        if token not in descriptor:
            raise ValueError("Networks command/permission metadata missing: " + token)
    source_bytes = archive.read(ASSETS + "source-receipt.json")
    source, compiled = json.loads(source_bytes), json.loads(archive.read(ASSETS + "compile-receipt.json"))
    if source.get("commit") != pin or source.get("runtime_overlay") is not True:
        raise ValueError("Missing exact Networks runtime source adaptation receipt")
    if (compiled.get("source_pin") != pin or compiled.get("compile_status") != "passed"
            or compiled.get("java_release") != 25
            or compiled.get("source_receipt_sha256") != hashlib.sha256(source_bytes).hexdigest()):
        raise ValueError("Networks compile receipt does not bind the packaged source receipt")
    classes = compiled.get("compiled_class_entries", [])
    if len(classes) < 531 or len(classes) != len(set(classes)):
        raise ValueError("Missing or duplicate Networks compiled-class inventory")
    for entry in classes:
        if entry not in names:
            raise ValueError("Dropped Networks compiled class: " + entry)
        release, declared, _ = class_header(archive.read(entry))
        if release != 69 or declared + ".class" != entry:
            raise ValueError("Networks class inventory/Java release differs: " + entry)
    for record in source["files"]:
        if record["upstream_path"].startswith("src/main/resources/"):
            target = record["staged_path"].removeprefix("src/main/resources/")
            if hashlib.sha256(archive.read(target)).hexdigest() != record["upstream_sha256"]:
                raise ValueError("Changed original Networks resource bytes: " + target)
    libraries = json.loads(archive.read("unified/runtime-libraries.json"))
    sefi = [row for row in libraries if row["file"] == "SefiLib-0.2.6.jar"]
    if len(sefi) != 1 or sefi[0]["sha256"] != SEFI_SHA:
        raise ValueError("Missing original checksum-pinned SefiLib runtime receipt")
    sefi_classes = [name for name in names if name.startswith("dev/sefiraat/sefilib/") and name.endswith(".class")]
    if len(sefi_classes) != 53:
        raise ValueError("Incomplete or duplicate SefiLib class inventory")
    for record in source["staged_files"]:
        if record["path"].startswith("src/main/resources/unified/licenses/networksexp/"):
            target = record["path"].removeprefix("src/main/resources/")
            if hashlib.sha256(archive.read(target)).hexdigest() != record["sha256"]:
                raise ValueError("Changed Networks/SefiLib license receipt: " + target)
    forbidden = (
        "io/github/mooy1/", "io/ncbpfluffybear/", "net/guizhanss/fluffymachines/", "dev/j3fftw/extrautils/",
        "dev/sefiraat/netheopoiesis/", "dev/rosewood/rosestacker/", "com/balugaq/jeg/",
        "com/bgsoftware/wildchests/", "com/bgsoftware/wildstacker/", "com/gmail/nossr50/",
        "me/ddggdd135/guguslimefunlib/", "io/github/schntgaispock/slimehud/",
        "io/github/bakedlibs/dough/", "org/objectweb/asm/",
    )
    leaked = [name for name in names if name.endswith(".jar") or (name.endswith(".class") and name.startswith(forbidden))]
    if leaked:
        raise ValueError("Networks compile API/build tool/nested implementation leaked: " + repr(sorted(leaked)[:8]))
    return len(classes)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("jar", type=Path)
    parser.add_argument("pin", nargs="?", default=PIN)
    args = parser.parse_args()
    try:
        with zipfile.ZipFile(args.jar) as archive:
            count = verify_networks(archive, args.pin)
    except (ValueError, KeyError, OSError, zipfile.BadZipFile, struct.error) as error:
        parser.exit(1, f"Networks archive rejected: {error}\n")
    print(f"Verified actual Networks shared-host candidate: {count} Java25 classes; native registration remains a separate gate.")
