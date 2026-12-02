#!/usr/bin/env python3
"""Retry only recognized transient Gradle dependency HTTP failures; never accept an artifact."""
import argparse
from dataclasses import dataclass, field
import math
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time


MAX_ATTEMPTS = 3
MAX_BACKOFF = 10.0
MAX_CLASSIFY_BYTES = 8 * 1024 * 1024
TRANSIENT = {429, 500, 502, 503, 504}
ANSI = re.compile(r"\x1b\[[0-?]*[ -/]*[@-~]")
STATUS = re.compile(r"Received status code (\d{3}) from server: [^\r\n]+\Z")
REQUEST = re.compile(r"Could not (GET|HEAD) 'https?://[^'\s]+'\.(?: (Received status code \d{3} from server: [^\r\n]+))?\Z")
CONTEXT = re.compile(
    r"(?:A problem occurred configuring (?:root project|project) '[^']+'\."
    r"|Execution failed for task '[^']+'(?: \(registered by plugin '[A-Za-z0-9_.-]+'\))?\."
    r"|Configuration cache state could not be cached: .+)\Z"
)
RESOLVE = re.compile(
    r"Could not resolve (?:all (?:artifacts|files|dependencies) for configuration '[^']+'"
    r"|[^\s:]+:[^\s:]+:[^\s]+)\.\Z"
)
RESOURCE = re.compile(
    r"(?:Could not get resource 'https?://[^'\s]+'\."
    r"|Could not parse POM ['\"]?https?://[^\s]+)\Z"
)
MORE = re.compile(r"There are [1-9]\d* more failures with identical causes\.\Z")
HARD_FAILURE = re.compile(
    r"(?im)^\s*(?:e:|error:)\s|^.*\.java:\d+:\s*error:"
    r"|\bCompilation failed\b|\bThere (?:were|are) failing tests\b"
    r"|\b(?:checksum|sha-?256|provenance|source staging|staged-source|dependency verification|receipt)"
    r"[^\r\n]*(?:failed|rejected|mismatch|differs|changed|invalid)\b"
)


@dataclass
class Decision:
    retryable: bool
    reason: str
    statuses: tuple[int, ...] = ()


@dataclass
class Cause:
    text: str
    indent: int
    children: list = field(default_factory=list)


def _cause_tree(lines):
    root = Cause("", -2)
    stack = [root]
    required_indent = None
    for line in lines:
        text = line.strip()
        if not text or text == "Configuration cache entry stored.":
            continue
        indent = len(line) - len(line.lstrip())
        if text.startswith("Required by:"):
            required_indent = indent
            continue
        if required_indent is not None and not text.startswith(">"):
            if indent > required_indent and re.match(r"(?:root project |project |buildscript\b|[^\s:]+:[^\s:]+:)", text):
                continue
        required_indent = None
        if text.startswith(">"):
            text = text[1:].strip()
        else:
            indent = -1
        # Gradle can split an HTTP exception's message at the same indentation.
        previous = stack[-1]
        request = REQUEST.fullmatch(previous.text)
        if STATUS.fullmatch(text) and request and request[2] is None and indent >= previous.indent:
            previous.children.append(Cause(text, indent))
            continue
        while len(stack) > 1 and stack[-1].indent >= indent:
            stack.pop()
        node = Cause(text, indent)
        stack[-1].children.append(node)
        stack.append(node)
    return root


def classify(output):
    """Recognize only the observed Gradle configuration/HTTP cause-tree forms."""
    text = ANSI.sub("", output)
    if HARD_FAILURE.search(text):
        return Decision(False, "compiler, test or input-verification failure is present")
    lines = text.splitlines()
    headers = [line for line in lines if re.fullmatch(r"FAILURE: Build (?:failed with an exception|completed with \d+ failures)\.", line.strip())]
    failed = [line for line in lines if re.fullmatch(r"BUILD FAILED(?: in .+)?", line.strip())]
    if len(headers) != 1 or len(failed) != 1:
        return Decision(False, "not one complete Gradle failure report")
    sections, current = [], None
    for line in lines:
        stripped = line.strip()
        if stripped == "* What went wrong:":
            current = []
            sections.append(current)
        elif stripped.startswith("* ") or stripped.startswith("BUILD FAILED") or re.fullmatch(r"={5,}", stripped):
            current = None
        elif current is not None:
            current.append(line)
    if not sections:
        return Decision(False, "missing Gradle cause section")
    statuses = []

    def visit(node, resolving=False, requesting=False):
        if MORE.fullmatch(node.text):
            return not node.children
        if CONTEXT.fullmatch(node.text):
            return bool(node.children) and all(visit(child, resolving, requesting) for child in node.children)
        if RESOLVE.fullmatch(node.text):
            return bool(node.children) and all(visit(child, True, False) for child in node.children)
        if RESOURCE.fullmatch(node.text):
            return resolving and bool(node.children) and all(visit(child, True, False) for child in node.children)
        request = REQUEST.fullmatch(node.text)
        if request:
            if not resolving:
                return False
            if request[2] is not None:
                status = int(STATUS.fullmatch(request[2])[1])
                statuses.append(status)
                return status in TRANSIENT and not node.children
            return bool(node.children) and all(visit(child, True, True) for child in node.children)
        status = STATUS.fullmatch(node.text)
        if status:
            code = int(status[1])
            statuses.append(code)
            return resolving and requesting and code in TRANSIENT and not node.children
        return False

    for section in sections:
        roots = _cause_tree(section).children
        if not roots or not all(visit(node) for node in roots):
            return Decision(False, "unrecognized, mixed or non-transient Gradle cause", tuple(sorted(set(statuses))))
    if not statuses:
        return Decision(False, "no dependency GET/HEAD HTTP failure")
    return Decision(True, "only transient dependency GET/HEAD failures", tuple(sorted(set(statuses))))


