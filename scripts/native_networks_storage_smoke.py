#!/usr/bin/env python3
"""Exercise a real Networks drawer and saved world inventory in a NEW Paper fixture.

The separate test-only plugin calls actual public source-built storage APIs. It
does not invent a Player or placement event and is never bundled in Unified.jar.
A passed round-trip is a narrow persistence/transaction observation, not full
gameplay, anti-dupe, migration, crash-recovery or platform qualification.
"""
import argparse
import base64
import gzip
import hashlib
import io
import json
import os
from pathlib import Path
import re
import shutil
import socket
import sqlite3
import struct
import subprocess
import tempfile
import time
import urllib.request
import uuid
import zipfile

from check_excluded_source import is_excluded_path
from native_ie2_smoke import ANSI, BAD_LOG, REQUIRED_HEALTH, Server, sha256


ROOT = Path(__file__).resolve().parents[1]
PROBE = ROOT / "test-probes/networks"
PREFIX = "UNIFIED_NETWORKS_STORAGE_PROBE "
PACKAGE = "com/wickidcow/slimefununified/testprobe/networks/"
ENTRY = PACKAGE + "NetworksStorageProbe.class"
NETWORKS_PIN = "9757e25a9e7f63588c7d94813dd02323bf3054d9"
DRAWER_ID = "NTW_EXPANSION_CARGO_STORAGE_UNIT_1"
EXPECTED_AMOUNTS = {"alpha": 67, "beta": 19, "MAGIC_LUMP_1": 11}
BAD_SHUTDOWN = re.compile(
    r"Networks database shutdown exceeded its drain deadline|Networks database worker did not stop|"
    r"Networks could not write the final drawer recovery checkpoint|"
    r"Failed to close the Networks drawer database cleanly"
)
HEALTH_COMMANDS = ("sf doctor core", "sf doctor status", "sf doctor addons status")
LIMITATIONS = [
    "real-player placement, break, Guide, crafting and OP bypass", "complete automation network behavior",
    "full anti-dupe qualification beyond refused/reentrant verified-source deposit checks",
    "crash/forced-timeout recovery and corruption handling", "migration of preexisting server data",
    "Purpur and Folia native runs", "Folia scheduler safety", "other machine/storage families",
]


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def item_nbt(encoded):
    """Preserve every typed NBT value and list position; compounds are unordered.

    ItemStack.serializeAsBytes() emits gzip NBT. Compound key order can change
    when Paper reloads a saved item, so compressed bytes are retained as evidence
    but are not a stable identity encoding. No tag, component, scalar bit, array
    element or list position is removed by this comparison representation.
    """
    compressed = base64.b64decode(encoded, validate=True)
    if len(compressed) > 4 * 1024 * 1024:
        raise ValueError("Fixture item exceeds bounded compressed NBT size")
    with gzip.GzipFile(fileobj=io.BytesIO(compressed)) as stream:
        data = stream.read(16 * 1024 * 1024 + 1)
    if len(data) > 16 * 1024 * 1024:
        raise ValueError("Fixture item exceeds bounded uncompressed NBT size")
    cursor = 0

    def take(length):
        nonlocal cursor
        if length < 0 or cursor + length > len(data):
            raise ValueError("Truncated or negative-length item NBT")
        value = data[cursor:cursor + length]
        cursor += length
        return value

    def string():
        return take(struct.unpack(">H", take(2))[0]).hex()

    def count():
        value = struct.unpack(">i", take(4))[0]
        if value < 0 or value > 1_000_000:
            raise ValueError("Invalid fixture NBT collection length")
        return value

    def payload(tag, depth):
        if depth > 64:
            raise ValueError("Fixture item NBT nesting is excessive")
        widths = {1: 1, 2: 2, 3: 4, 4: 8, 5: 4, 6: 8}
        if tag in widths:
            return take(widths[tag]).hex()
        if tag == 8:
            return string()
        if tag in (7, 11, 12):
            length = count()
            return [length, take(length * {7: 1, 11: 4, 12: 8}[tag]).hex()]
        if tag == 9:
            child, length = take(1)[0], count()
            if child == 0 and length != 0:
                raise ValueError("Invalid TAG_End list elements")
            return [child, [payload(child, depth + 1) for _ in range(length)]]
        if tag == 10:
            fields = {}
            while True:
                child = take(1)[0]
                if child == 0:
                    return sorted(fields.items())
                name = string()
                if name in fields:
                    raise ValueError("Duplicate item NBT compound key")
                fields[name] = [child, payload(child, depth + 1)]
        raise ValueError("Unknown item NBT tag: " + str(tag))

    tag = take(1)[0]
    if tag != 10:
        raise ValueError("Paper item NBT must have a compound root")
    result = [tag, string(), payload(tag, 0)]
    if cursor != len(data):
        raise ValueError("Trailing item NBT bytes")
    return result


