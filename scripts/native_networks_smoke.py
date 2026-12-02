#!/usr/bin/env python3
"""Boot the actual combined JAR twice on isolated Paper 26.3 with both modules loaded.

Checks Networks/IE2 registration, policy-disabled restart, loaded-world UUIDs and
the empty Networks database. This is not gameplay, migration or anti-dupe proof.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import sqlite3
import subprocess
import tempfile
import time
import urllib.error
import urllib.request

import native_ie2_smoke as ie2


ROOT = Path(__file__).resolve().parent.parent
CENSUS = re.compile(r"Unified Networks registry: ([^\r\n]+)")
COMMANDS = ("version", "networks doctor status", "ie2 doctor status",
            "sf doctor core", "sf doctor status", "sf doctor addons status")
BAD_SHUTDOWN = re.compile(
    r"Networks database shutdown exceeded its drain deadline|"
    r"Networks database worker did not stop|"
    r"Networks could not write the final drawer recovery checkpoint|"
    r"Failed to close the Networks drawer database cleanly"
)


def census(text):
    matches = CENSUS.findall(ie2.ANSI.sub("", text))
    if not matches:
        return None
    pairs = [entry.split("=", 1) for entry in matches[-1].split("; ")]
    if any(len(pair) != 2 for pair in pairs):
        raise ValueError("Malformed Networks registration census")
    fields = dict(pairs)
    if len(fields) != len(pairs):
        raise ValueError("Duplicate Networks census field")
    for key in ("registered", "enabled", "duplicate-ids", "identity-mismatches", "world-count"):
        fields[key] = int(fields[key])
    if not 0 < fields["enabled"] <= fields["registered"]:
        raise ValueError("Networks did not register enabled items")
    if fields["duplicate-ids"] != 0 or fields["identity-mismatches"] != 0:
        raise ValueError("Networks registry identity conflicts")
    if fields.get("sentinels") != "4/4" or fields.get("closed") != "false" or fields.get("bound") != "true":
        raise ValueError("Networks facade/sentinel registration incomplete")
    for key in ("ids-sha256", "world-ids-sha256"):
        if not re.fullmatch(r"[0-9a-f]{64}", fields.get(key, "")):
            raise ValueError("Missing Networks census digest: " + key)
    if fields["world-count"] <= 0:
        raise ValueError("Networks world identity census is empty")
    for key in ("guide-visible", "player-crafting"):
        if fields.get(key) not in ("true", "false"):
            raise ValueError("Missing Networks policy flag: " + key)
    return fields


def registration_pair(text, policy_enabled):
    pair = {"networksexp": census(text), "infinityexpansion2": ie2.census(text)}
    expected = str(policy_enabled).lower()
    for module, fields in pair.items():
        if fields is None:
            raise ValueError("Missing native registration census: " + module)
        for key in ("guide-visible", "player-crafting"):
            if fields.get(key) != expected:
                raise ValueError(module + " player policy was not read: " + key)
    return pair


def database_receipt(directory):
    """Read only after the server has stopped; never seed or repair user data."""
    folder = directory / "plugins/Networks"
    path = folder / "CargoStorageUnits.db"
    if folder.is_symlink() or path.is_symlink() or not path.is_file():
        raise RuntimeError("Networks did not preserve its historical database path")
    with sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True) as database:
        database.execute("PRAGMA query_only = ON")
        check = database.execute("PRAGMA quick_check").fetchall()
        if check != [("ok",)]:
            raise RuntimeError("Networks SQLite quick_check failed: " + repr(check))
        schema = database.execute(
            "SELECT type, name, tbl_name, sql FROM sqlite_schema "
            "WHERE name NOT LIKE 'sqlite_%' ORDER BY type, name"
        ).fetchall()
        tables = [row[1] for row in schema if row[0] == "table"]
        if not tables:
            raise RuntimeError("Networks database schema was not created")
        counts = {}
        for table in tables:
            identifier = '"' + table.replace('"', '""') + '"'
            counts[table] = database.execute("SELECT COUNT(*) FROM " + identifier).fetchone()[0]
    config = folder / "config.yml"
    if config.is_symlink() or not config.is_file():
        raise RuntimeError("Networks did not preserve its historical config path")
    return {
        "path": "plugins/Networks/CargoStorageUnits.db", "quick_check": "ok",
        "schema_sha256": hashlib.sha256(json.dumps(schema, separators=(",", ":")).encode()).hexdigest(),
        "table_rows": counts, "database_sha256": ie2.sha256(path),
        "config_path": "plugins/Networks/config.yml", "config_sha256": ie2.sha256(config),
    }


def compare_restart(before, after):
    for module in ("networksexp", "infinityexpansion2"):
        initial, restarted = before["modules"][module], after["modules"][module]
        for key, value in initial.items():
            if key not in ("guide-visible", "player-crafting") and restarted.get(key) != value:
                raise RuntimeError(module + " registration/world identity changed on restart: " + key)
        if any(restarted.get(key) != "false" for key in ("guide-visible", "player-crafting")):
            raise RuntimeError(module + " policy-disabled restart was not checked")
    for key in ("path", "quick_check", "schema_sha256", "table_rows", "config_path"):
        if before["database"][key] != after["database"][key]:
            raise RuntimeError("Networks database changed across empty-world restart: " + key)


def probe(directory, java, reports, phase, policy_enabled):
    server = ie2.Server(directory, java, reports / (phase + ".log"))
    try:
        server.wait_for(lambda text: "Done (" in text, 240)
        deadline = time.monotonic() + 90
        observed = None
        while time.monotonic() < deadline:
            start = len(server.lines)
            for command in COMMANDS:
                server.send(command)
            block = server.wait_for(
                lambda text: "Previous clean shutdown:" in text and
                "Addon callback failures observed:" in text and CENSUS.search(text) and
                ie2.CENSUS.search(text) and ie2.PAPER_VERSION.search(text), 15, start
            )
            if all(token in block for token in ie2.REQUIRED_HEALTH):
                observed = registration_pair(block, policy_enabled)
                break
            time.sleep(3)
        if observed is None:
            raise RuntimeError("Shared core did not reach finalized healthy readiness")
        if phase == "restart" and "Previous clean shutdown: Yes" not in block:
            raise RuntimeError("Core did not recognize previous clean shutdown")
        time.sleep(5)
        start = len(server.lines)
        for command in COMMANDS:
            server.send(command)
        final = server.wait_for(
            lambda text: "Addon callback failures observed:" in text and CENSUS.search(text) and
            ie2.CENSUS.search(text), 15, start
        )
        if (not all(token in final for token in ie2.REQUIRED_HEALTH) or
                registration_pair(final, policy_enabled) != observed):
            raise RuntimeError("Shared addon registration or health changed after startup")
        (reports / (phase + "-diagnostics.txt")).write_text(block + final, encoding="utf-8")
    except Exception:
        print("Native " + phase + " log tail:\n" + "".join(server.lines[-180:]), flush=True)
        raise
    finally:
        server.stop()
    failures = [line.strip() for line in server.lines if ie2.BAD_LOG.search(line) or BAD_SHUTDOWN.search(line)]
    if failures:
        raise RuntimeError("Native error/shutdown log entries: " + repr(failures[:10]))
    if not any("Stopping server" in line for line in server.lines):
        raise RuntimeError("No clean server stop evidence")
    return {"modules": observed, "database": database_receipt(directory)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--jar", type=Path, required=True)
    parser.add_argument("--server-lock", type=Path, default=ROOT / "integration/native/paper-26.3-273.json")
    parser.add_argument("--server-jar", type=Path, help="Already-downloaded server; checksum still required")
    parser.add_argument("--evidence", type=Path, required=True)
    parser.add_argument("--revision", required=True)
    parser.add_argument("--accept-eula", action="store_true")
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
        "revision": args.revision, "unified_sha256": ie2.sha256(args.jar), "server": lock,
        "java_version": java_version, "state": "NOT_RUN", "boot": None, "restart": None,
        "policy_ids": {"networksexp": "networks", "infinityexpansion2": "infinityexpansion2"},
        "runtime_qualified": False,
        "not_tested": ["saved world item/machine round-trips", "migration from existing server data",
                       "player Guide/crafting behavior", "automation", "anti-dupe and fault/crash recovery",
                       "Purpur", "Folia scheduler safety"],
    }
    try:
        if not re.search(r'(?:version ")?25[.\s]', java_version):
            raise RuntimeError("Java 25 is required")
        base = ROOT / "build/native-networks"
        base.mkdir(parents=True, exist_ok=True)
        directory = Path(tempfile.mkdtemp(prefix="paper-26.3-", dir=base))
        receipt["isolated_directory"] = str(directory)
        if args.server_jar:
            shutil.copyfile(args.server_jar, directory / "server.jar")
        else:
            request = urllib.request.Request(lock["url"], headers={"User-Agent": ie2.USER_AGENT})
            with urllib.request.urlopen(request, timeout=60) as response, (directory / "server.jar").open("wb") as out:
                shutil.copyfileobj(response, out)
        if ie2.sha256(directory / "server.jar") != lock["sha256"]:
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
                          "  infinityexpansion2:\n    guide-visible: false\n    player-crafting: false\n"
                          "  networks:\n    guide-visible: false\n    player-crafting: false\n", encoding="utf-8")
        receipt["restart"] = probe(directory, java, args.evidence, "restart", False)
        compare_restart(receipt["boot"], receipt["restart"])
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
