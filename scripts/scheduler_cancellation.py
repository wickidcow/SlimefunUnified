#!/usr/bin/env python3
"""Pinned Unified-only scheduler cancellation overlay and compile-input verification."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

CORE_PIN = "f04d8077f496b5cc5e9f76bda4f8d47b5040a7c8"
SOURCE = "src/main/java/io/github/thebusybiscuit/slimefun4/implementation/scheduling/PaperScheduler.java"
ORIGINAL_BLOB = "f510fcbca94cdc3f2d231058d89d5374645421cb"
ORIGINAL_SHA256 = "46f63493989f652a83be49bb23c029d23f0317c607a20010ef8cdaa9d32c8120"
RECEIPT = "src/main/resources/unified/scheduler-cancellation-source.json"
VERIFY_SCRIPT = "unified/scheduling/verify-source.py"
REPORT = "build/reports/unified-scheduler/cancellation-tests.json"
CONTROL_REPORT = "build/reports/unified-scheduler/original-control-tests.json"
INNER_ANCHOR = "    private final class TrackedTask implements TaskHandle {\n"
OLD_CANCEL_ALL = """        for (TrackedTask task : Set.copyOf(tasks)) {
            task.cancel();
        }
"""
NEW_CANCEL_ALL = """        Throwable failure = null;
        for (TrackedTask task : Set.copyOf(tasks)) {
            try {
                task.cancel();
            } catch (RuntimeException | Error error) {
                if (failure == null) {
                    failure = error;
                } else if (failure != error) {
                    failure.addSuppressed(error);
                }
            }
        }
        // Every owner has had an attempt; unsuccessful native handles remain tracked.
        if (failure instanceof Error error) {
            throw error;
        }
        if (failure != null) {
            throw (RuntimeException) failure;
        }
"""
OLD_SUBMIT = """        TrackedTask handle = track(repeating);
        if (handle.isCancelled()) {
            return handle;
        }

        try {
            submission.accept(handle);
        } catch (RuntimeException | Error failure) {
            // A native scheduler can reject submission before returning its task handle.
            // Retire our registration without treating rejection as entity retirement.
            handle.cancel();
            throw failure;
        }
        return handle;
"""
NEW_SUBMIT = """        TrackedTask handle = track(repeating);
        if (handle.isCancelled()) {
            handle.finishSubmission();
            return handle;
        }

        try {
            submission.accept(handle);
        } catch (RuntimeException | Error failure) {
            // Preserve the original submission/attachment failure even if cleanup fails too.
            try {
                handle.cancel();
            } catch (RuntimeException | Error cleanup) {
                if (cleanup != failure) {
                    failure.addSuppressed(cleanup);
                }
            }
            throw failure;
        } finally {
            handle.finishSubmission();
        }
        return handle;