def snapshot_identity(snapshot):
    """Compare complete structure plus complete typed item NBT, not gzip ordering."""
    result = json.loads(json.dumps(snapshot))
    for item in result["items"]:
        item["template_base64"] = item_nbt(item["template_base64"])
    result["world_inventory"] = [None if item is None else item_nbt(item) for item in result["world_inventory"]]
    return result


def policy_bytes(enabled):
    flag = str(enabled).lower()
    return ("modules:\n  slimefun:\n    guide-visible: true\n    player-crafting: true\n"
            f"  infinityexpansion2:\n    guide-visible: {flag}\n    player-crafting: {flag}\n"
            f"  networks:\n    guide-visible: {flag}\n    player-crafting: {flag}\n").encode()


def unique_object(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("Duplicate native receipt field")
    return result


def parse_response(text, nonce, action, token, policy_enabled):
    records = []
    for line in ANSI.sub("", text).splitlines():
        if PREFIX in line:
            row = json.loads(line.split(PREFIX, 1)[1], object_pairs_hook=unique_object)
            if row.get("nonce") == nonce:
                records.append(row)
    if len(records) != 1:
        raise ValueError("Expected exactly one fresh storage probe reply")
    record = records[0]
    if (record.get("schema") != 1 or record.get("action") != action or record.get("fixture_token") != token
            or record.get("ok") is not True or record.get("minecraft") != "26.3"):
        raise ValueError("Actual storage probe failed: " + repr(record))
    if record.get("status") == "WAITING_FOR_RUNTIME_LOAD" and action == "inspect":
        return None
    if record.get("status") != "READY" or record.get("bound") is not True:
        raise ValueError("Networks did not become ready in the actual shared host")
    if any(record.get(key) is not policy_enabled for key in ("guide_visible", "player_crafting")):
        raise ValueError("Requested Networks player policy was not loaded")
    checks = record.get("checks", {})
    if (checks.get("refused_source_unchanged") is not True or checks.get("reentrant_deposit_rejected") is not True
            or type(checks.get("physical_source_debits")) is not int or checks["physical_source_debits"] != 4):
        raise ValueError("Missing actual source-debit conservation observations")
    equality = record.get("item_equality", {})
    for group, entries in (("world_inventory", {"slot-" + str(slot) for slot in range(27)}),
                           ("stored_templates", set(EXPECTED_AMOUNTS))):
        observed = equality.get(group, [])
        if (len(observed) != len(entries) or {entry.get("entry") for entry in observed} != entries
                or any(any(entry.get(key) is not True for key in ("equals", "similar", "meta_equals"))
                       or type(entry.get("bytes_equal")) is not bool for entry in observed)):
            raise ValueError("Missing or failed live ItemStack/metadata equality check: " + group)
    validate_snapshot(record.get("snapshot"), token)
    return record


def validate_snapshot(snapshot, token):
    if not isinstance(snapshot, dict) or snapshot.get("slimefun_id") != DRAWER_ID:
        raise ValueError("Real persisted Slimefun drawer identity is absent")
    uuid.UUID(snapshot["world_uuid"])
    uuid.UUID(snapshot["owner_uuid"])
    if (snapshot.get("world_name") != "unified_networks_storage_" + token
            or type(snapshot.get("container_id")) is not int or snapshot["container_id"] < 0
            or snapshot.get("placed") is not True or snapshot.get("size_type") != "TINY"
            or snapshot.get("locked") is not False or snapshot.get("void_excess") is not False
            or snapshot.get("block_material") != "CHISELED_BOOKSHELF"):
        raise ValueError("Real drawer placement/configuration differs from the isolated fixture")
    drawer, chest = snapshot.get("drawer_location"), snapshot.get("chest_location")
    if (not isinstance(drawer, list) or len(drawer) != 4 or not isinstance(chest, list) or len(chest) != 4
            or drawer[0] != snapshot["world_uuid"] or chest[0] != snapshot["world_uuid"]
            or any(type(value) is not int for value in drawer[1:] + chest[1:])
            or drawer[1:] != [8, 304, 8] or chest[1:] != [10, 304, 8]
            or snapshot.get("last_location") != drawer):
        raise ValueError("Storage location/world identity is not the actual pinned overworld fixture")
    items = snapshot.get("items", [])
    if len(items) != 3 or {item.get("kind") for item in items} != set(EXPECTED_AMOUNTS):
        raise ValueError("Missing, duplicate or conflated stored item template")
    identifiers = set()
    templates = set()
    for item in items:
        if (type(item.get("item_id")) is not int or item["item_id"] < 0 or item["item_id"] in identifiers
                or type(item.get("amount")) is not int or item["amount"] != EXPECTED_AMOUNTS[item["kind"]]):
            raise ValueError("Stored item identity/amount changed")
        identifiers.add(item["item_id"])
        encoded = item.get("template_base64")
        if not isinstance(encoded, str) or not base64.b64decode(encoded, validate=True) or encoded in templates:
            raise ValueError("Stored metadata identity is missing or conflated")
        item_nbt(encoded)
        templates.add(encoded)
    if type(snapshot.get("total_stored")) is not int or snapshot["total_stored"] != 97:
        raise ValueError("Drawer total does not conserve the 97 source items")
    inventory = snapshot.get("world_inventory")
    if not isinstance(inventory, list) or len(inventory) != 27:
        raise ValueError("Actual world chest inventory is absent")
    for slot, item in enumerate(inventory):
        if slot in (18, 19, 20, 21):
            if not isinstance(item, str) or not base64.b64decode(item, validate=True):
                raise ValueError("Missing bound drawer or world item canary")
            item_nbt(item)
        elif item is not None:
            raise ValueError("Unexpected or unconsumed physical source inventory item")


def verify_unified_artifact(path):
    with zipfile.ZipFile(path) as jar:
        names = jar.namelist()
        if len(names) != len(set(names)):
            raise ValueError("Duplicate Unified archive entries")
        if any(name.startswith("com/wickidcow/slimefununified/testprobe/") or name.lower().endswith(".jar") for name in names):
            raise ValueError("A test helper or nested JAR entered the Unified distribution")
        if any(is_excluded_path(name) for name in names):
            raise ValueError("Owner-excluded content in the candidate")
        required = {"plugin.yml", "io/github/thebusybiscuit/slimefun4/implementation/Slimefun.class",
                    "io/github/sefiraat/networks/Networks.class", "io/github/sefiraat/networks/unified/NetworksHostContext.class",
                    "com/ytdd9527/networksexpansion/utils/databases/DataStorage.class",
                    "com/balugaq/netex/api/data/StorageUnitData.class", "unified/addons/networksexp/source.sha",
                    "unified/addons/networksexp/compile-receipt.json", "unified/addons/networksexp/source-receipt.json"}
        if not required.issubset(names) or jar.read("unified/addons/networksexp/source.sha").decode().strip() != NETWORKS_PIN:
            raise ValueError("The actual pinned source-built Networks runtime is required")
        source = jar.read("unified/addons/networksexp/source-receipt.json")
        compiled = json.loads(jar.read("unified/addons/networksexp/compile-receipt.json"))
        if (json.loads(source).get("runtime_overlay") is not True or compiled.get("source_pin") != NETWORKS_PIN
                or compiled.get("compile_status") != "passed" or compiled.get("java_release") != 25
                or compiled.get("source_receipt_sha256") != hashlib.sha256(source).hexdigest()):
            raise ValueError("Candidate compile receipt is not bound to actual runtime source")
        if not re.search(r"(?m)^api-version:\s*['\"]?26\.3['\"]?\s*$", jar.read("plugin.yml").decode()):
            raise ValueError("The tested artifact must declare the 26.3 runtime target")


def build_probe(output, dependencies, javac):
    output.mkdir(parents=True, exist_ok=False)
    lock = json.loads((PROBE / "paper-api-lock.json").read_bytes())
    if (len(dependencies) != len(lock["files"]) or len({path.name for path in dependencies}) != len(dependencies)
            or {path.name: sha256(path) for path in dependencies} != lock["files"]):
        raise ValueError("Probe compiler inputs differ from the exact provided API lock")
    for path in dependencies:
        with zipfile.ZipFile(path) as jar:
            names = jar.namelist()
            if any(is_excluded_path(name) or name in ("plugin.yml", "paper-plugin.yml")
                   or name.startswith(("io/github/thebusybiscuit/slimefun4/", "io/github/sefiraat/networks/")) for name in names):
                raise ValueError("The test helper cannot compile against standalone implementation JARs")
    version = subprocess.run([javac, "-version"], capture_output=True, text=True, check=True).stdout.strip()
    if not re.search(r"\bjavac 25(?:\.|\s|$)", version):
        raise ValueError("Java 25 javac is required")
    source = PROBE / "src/main/java" / (PACKAGE + "NetworksStorageProbe.java")
    classes = output / "classes"
    classes.mkdir()
    compiled = subprocess.run([javac, "--release", "25", "-proc:none", "-encoding", "UTF-8", "-cp",
                               os.pathsep.join(str(path.resolve()) for path in dependencies),
                               "-d", str(classes), str(source)], capture_output=True, text=True)
    (output / "javac.log").write_text(compiled.stdout + compiled.stderr)
    if compiled.returncode:
        raise RuntimeError("Test-only helper compilation failed; see " + str(output / "javac.log"))
    entries = {path.relative_to(classes).as_posix(): path.read_bytes() for path in classes.rglob("*.class")}
    if ENTRY not in entries or any(not name.startswith(PACKAGE) for name in entries):
        raise ValueError("Unexpected test-only helper compiler output")
    descriptor = PROBE / "src/main/resources/plugin.yml"
    entries["plugin.yml"] = descriptor.read_bytes()
    jar = output / "TestOnly-NetworksStorageProbe.jar"
    with zipfile.ZipFile(jar, "x", compression=zipfile.ZIP_DEFLATED) as archive:
        for name, data in sorted(entries.items()):
            entry = zipfile.ZipInfo(name, (2026, 12, 2, 0, 0, 0))
            entry.compress_type = zipfile.ZIP_DEFLATED
            archive.writestr(entry, data)
    receipt = {"compiler": version, "provided_api_lock": lock, "source_sha256": sha256(source),
               "descriptor_sha256": sha256(descriptor), "jar_sha256": sha256(jar), "test_only": True,
               "native_execution": "NOT_RUN", "packaged_implementation_dependencies": []}
    (output / "probe-build-receipt.json").write_text(json.dumps(receipt, indent=2) + "\n")
    return jar, receipt


def database_snapshot(directory, observed):
    """After clean stop only: query the real historical database without writes."""
    path = directory / "plugins/Networks/CargoStorageUnits.db"
    if path.is_symlink() or path.parent.is_symlink() or not path.is_file():
        raise ValueError("Historical Networks database is absent")
    with sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True) as database:
        database.execute("PRAGMA query_only = ON")
        if database.execute("PRAGMA quick_check").fetchall() != [("ok",)]:
            raise ValueError("Networks database failed quick_check")
        containers = database.execute("SELECT ContainerID, PlayerUUID, SizeType, IsPlaced, LastLocation FROM Container ORDER BY ContainerID").fetchall()
        amounts = database.execute("SELECT ContainerID, ItemID, Amount FROM ItemStored ORDER BY ContainerID, ItemID").fetchall()
        templates = database.execute("SELECT ItemID, Item FROM ItemStack ORDER BY ItemID").fetchall()
        environment = database.execute("SELECT VarName, VarValue FROM Environment ORDER BY VarName").fetchall()
    expected_container = (observed["container_id"], observed["owner_uuid"], 0, 1,
                          ";".join(map(str, observed["drawer_location"])))
    actual_containers = [(int(row[0]), row[1], int(row[2]), int(row[3]), row[4]) for row in containers]
    if actual_containers != [expected_container]:
        raise ValueError("Actual SQLite container identity/owner/world data did not persist exactly")
    actual_amounts = sorted((int(container), int(item), int(amount)) for container, item, amount in amounts)
    expected_amounts = sorted((observed["container_id"], item["item_id"], item["amount"]) for item in observed["items"])
    if actual_amounts != expected_amounts:
        raise ValueError("SQLite storage rows lost, duplicated or changed credited stock")
    if len(templates) != 3 or {int(row[0]) for row in templates} != {item["item_id"] for item in observed["items"]}:
        raise ValueError("SQLite templates do not correspond one-to-one with stored item identities")
    for _, payload in templates:
        if not base64.b64decode(payload, validate=True):
            raise ValueError("SQLite template payload is missing")
    return {"path": "plugins/Networks/CargoStorageUnits.db", "quick_check": "ok",
            "containers": actual_containers, "amounts": actual_amounts,
            "template_payloads": [(int(identity), payload) for identity, payload in templates],
            "environment": environment, "file_sha256": sha256(path)}


