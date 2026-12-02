#!/usr/bin/env python3
"""Damage a real successful MobDrops candidate and require archive-gate rejection."""
import argparse
from pathlib import Path
import struct
import tempfile
import zipfile

from verify_mobdrops_jar import ASSETS, BRIDGE, CORE, PACKAGE, class_info, verify_mobdrops


def java_plugin_parent(data):
    info = class_info(data)
    name = b"org/bukkit/plugin/java/JavaPlugin"
    extra = b"\x01" + struct.pack(">H", len(name)) + name + b"\x07" + struct.pack(">H", info["pool_count"])
    end = info["pool_end"]
    result = bytearray(data[:8] + struct.pack(">H", info["pool_count"] + 2)
                       + data[10:end] + extra + data[end:])
    struct.pack_into(">H", result, end + len(extra) + 4, info["pool_count"] + 1)
    return bytes(result)


def run_mutations(jar):
    with zipfile.ZipFile(jar) as archive:
        verify_mobdrops(archive)
        original = {name: archive.read(name) for name in archive.namelist() if not name.endswith("/")}
    cases = [
        ("missing real module class", {PACKAGE + "SfMobDrops.class": None}),
        ("changed original config", {ASSETS + "config.yml": b"drops: []\n"}),
        ("wrong source pin", {ASSETS + "source.sha": b"0" * 40 + b"\n"}),
        ("truncated MIT license", {ASSETS + "COPYING-MIT": b"MIT License\n"}),
        ("second plugin descriptor", {ASSETS + "plugin.yml": b"name: SFMobDrops\n"}),
        ("nested standalone JAR", {ASSETS + "SFMobDrops.jar": b"not permitted"}),
        ("JavaPlugin superclass", {PACKAGE + "SfMobDrops.class": java_plugin_parent(original[PACKAGE + "SfMobDrops.class"])}),
        ("missing host lifecycle calls", {CORE + ".class": original[CORE + ".class"].replace(
            BRIDGE.encode(), BRIDGE.replace("MobDrops", "MobNoops").encode())}),
        ("changed source receipt", {ASSETS + "source-receipt.json": original[ASSETS + "source-receipt.json"] + b" "}),
        ("changed compiler receipt", {ASSETS + "compile-receipt.json": original[ASSETS + "compile-receipt.json"] + b" "}),
        ("extra unreceipted implementation", {PACKAGE + "Injected.class": original[PACKAGE + "Guis.class"]}),
    ]
    with tempfile.TemporaryDirectory(prefix="mobdrops-archive-mutations-") as directory:
        damaged = Path(directory) / "damaged.jar"
        for label, changes in cases:
            entries = original | changes
            with zipfile.ZipFile(damaged, "w", compression=zipfile.ZIP_DEFLATED) as archive:
                for name, data in entries.items():
                    if data is not None:
                        archive.writestr(name, data)
            try:
                with zipfile.ZipFile(damaged) as archive:
                    verify_mobdrops(archive)
            except (ValueError, KeyError, IndexError, TypeError, OSError, zipfile.BadZipFile, struct.error):
                print("Rejected damaged MobDrops candidate: " + label)
            else:
                raise AssertionError("Damaged MobDrops archive unexpectedly passed: " + label)
    return len(cases)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("jar", type=Path)
    args = parser.parse_args()
    run_mutations(args.jar)
