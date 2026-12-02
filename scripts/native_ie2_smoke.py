#!/usr/bin/env python3
"""Bounded Paper 26.3 bootstrap/registration probe in a NEW isolated server directory.

This does not certify saved machines/items, migration, anti-dupe, or scheduler safety.
The second boot disables both IE2 player-policy flags without removing registration.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import threading
import time
import urllib.error
import urllib.request

ROOT = Path(__file__).resolve().parent.parent
USER_AGENT = "SlimefunUnified-native-probe/1 (https://github.com/wickidcow/SlimefunUnified)"
ANSI = re.compile(r"\x1b\[[0-?]*[ -/]*[@-~]|\u00a7[0-9a-fk-or]", re.IGNORECASE)
CENSUS = re.compile(r"Unified IE2 registry: ([^\r\n]+)")
PAPER_VERSION = re.compile(
    r"This server is running Paper version 26\.3-\d+[^\r\n]*"
    r"\(Implementing API version 26\.3(?:[.\-][^\r\n)]*)?\)"
)
BAD_LOG = re.compile(
    r"\b(?:ERROR|SEVERE)\]|\bSEVERE\b|has caused an Error!|Registering .+ has failed!|"
    r"Failed to (?:properly load this Item|load newly registered IE2 item)|"
    r"NoClassDefFoundError|ExceptionInInitializerError|NoSuchMethodError|"
    r"Error occurred while (?:enabling|disabling)|Exception in thread"
)
REQUIRED_HEALTH = (
    "Readiness: READY", "Lifecycle: RUNNING /", "Lifecycle failures: startup 0 | shutdown 0",
    "Registry: Finalized |", "Storage: Ready |", "accepting tasks: Yes",
    "Machine failures: active 0 | paused 0 | observed 0",
    "Addon callback failures observed: 0 | active addon records: 0",
)
COMMANDS = ("version", "ie2 doctor status", "sf doctor core", "sf doctor status", "sf doctor addons status")


def sha256(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as data:
        for chunk in iter(lambda: data.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def census(text):
    matches = CENSUS.findall(ANSI.sub("", text))
    if not matches:
        return None
    fields = dict(field.split("=", 1) for field in matches[-1].split("; "))
    for key in ("registered", "enabled", "duplicate-ids", "identity-mismatches", "mob-card-recipes",
                "mob-card-duplicates", "mob-card-missing", "mob-card-disabled", "mob-card-invalid"):
        fields[key] = int(fields[key])
    if fields["registered"] <= 0 or fields["enabled"] <= 0:
        raise ValueError("IE2 did not register enabled items")
    if fields["duplicate-ids"] or fields["identity-mismatches"]:
        raise ValueError("IE2 registry identity conflicts")
    if fields["mob-card-recipes"] <= 0 or any(fields[key] for key in
                                             ("mob-card-duplicates", "mob-card-missing", "mob-card-disabled", "mob-card-invalid")):
        raise ValueError("IE2 mob-card recipes did not load exactly once for enabled cards: " + repr(fields))
    if fields.get("sentinels") != "4/4" or fields.get("closed") != "false" or fields.get("bound") != "true":
        raise ValueError("IE2 facade/sentinel registration incomplete")
    if not re.fullmatch(r"[0-9a-f]{64}", fields.get("ids-sha256", "")):
        raise ValueError("Missing IE2 canonical ID digest")
    return fields


class Server:
    def __init__(self, directory, java, report):
        self.lines = []
        self.report = report
        self.process = subprocess.Popen(
            [java, "-Xms512M", "-Xmx2G", "-XX:ActiveProcessorCount=2", "-Dfile.encoding=UTF-8",
             "-jar", "server.jar", "--nogui"], cwd=directory,
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            text=True, encoding="utf-8", errors="replace", bufsize=1,
        )
        self.reader = threading.Thread(target=self._read, daemon=True)
        self.reader.start()

    def _read(self):
        with self.report.open("w", encoding="utf-8") as log:
            for line in self.process.stdout:
                log.write(line)
                log.flush()
                self.lines.append(ANSI.sub("", line))

    def send(self, command):
        if self.process.poll() is not None:
            raise RuntimeError("Server exited before command: " + command)
        self.process.stdin.write(command + "\n")
        self.process.stdin.flush()

    def wait_for(self, predicate, timeout, start=0):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            text = "".join(self.lines[start:])
            if predicate(text):
                return text
            if self.process.poll() is not None:
                raise RuntimeError("Server exited unexpectedly: " + str(self.process.returncode))
            time.sleep(0.2)
        raise TimeoutError("Server did not reach the expected state")

    def stop(self):
        try:
            if self.process.poll() is None:
                try:
                    self.send("save-all flush")
                    self.send("stop")
                except (OSError, RuntimeError):
                    # A process-exit race must still reach wait/reap and reader cleanup.
                    pass
            code = self.process.wait(timeout=75)
        except subprocess.TimeoutExpired:
            self.process.terminate()
            try:
                self.process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                self.process.kill()
                self.process.wait(timeout=10)
            raise TimeoutError("Server did not stop cleanly")
        finally:
            self.reader.join(timeout=5)
        if code != 0:
            raise RuntimeError("Server exit code " + str(code))


def probe(directory, java, reports, phase, policy_enabled):
    server = Server(directory, java, reports / (phase + ".log"))
    try:
        server.wait_for(lambda text: "Done (" in text, 240)
        deadline = time.monotonic() + 90
        observed = None
        while time.monotonic() < deadline:
            start = len(server.lines)
            for command in COMMANDS:
                server.send(command)
            block = server.wait_for(lambda text: "Previous clean shutdown:" in text and
                                    "Addon callback failures observed:" in text and CENSUS.search(text) and
                                    PAPER_VERSION.search(text), 15, start)
            if all(token in block for token in REQUIRED_HEALTH):
                observed = census(block)
                break
            time.sleep(3)
        if observed is None:
            raise RuntimeError("Core did not reach finalized healthy readiness")
        if not PAPER_VERSION.search(block):
            raise RuntimeError("Native server identity is not Paper 26.3")
        if phase == "restart" and "Previous clean shutdown: Yes" not in block:
            raise RuntimeError("Core did not recognize previous clean shutdown")
        expected = str(policy_enabled).lower()
        if observed.get("guide-visible") != expected or observed.get("player-crafting") != expected:
            raise RuntimeError("IE2 player policy flags were not read")
        # Let scheduled startup work run, then capture fresh diagnostics before shutdown.
        time.sleep(5)
        start = len(server.lines)
        server.send("ie2 doctor status")
        server.send("sf doctor core")
        final = server.wait_for(lambda text: "Addon callback failures observed:" in text and CENSUS.search(text), 15, start)
        if not all(token in final for token in REQUIRED_HEALTH) or census(final) != observed:
            raise RuntimeError("IE2 registry or runtime health changed after startup")
        (reports / (phase + "-diagnostics.txt")).write_text(block + final, encoding="utf-8")
    except Exception:
        print("Native " + phase + " log tail:\n" + "".join(server.lines[-160:]), flush=True)
        raise
    finally:
        server.stop()
    failures = [line.strip() for line in server.lines if BAD_LOG.search(line)]
    if failures:
        raise RuntimeError("Native error log entries: " + repr(failures[:10]))
    if not any("Stopping server" in line for line in server.lines):
        raise RuntimeError("No clean server stop evidence")
    return observed


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--jar", type=Path, required=True)
    parser.add_argument("--server-lock", type=Path, default=ROOT / "integration/native/paper-26.3-273.json")
    parser.add_argument("--server-jar", type=Path, help="Optional already-downloaded server; checksum still required")
    parser.add_argument("--evidence", type=Path, required=True)
    parser.add_argument("--revision", required=True)
    parser.add_argument("--accept-eula", action="store_true", help="Accept Minecraft EULA for this isolated test")
    args = parser.parse_args()
    if not args.accept_eula:
        parser.error("The isolated native test requires --accept-eula")
    args.evidence.mkdir(parents=True, exist_ok=False)
    lock = json.loads(args.server_lock.read_text(encoding="utf-8"))
    if (lock["platform"], lock["minecraft"], lock["java"]) != ("paper", "26.3", 25):
        raise ValueError("This probe is pinned to Paper 26.3 / Java 25")
    java = str(Path(os.environ["JAVA_HOME"]) / "bin/java") if os.environ.get("JAVA_HOME") else "java"
    java_version = subprocess.run([java, "-version"], capture_output=True, text=True, check=True).stderr.strip()
    receipt = {
        "revision": args.revision, "unified_sha256": sha256(args.jar), "server": lock,
        "java_version": java_version, "state": "NOT_RUN", "boot": None, "restart": None,
        "runtime_qualified": False,
        "not_tested": ["world item/machine round-trips", "migration", "player Guide/crafting behavior",
                       "automation", "anti-dupe", "Folia scheduler safety", "Purpur"],
    }
    try:
        if not re.search(r'(?:version ")?25[.\s]', java_version):
            raise RuntimeError("Java 25 is required")
        base = ROOT / "build/native-ie2"
        base.mkdir(parents=True, exist_ok=True)
        directory = Path(tempfile.mkdtemp(prefix="paper-26.3-", dir=base))
        receipt["isolated_directory"] = str(directory)
        if args.server_jar:
            shutil.copyfile(args.server_jar, directory / "server.jar")
        else:
            request = urllib.request.Request(lock["url"], headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(request, timeout=60) as response, (directory / "server.jar").open("wb") as out:
                shutil.copyfileobj(response, out)
        if sha256(directory / "server.jar") != lock["sha256"]:
            raise RuntimeError("Native server SHA-256 mismatch")
        plugins = directory / "plugins"
        plugins.mkdir()
        shutil.copyfile(args.jar, plugins / "SlimefunUnified.jar")
        (plugins / "bStats").mkdir()
        (plugins / "bStats/config.yml").write_text("enabled: false\n", encoding="utf-8")
        (directory / "eula.txt").write_text("eula=true\n", encoding="utf-8")
        (directory / "server.properties").write_text(
            "server-ip=127.0.0.1\nserver-port=25565\nonline-mode=true\nwhite-list=true\n"
            "enforce-whitelist=true\nmax-players=1\nview-distance=2\nsimulation-distance=2\n"
            "level-name=world\nlevel-seed=20261202\nlevel-type=minecraft:normal\n"
            "enable-rcon=false\nenable-query=false\npause-when-empty-seconds=-1\n", encoding="utf-8")
        receipt["boot"] = probe(directory, java, args.evidence, "boot", True)
        policy = plugins / "Slimefun/UnifiedModules.yml"
        if not policy.is_file():
            raise RuntimeError("Unified policy did not initialize in the shared host")
        shutil.copyfile(policy, args.evidence / "policy-before.yml")
        policy.write_text("modules:\n  slimefun:\n    guide-visible: true\n    player-crafting: true\n"
                          "  infinityexpansion2:\n    guide-visible: false\n    player-crafting: false\n", encoding="utf-8")
        receipt["restart"] = probe(directory, java, args.evidence, "restart", False)
        for key in ("registered", "enabled", "ids-sha256", "duplicate-ids", "identity-mismatches", "sentinels",
                    "mob-card-recipes", "mob-card-duplicates", "mob-card-missing", "mob-card-disabled", "mob-card-invalid"):
            if receipt["boot"][key] != receipt["restart"][key]:
                raise RuntimeError("IE2 registration changed across restart: " + key)
        receipt["state"] = "BOOT_RESTART_REGISTRATION_PASSED"
    except (urllib.error.URLError, urllib.error.HTTPError) as failure:
        receipt["state"] = "BLOCKED_DOWNLOAD"
        receipt["error"] = str(failure)
        raise
    except Exception as failure:
        receipt["state"] = "FAILED"
        receipt["error"] = str(failure)
        raise
    finally:
        (args.evidence / "receipt.json").write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
        print(json.dumps(receipt, indent=2))


if __name__ == "__main__":
    main()