def compare_roundtrip(boot, restart):
    if snapshot_identity(boot["observation"]["snapshot"]) != snapshot_identity(restart["observation"]["snapshot"]):
        raise ValueError("Runtime world/item/container snapshot changed across restart")
    for key in ("path", "quick_check", "containers", "amounts", "template_payloads", "environment"):
        if boot["database"][key] != restart["database"][key]:
            raise ValueError("Persisted database state changed across restart: " + key)


def health(server, restart):
    deadline = time.monotonic() + 90
    while time.monotonic() < deadline:
        start = len(server.lines)
        for command in HEALTH_COMMANDS:
            server.send(command)
        block = server.wait_for(lambda text: "Previous clean shutdown:" in text
                                and "Addon callback failures observed:" in text, 20, start)
        if all(token in block for token in REQUIRED_HEALTH):
            if restart and "Previous clean shutdown: Yes" not in block:
                raise RuntimeError("Core did not acknowledge the previous clean shutdown")
            return block
        time.sleep(2)
    raise RuntimeError("Actual shared core did not reach healthy readiness")


def exercise(server, action, token, policy_enabled):
    deadline = time.monotonic() + 120
    while time.monotonic() < deadline:
        nonce = uuid.uuid4().hex
        start = len(server.lines)
        server.send(f"networksstorageprobe {nonce} {action}")
        block = server.wait_for(lambda text: PREFIX in text and f'"nonce":"{nonce}"' in text, 20, start)
        record = parse_response(block, nonce, action, token, policy_enabled)
        if record is not None:
            return record
        time.sleep(1)
    raise RuntimeError("Persisted Networks drawer did not reload within the bounded native window")