def run_attempt(command, log_path, output):
    """Stream raw combined stdout/stderr while retaining the entire attempt log."""
    with log_path.open("xb") as log:
        with subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, bufsize=0) as process:
            try:
                while chunk := process.stdout.read(65536):
                    log.write(chunk)
                    log.flush()
                    output.write(chunk)
                    output.flush()
                return process.wait()
            except BaseException:
                if process.poll() is None:
                    try:
                        process.terminate()
                        process.wait(timeout=5)
                    except subprocess.TimeoutExpired:
                        process.kill()
                        process.wait()
                    except ProcessLookupError:
                        pass
                raise


def run(command, log_directory, *, attempts=MAX_ATTEMPTS, backoff=5.0,
        output=None, messages=None, sleep=time.sleep):
    if not command or not 1 <= attempts <= MAX_ATTEMPTS:
        raise ValueError("Supply a command and 1–3 total attempts")
    if not math.isfinite(backoff) or not 0 <= backoff <= MAX_BACKOFF:
        raise ValueError("Backoff must be finite and between 0 and 10 seconds")
    output = sys.stdout.buffer if output is None else output
    messages = sys.stderr if messages is None else messages
    root = Path(log_directory)
    root.mkdir(parents=True, exist_ok=True)
    invocation = Path(tempfile.mkdtemp(prefix="gradle-", dir=root))
    for attempt in range(1, attempts + 1):
        log = invocation / f"attempt-{attempt:02d}.log"
        print(f"[gradle-http-retry] attempt {attempt}/{attempts}; log={log}", file=messages, flush=True)
        status = run_attempt(command, log, output)
        if status == 0:
            return 0
        if status < 0:
            return 128 - status
        if log.stat().st_size > MAX_CLASSIFY_BYTES:
            decision = Decision(False, "log exceeds conservative classification limit")
        else:
            decision = classify(log.read_text(encoding="utf-8", errors="replace"))
        if not decision.retryable or attempt == attempts:
            reason = "attempt limit reached" if decision.retryable else decision.reason
            print(f"[gradle-http-retry] returning status {status}: {reason}", file=messages, flush=True)
            return status
        delay = min(backoff * (2 ** (attempt - 1)), MAX_BACKOFF)
        print(f"[gradle-http-retry] dependency HTTP {decision.statuses}; retrying in {delay:g}s",
              file=messages, flush=True)
        sleep(delay)
    raise AssertionError("Bounded attempt loop did not return")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--log-dir", type=Path, required=True)
    parser.add_argument("--attempts", type=int, choices=range(1, MAX_ATTEMPTS + 1), default=MAX_ATTEMPTS)
    parser.add_argument("--backoff-seconds", type=float, default=5.0)
    parser.add_argument("command", nargs=argparse.REMAINDER)
    args = parser.parse_args()
    command = args.command[1:] if args.command[:1] == ["--"] else args.command
    try:
        return run(command, args.log_dir, attempts=args.attempts, backoff=args.backoff_seconds)
    except ValueError as error:
        parser.error(str(error))
    except FileNotFoundError as error:
        print(f"[gradle-http-retry] command/log path unavailable: {error}", file=sys.stderr)
        return 127
    except OSError as error:
        print(f"[gradle-http-retry] execution/logging failed: {error}", file=sys.stderr)
        return 126
    except KeyboardInterrupt:
        return 130


if __name__ == "__main__":
    raise SystemExit(main())