"""


def digest(data):
    return hashlib.sha256(data).hexdigest()


def core_head(core):
    return subprocess.run(["git", "-C", str(core), "rev-parse", "HEAD"], check=True,
                          capture_output=True, text=True).stdout.strip()


def checked(root, relative, exists=True):
    relative = Path(relative)
    if relative.is_absolute() or not relative.parts or ".." in relative.parts:
        raise ValueError("Unsafe scheduler overlay path")
    target = root
    for part in relative.parts:
        target = target / part
        if target.is_symlink():
            raise ValueError("Symlink in scheduler overlay path: " + str(relative))
    if exists and not target.is_file():
        raise ValueError("Missing scheduler overlay input: " + str(relative))
    return target


def replace_once(text, old, new):
    if text.count(old) != 1:
        raise ValueError("Pinned scheduler anchor changed")
    return text.replace(old, new, 1)


def adapt(original, implementation):
    if digest(original) != ORIGINAL_SHA256:
        raise ValueError("Pinned scheduler source bytes changed")
    text = original.decode("utf-8")
    text = replace_once(text, OLD_CANCEL_ALL, NEW_CANCEL_ALL)
    text = replace_once(text, OLD_SUBMIT, NEW_SUBMIT)
    if text.count(INNER_ANCHOR) != 1:
        raise ValueError("Pinned scheduler inner-class anchor changed")
    replacement = implementation.decode("utf-8")
    if replacement.count(INNER_ANCHOR) != 1 or not replacement.endswith("    }\n"):
        raise ValueError("Invalid reviewed scheduler implementation fragment")
    # Exact whole-file identity was checked above; preserve the original outer/API source.
    text = text.split(INNER_ANCHOR, 1)[0] + replacement + "}\n"
    return text.encode("utf-8")


def plan(core, project):
    """Validate without writes, so the caller can finish its combined staging preflight."""
    core, project = Path(core), Path(project)
    if core.is_symlink() or project.is_symlink():
        raise ValueError("Scheduler overlay root is a symlink")
    if core_head(core) != CORE_PIN:
        raise ValueError("Scheduler checkout differs from the exact core pin")
    original = checked(core, SOURCE).read_bytes()
    base = "overlay/scheduling/"
    inputs = {
        "unified/scheduling/TrackedTask.java.inc": checked(project, base + "TrackedTask.java.inc").read_bytes(),
        "unified/scheduling/scheduler-tests.gradle.kts": checked(project, base + "scheduler-tests.gradle.kts").read_bytes(),
        "unified/scheduling/tests/SchedulerCancellationSelfTest.java": checked(project, base + "tests/SchedulerCancellationSelfTest.java").read_bytes(),
        VERIFY_SCRIPT: checked(project, "scripts/scheduler_cancellation.py").read_bytes(),
        "unified/scheduling/original/PaperScheduler.java": original,
    }
    inputs[SOURCE] = adapt(original, inputs["unified/scheduling/TrackedTask.java.inc"])
    for relative in inputs.keys() | {RECEIPT}:
        target = checked(core, relative, exists=False)
        if relative != SOURCE and target.exists():
            raise ValueError("Scheduler overlay target already exists: " + relative)
    receipt = {
        "schema": 1, "module": "shared-core-scheduler", "core_pin": CORE_PIN,
        "original_git_blob": ORIGINAL_BLOB, "original_sha256": ORIGINAL_SHA256,
        "adapted_sha256": digest(inputs[SOURCE]),
        "scope": "cancellation ownership and retry; no platform routing or public API changes",
        "runtime_qualified": False, "native_execution": "NOT_RUN",
        "inputs": [{"path": path, "sha256": digest(data)} for path, data in sorted(inputs.items())],
    }
    inputs[RECEIPT] = (json.dumps(receipt, indent=2, sort_keys=True) + "\n").encode()
    return inputs


def apply_plan(core, inputs):
    if core_head(core) != CORE_PIN or digest(checked(Path(core), SOURCE).read_bytes()) != ORIGINAL_SHA256:
        raise ValueError("Scheduler staging source changed after preflight")
    for relative in inputs:
        target = checked(Path(core), relative, exists=False)
        if relative != SOURCE and target.exists():
            raise ValueError("Scheduler staging target changed after preflight: " + relative)
    for relative, data in inputs.items():
        target = checked(Path(core), relative, exists=False)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)


def verify(core, invalidate=False):
    core = Path(core)
    if core.is_symlink():
        raise ValueError("Scheduler core root is a symlink")
    core = core.resolve()
    if invalidate:
        for relative in (REPORT, CONTROL_REPORT):
            target = checked(core, relative, exists=False)
            if target.exists():
                if not target.is_file():
                    raise ValueError("Scheduler test receipt is not a file")
                target.unlink()
    if core_head(core) != CORE_PIN:
        raise ValueError("Scheduler checkout differs from the exact core pin")
    receipt = json.loads(checked(core, RECEIPT).read_bytes())
    if (receipt["schema"] != 1 or receipt["core_pin"] != CORE_PIN
            or receipt["original_git_blob"] != ORIGINAL_BLOB
            or receipt["original_sha256"] != ORIGINAL_SHA256
            or receipt["runtime_qualified"] is not False or receipt["native_execution"] != "NOT_RUN"):
        raise ValueError("Invalid scheduler overlay provenance")
    entries = receipt["inputs"]
    expected = {SOURCE, VERIFY_SCRIPT, "unified/scheduling/TrackedTask.java.inc",
                "unified/scheduling/scheduler-tests.gradle.kts",
                "unified/scheduling/tests/SchedulerCancellationSelfTest.java",
                "unified/scheduling/original/PaperScheduler.java"}
    if len(entries) != len(expected) or {entry["path"] for entry in entries} != expected:
        raise ValueError("Scheduler input inventory changed")
    staged_root = core / "unified/scheduling"
    actual_staged = set()
    for path in staged_root.rglob("*"):
        if path.is_symlink() or not (path.is_dir() or path.is_file()):
            raise ValueError("Invalid scheduler staged entry: " + str(path))
        if path.is_file():
            actual_staged.add(path.relative_to(core).as_posix())
    if actual_staged != {path for path in expected if path.startswith("unified/scheduling/")}:
        raise ValueError("Unreviewed scheduler staged input inventory")
    for entry in entries:
        if digest(checked(core, entry["path"]).read_bytes()) != entry["sha256"]:
            raise ValueError("Scheduler input changed: " + entry["path"])
    original = checked(core, "unified/scheduling/original/PaperScheduler.java").read_bytes()
    replacement = checked(core, "unified/scheduling/TrackedTask.java.inc").read_bytes()
    if checked(core, SOURCE).read_bytes() != adapt(original, replacement):
        raise ValueError("Scheduler compiled source differs from the reviewed anchored adaptation")
    if receipt["adapted_sha256"] != digest(checked(core, SOURCE).read_bytes()):
        raise ValueError("Scheduler adapted-source receipt changed")
    print("Verified exact pinned scheduler overlay and real JVM test inputs.")
    return receipt


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("core", type=Path)
    parser.add_argument("--invalidate-receipt", action="store_true")
    args = parser.parse_args()
    try:
        verify(args.core, args.invalidate_receipt)
    except (ValueError, KeyError, TypeError, OSError, subprocess.CalledProcessError) as error:
        parser.exit(1, "Scheduler input verification rejected: " + str(error) + "\n")
