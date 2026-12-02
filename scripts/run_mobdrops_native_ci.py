#!/usr/bin/env python3
"""Fetch exact provided compiler inputs, then run the separate native observer.

These API JARs stay in the isolated CI workspace; none enter the Unified JAR.
Only transient download failures are retried. A checksum mismatch always fails.
"""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
LOCK = ROOT / "test-probes/mobdrops/compile-inputs.json"
HOSTS = {"repo.papermc.io", "repo.maven.apache.org"}
RETRY_CODES = {429, 500, 502, 503, 504}


def obtain_input(directory, record):
    name, digest = record["name"], record["sha256"]
    parsed = urllib.parse.urlsplit(record["url"])
    if (Path(name).name != name or not name.endswith(".jar")
            or parsed.scheme != "https" or parsed.hostname not in HOSTS
            or parsed.username is not None or parsed.password is not None
            or parsed.query or parsed.fragment or len(digest) != 64
            or any(c not in "0123456789abcdef" for c in digest)):
        raise ValueError("Invalid pinned probe compiler input")
    directory = Path(directory)
    if directory.is_symlink():
        raise ValueError("Probe compiler cache must not be a symlink")
    directory.mkdir(parents=True, exist_ok=True)
    target = directory / name
    temporary = directory / (name + ".part")
    if target.is_symlink() or temporary.is_symlink():
        raise ValueError("Probe compiler input must not be a symlink")
    if target.is_file() and hashlib.sha256(target.read_bytes()).hexdigest() == digest:
        return target
    target.unlink(missing_ok=True)
    temporary.unlink(missing_ok=True)
    for attempt in range(3):
        try:
            request = urllib.request.Request(record["url"], headers={"User-Agent": "SlimefunUnified-native-probe/1"})
            with urllib.request.urlopen(request, timeout=60) as response:
                data = response.read()
            if hashlib.sha256(data).hexdigest() != digest:
                raise ValueError("Probe compiler input SHA-256 mismatch: " + name)
            temporary.write_bytes(data)
            temporary.replace(target)
            return target
        except (urllib.error.URLError, TimeoutError) as failure:
            retry = not isinstance(failure, urllib.error.HTTPError) or failure.code in RETRY_CODES
            if not retry or attempt == 2:
                raise
            print(f"Transient provided-API download failure for {name}; retry {attempt + 1}/2", flush=True)
            time.sleep(2 ** (attempt + 1))
        finally:
            temporary.unlink(missing_ok=True)
    raise AssertionError("Unreachable download state")


def obtain_inputs(directory, lock_path=LOCK):
    lock = json.loads(Path(lock_path).read_text(encoding="utf-8"))
    inputs = lock["inputs"]
    if (lock.get("schema") != 1 or len(inputs) != 6
            or len({row["name"] for row in inputs}) != len(inputs)
            or inputs[0]["name"] != "paper-api-26.3.build.273-stable.jar"):
        raise ValueError("Unexpected native observer compiler inventory")
    return [obtain_input(directory, record) for record in inputs]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--jar", type=Path, required=True)
    parser.add_argument("--evidence", type=Path, required=True)
    parser.add_argument("--revision", required=True)
    parser.add_argument("--inputs", type=Path, default=ROOT / "build/mobdrops-probe-api")
    parser.add_argument("--accept-eula", action="store_true")
    args = parser.parse_args()
    if not args.accept_eula:
        parser.error("The native observer requires --accept-eula")
    inputs = obtain_inputs(args.inputs)
    command = [sys.executable, str(ROOT / "scripts/native_mobdrops_smoke.py"),
               "--jar", str(args.jar), "--evidence", str(args.evidence),
               "--revision", args.revision, "--paper-api", str(inputs[0]), "--accept-eula"]
    for path in inputs[1:]:
        command.extend(("--compile-dependency", str(path)))
    raise SystemExit(subprocess.run(command, check=False).returncode)


if __name__ == "__main__":
    main()
