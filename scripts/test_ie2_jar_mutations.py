#!/usr/bin/env python3
"""Prove the packaging gate rejects provider loss using the REAL assembled artifact."""
import copy
import io
import json
from pathlib import Path
import sys
import zipfile
from verify_ie2_jar import verify_ie2


def check(jar, pin):
    with zipfile.ZipFile(jar) as original:
        verify_ie2(original, pin)
        receipts = json.loads(original.read("unified/runtime-libraries.json"))
        services = {}
        for receipt in receipts:
            for name, providers in receipt.get("kotlin_services", {}).items():
                services.setdefault(name, set()).update(providers)
        candidates = [(name, sorted(providers)) for name, providers in services.items() if len(providers) > 1]
        if not candidates:
            raise AssertionError("Expected the pinned Kotlin reflect multi-provider service")
        name, providers = candidates[0]
        for label, changed in (("empty", b""), ("truncated", ("\n".join(providers[1:]) + "\n").encode())):
            data = io.BytesIO()
            with zipfile.ZipFile(data, "w") as damaged:
                for info in original.infolist():
                    damaged.writestr(copy.copy(info), changed if info.filename == name else original.read(info))
            data.seek(0)
            with zipfile.ZipFile(data) as damaged:
                try:
                    verify_ie2(damaged, pin)
                except ValueError as failure:
                    if not str(failure).startswith("Dropped Kotlin service providers:"):
                        raise
                else:
                    raise AssertionError(label + " Kotlin service descriptor incorrectly accepted")
            print("PASS: rejected " + label + " Kotlin service descriptor in assembled JAR")


if __name__ == "__main__":
    check(Path(sys.argv[1]), sys.argv[2])