def run_phase(directory, java, evidence, phase, token, policy_enabled):
    server = Server(directory, java, evidence / f"{phase}.log")
    try:
        server.wait_for(lambda text: "Done (" in text, 240)
        (evidence / f"{phase}-health.txt").write_text(health(server, phase == "restart"))
        observation = exercise(server, "seed" if phase == "boot" else "inspect", token, policy_enabled)
        # A fresh second read catches changes after the mutation callback/tick boundary.
        repeated = exercise(server, "inspect", token, policy_enabled)
        if snapshot_identity(repeated["snapshot"]) != snapshot_identity(observation["snapshot"]):
            raise RuntimeError("Drawer state changed immediately after the observed transfer")
        health(server, phase == "restart")
    finally:
        server.stop()
    errors = [line.strip() for line in server.lines if BAD_LOG.search(line) or BAD_SHUTDOWN.search(line)]
    if errors or not any("Stopping server" in line for line in server.lines):
        raise RuntimeError("Native error/shutdown gate failed: " + repr(errors[:10]))
    return {"observation": observation, "database": database_snapshot(directory, observation["snapshot"])}


def available_port():
    with socket.socket() as socket_:
        socket_.bind(("127.0.0.1", 0))
        return socket_.getsockname()[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--jar", type=Path)
    parser.add_argument("--jar-sha256")
    parser.add_argument("--revision")
    parser.add_argument("--compile-dependency", type=Path, action="append", default=[])
    parser.add_argument("--java-home", type=Path)
    parser.add_argument("--server-lock", type=Path, default=ROOT / "integration/native/paper-26.3-273.json")
    parser.add_argument("--server-jar", type=Path)
    parser.add_argument("--evidence", type=Path, required=True)
    parser.add_argument("--compile-only", action="store_true")
    parser.add_argument("--accept-eula", action="store_true")
    args = parser.parse_args()
    if not args.compile_only and (not args.accept_eula or args.jar is None
            or not re.fullmatch(r"[a-f0-9]{40}", args.revision or "")
            or not re.fullmatch(r"[a-f0-9]{64}", args.jar_sha256 or "")):
        parser.error("A native run requires exact --jar, --jar-sha256, --revision and --accept-eula")
    args.evidence.mkdir(parents=True, exist_ok=False)
    receipt = {"schema": 1, "revision": args.revision, "state": "NOT_RUN", "runtime_qualified": False,
               "harness_sha256": sha256(Path(__file__)), "server_helper_sha256": sha256(ROOT / "scripts/native_ie2_smoke.py"),
               "not_tested": LIMITATIONS, "boot": None, "restart": None}
    try:
        toolchain = args.java_home or (Path(os.environ["JAVA_HOME"]) if os.environ.get("JAVA_HOME") else None)
        java = str(toolchain / "bin/java") if toolchain else "java"
        javac = str(toolchain / "bin/javac") if toolchain else "javac"
        java_version = subprocess.run([java, "-version"], capture_output=True, text=True, check=True).stderr.strip()
        if not re.search(r'(?:version ")?25[.\s]', java_version):
            raise ValueError("Java 25 is required")
        probe_jar, probe_receipt = build_probe(args.evidence / "test-only-probe", args.compile_dependency, javac)
        receipt.update(java_version=java_version, test_only_probe=probe_receipt)
        if args.compile_only:
            receipt["probe_compile_status"] = "PASSED"
            return
        if sha256(args.jar) != args.jar_sha256:
            raise ValueError("Unified candidate SHA-256 differs from the authorized exact artifact")
        verify_unified_artifact(args.jar)
        lock = json.loads(args.server_lock.read_bytes())
        if (lock["platform"], lock["minecraft"], lock["java"], lock["sha256"]) != (
                "paper", "26.3", 25, "2279e4e07120679c8847eee24565b37494b8189b7fd9f33767a3757f2f041364"):
            raise ValueError("This probe requires the reviewed exact Paper 26.3 build273 lock")
        receipt.update(unified_sha256=args.jar_sha256, server=lock)
        token = uuid.uuid4().hex
        base = ROOT / "build/native-networks-storage"
        base.mkdir(parents=True, exist_ok=True)
        directory = Path(tempfile.mkdtemp(prefix="paper-26.3-", dir=base))
        receipt.update(isolated_directory=str(directory), fixture_token=token)
        if args.server_jar:
            shutil.copyfile(args.server_jar, directory / "server.jar")
        else:
            request = urllib.request.Request(lock["url"], headers={"User-Agent": "SlimefunUnified-Networks-storage-probe/1"})
            with urllib.request.urlopen(request, timeout=60) as response, (directory / "server.jar").open("wb") as out:
                shutil.copyfileobj(response, out)
        if sha256(directory / "server.jar") != lock["sha256"]:
            raise ValueError("Native Paper bytes differ from the pinned server")
        plugins = directory / "plugins"
        for name in ("Slimefun", "bStats", "UnifiedNetworksStorageProbe"):
            (plugins / name).mkdir(parents=True)
        shutil.copyfile(args.jar, plugins / "SlimefunUnified.jar")
        shutil.copyfile(probe_jar, plugins / probe_jar.name)
        world = "unified_networks_storage_" + token
        (plugins / "UnifiedNetworksStorageProbe/config.yml").write_text(f"fixture-token: '{token}'\nworld-name: '{world}'\n")
        (directory / ".unified-networks-storage-fixture").write_text(token + "\n")
        policy = plugins / "Slimefun/UnifiedModules.yml"
        policy.write_bytes(policy_bytes(True))
        (plugins / "bStats/config.yml").write_text("enabled: false\n")
        (directory / "eula.txt").write_text("eula=true\n")
        (directory / "server.properties").write_text(
            f"server-ip=127.0.0.1\nserver-port={available_port()}\nonline-mode=true\nwhite-list=true\n"
            "enforce-whitelist=true\nmax-players=1\nview-distance=2\nsimulation-distance=2\n"
            f"level-name={world}\nlevel-seed=20261202\nlevel-type=minecraft:normal\n"
            "enable-rcon=false\nenable-query=false\npause-when-empty-seconds=-1\n")
        receipt["boot"] = run_phase(directory, java, args.evidence, "boot", token, True)
        if policy.read_bytes() != policy_bytes(True):
            raise RuntimeError("Initial policy bytes changed unexpectedly")
        expected = plugins / "UnifiedNetworksStorageProbe/expected-fixture.yml"
        before = expected.read_bytes()
        (args.evidence / "expected-fixture.yml").write_bytes(before)
        policy.write_bytes(policy_bytes(False))
        receipt["restart"] = run_phase(directory, java, args.evidence, "restart", token, False)
        if policy.read_bytes() != policy_bytes(False) or expected.read_bytes() != before:
            raise RuntimeError("Restart changed test policy or the immutable expected fixture")
        compare_roundtrip(receipt["boot"], receipt["restart"])
        receipt["state"] = "PAPER_NETWORKS_STORAGE_WORLD_ROUNDTRIP_PASSED"
    except Exception as failure:
        receipt["state"] = "FAILED"
        receipt["error"] = str(failure)
        raise
    finally:
        (args.evidence / "receipt.json").write_text(json.dumps(receipt, indent=2) + "\n")
        print(json.dumps(receipt, indent=2))


if __name__ == "__main__":
    main()
