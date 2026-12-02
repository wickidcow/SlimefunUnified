#!/usr/bin/env python3
"""Run the strict Networks populated-storage probe against this run's product.

The exact six provided APIs are shared with the MobDrops observer. Reuse its
checksum-checked downloader, but require agreement with Networks' own API lock
before downloading anything. The observer remains separate from the product.
This wrapper records inputs/exit status, never rewrites the native receipt, and
does not promote a module or claim full runtime qualification.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import signal
import subprocess
import sys

if __package__:
    from .run_mobdrops_native_ci import obtain_inputs
else:
    from run_mobdrops_native_ci import obtain_inputs


ROOT = Path(__file__).resolve().parents[1]
API_LOCK = ROOT / "test-probes/networks/paper-api-lock.json"
DOWNLOAD_LOCK = ROOT / "test-probes/mobdrops/compile-inputs.json"
NATIVE_SCRIPT = ROOT / "scripts/native_networks_storage_smoke.py"
DEFAULT_TIMEOUT = 900


def sha256(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def obtain_networks_inputs(directory, api_lock=API_LOCK, download_lock=DOWNLOAD_LOCK):
    """Do not silently borrow changed compiler APIs from another observer."""
    expected = json.loads(Path(api_lock).read_text(encoding="utf-8"))
    download = json.loads(Path(download_lock).read_text(encoding="utf-8"))
    records = download["inputs"]
    if (expected.get("schema") != 1 or expected.get("minecraft") != "26.3"
            or expected.get("java") != 25 or len(expected["files"]) != 6
            or download.get("schema") != 1 or len(records) != 6
            or len({record["name"] for record in records}) != 6
            or {record["name"]: record["sha256"] for record in records} != expected["files"]):
        raise ValueError("Networks and shared observer compiler inventories disagree")
    # Existing downloader checks the URLs, retries only transient transport
    # failures, and verifies each cached/downloaded JAR before returning it.
    return obtain_inputs(directory, lock_path=download_lock)


def run_native(command, timeout, grace=100):
    """Stream child output; bound the harness and its server process together."""
    process = subprocess.Popen(command, start_new_session=True)
    try:
        return process.wait(timeout=timeout)
    except (subprocess.TimeoutExpired, KeyboardInterrupt) as failure:
        # Interrupt Python first, allowing run_phase's finally/Server.stop to
        # stop Paper cleanly and preserve the original native receipt/logs.
        process.send_signal(signal.SIGINT)
        try:
            process.wait(timeout=grace)
        except subprocess.TimeoutExpired:
            pass
        finally:
            # A stalled harness or server must not survive the bounded CI run.
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            process.wait(timeout=10)
        if isinstance(failure, KeyboardInterrupt):
            raise
        return 124


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--jar", type=Path, required=True)
    parser.add_argument("--jar-sha256", help="Optional independently verified artifact digest")
    parser.add_argument("--revision", required=True, help="Actual product checkout SHA, including PR merge SHA")
    parser.add_argument("--evidence", type=Path, required=True)
    parser.add_argument("--inputs", type=Path, default=ROOT / "build/networks-storage-probe-api")
    parser.add_argument("--java-home", type=Path)
    parser.add_argument("--server-jar", type=Path, help="Optional local copy; native harness verifies the server lock")
    parser.add_argument("--timeout", type=int, default=DEFAULT_TIMEOUT, help="Native subprocess budget in seconds")
    parser.add_argument("--accept-eula", action="store_true")
    args = parser.parse_args(argv)
    if not args.accept_eula or not re.fullmatch(r"[a-f0-9]{40}", args.revision):
        parser.error("An exact --revision and --accept-eula are required")
    if args.jar_sha256 is not None and not re.fullmatch(r"[a-f0-9]{64}", args.jar_sha256):
        parser.error("--jar-sha256 must be an exact lowercase SHA-256")
    if not 1 <= args.timeout <= DEFAULT_TIMEOUT:
        parser.error(f"--timeout must be between 1 and {DEFAULT_TIMEOUT} seconds")
    evidence = args.evidence.resolve()
    # Never overwrite an earlier run, successful or failed. The strict native
    # harness separately creates a fresh server/world and its own evidence dir.
    evidence.mkdir(parents=True, exist_ok=False)
    receipt = {"schema": 1, "state": "PREPARING_INPUTS", "runtime_qualified": False,
               "revision": args.revision, "runner_sha256": sha256(Path(__file__)),
               "native_receipt": "native/receipt.json", "native_returncode": None,
               "timeout_seconds": args.timeout}
    try:
        product = args.jar.resolve(strict=True)
        digest = sha256(product)
        receipt.update(unified_sha256=digest, artifact_path=str(product))
        if args.jar_sha256 is not None and args.jar_sha256 != digest:
            raise ValueError("Unified candidate differs from the supplied artifact SHA-256")
        receipt.update(provided_api_lock_sha256=sha256(API_LOCK), download_lock_sha256=sha256(DOWNLOAD_LOCK))
        inputs = obtain_networks_inputs(args.inputs)
        receipt["provided_compiler_inputs"] = [{"name": path.name, "sha256": sha256(path)} for path in inputs]
        command = [sys.executable, str(NATIVE_SCRIPT), "--jar", str(product), "--jar-sha256", digest,
                   "--revision", args.revision, "--evidence", str(evidence / "native"), "--accept-eula"]
        for path in inputs:
            command.extend(("--compile-dependency", str(path.resolve())))
        for flag, path in (("--java-home", args.java_home), ("--server-jar", args.server_jar)):
            if path is not None:
                command.extend((flag, str(path.resolve())))
        receipt.update(state="NATIVE_RUNNING", command=command)
        # Persist inputs before starting the server, including on external cancellation.
        (evidence / "ci-inputs.json").write_text(json.dumps(receipt, indent=2) + "\n")
        result = run_native(command, args.timeout)
        receipt.update(state="TIMED_OUT" if result == 124 else "NATIVE_EXITED", native_returncode=result)
        return result
    except KeyboardInterrupt:
        receipt["state"] = "INTERRUPTED"
        raise
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError) as failure:
        receipt.update(state="FAILED", error=str(failure))
        print("Networks storage CI preparation/execution failed: " + str(failure), file=sys.stderr)
        return 1
    finally:
        (evidence / "ci-inputs.json").write_text(json.dumps(receipt, indent=2) + "\n")


if __name__ == "__main__":
    raise SystemExit(main())
