#!/usr/bin/env python3
"""Prove archive gates reject real damaged candidates, without invoking a test runtime."""
import io
import json
from pathlib import Path
import sys
import zipfile
import struct

from verify_networks_jar import ASSETS, PIN, ROOT, verify_networks


def exercise(path, pin):
    with zipfile.ZipFile(path) as original:
        verify_networks(original, pin)
        records = [(info, original.read(info)) for info in original.infolist()]
    original_bytes = {info.filename: data for info, data in records}
    cases = {
        "missing module class": ({ROOT + "network/NetworkRoot.class": None}, {}),
        "changed namespaced config": ({ASSETS + "config.yml": b"not-the-reviewed-defaults: true\n"}, {}),
        "changed source pin": ({ASSETS + "source.sha": b"0" * 40 + b"\n"}, {}),
        "missing SefiLib license": ({"unified/licenses/networksexp/COPYING-GPLv3.txt": None}, {}),
        "standalone descriptor": ({}, {"unified/addons/networksexp/plugin.yml": b"name: Networks\n"}),
        "optional implementation leak": ({}, {"com/balugaq/jeg/Unexpected.class": b"forbidden compile-only input"}),
    }
    # Change a real constant-pool superclass name, retaining a well-formed class
    # file structure. A facade that inherits JavaPlugin must fail the archive gate.
    name = ROOT + "unified/NetworksHostContext.class"
    old = b"java/lang/Object"
    new = b"org/bukkit/plugin/java/JavaPlugin"
    old_utf = b"\x01" + struct.pack(">H", len(old)) + old
    if original_bytes[name].count(old_utf) != 1:
        raise AssertionError("Unexpected facade superclass constant inventory")
    bad_parent = original_bytes[name].replace(old_utf, b"\x01" + struct.pack(">H", len(new)) + new)
    cases["facade inherits JavaPlugin"] = ({name: bad_parent}, {})
    receipt = json.loads(original_bytes[ASSETS + "source-receipt.json"])
    receipt["runtime_overlay"] = False
    cases["changed source receipt"] = ({ASSETS + "source-receipt.json": json.dumps(receipt).encode()}, {})
    libraries = json.loads(dict((info.filename, data) for info, data in records)["unified/runtime-libraries.json"])
    for entry in libraries:
        if entry["file"] == "SefiLib-0.2.6.jar":
            entry["sha256"] = "0" * 64
    cases["changed SefiLib bytes receipt"] = ({"unified/runtime-libraries.json": json.dumps(libraries).encode()}, {})
    for label, (changes, extra) in cases.items():
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as mutated:
            for info, data in records:
                replacement = changes.get(info.filename, data)
                if replacement is not None:
                    mutated.writestr(info.filename, replacement)
            for name, data in extra.items():
                mutated.writestr(name, data)
        buffer.seek(0)
        try:
            with zipfile.ZipFile(buffer) as archive:
                verify_networks(archive, pin)
        except (ValueError, KeyError):
            print("Rejected damaged Networks candidate:", label)
        else:
            raise AssertionError("Networks archive gate accepted mutation: " + label)


if __name__ == "__main__":
    if not 2 <= len(sys.argv) <= 3:
        raise SystemExit("Usage: test_networks_jar_mutations.py <actual-candidate.jar> [pin]")
    exercise(Path(sys.argv[1]), sys.argv[2] if len(sys.argv) == 3 else PIN)
