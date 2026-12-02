#!/usr/bin/env python3
"""Real IE2 ticker/storage/world round-trip in a NEW isolated Paper 26.3 fixture.

The independent observer is never packaged in Unified. It populates real public
block/menu APIs and observes the real ticker; it does not fabricate a player or
execute machine callbacks directly. Passing is narrow native evidence only.
"""
import argparse
import json
import os
from pathlib import Path
import re
import shutil
import sqlite3
import subprocess
import tempfile
import time
import urllib.request
import uuid
import zipfile

from check_excluded_source import is_excluded_path
from native_ie2_smoke import ANSI, BAD_LOG, PAPER_VERSION, Server, sha256
from native_networks_storage_smoke import BAD_SHUTDOWN, available_port, health, item_nbt, unique_object


ROOT = Path(__file__).resolve().parents[1]
PROBE = ROOT / "test-probes/ie2-storage"
PREFIX = "UNIFIED_IE2_STORAGE_PROBE "
PACKAGE = "com/wickidcow/slimefununified/testprobe/ie2storage/"
ENTRY = PACKAGE + "IE2StorageProbe.class"
IE2_PIN = "5ef7e82dc745f0e27bfc33717ab55e012e9ce567"
CORE_PIN = "f04d8077f496b5cc5e9f76bda4f8d47b5040a7c8"
ITEM_FIELDS = ("cache_template_base64", "physical_input_base64", "physical_output_base64")
LIMITATIONS = [
    "Real-player placement/break, manual crafting, Guide and OP bypass",
    "Saved data migration from historical servers and storage-shell placement",
    "Other machines, cargo/network routes and multiplayer concurrency",
    "Crash/forced-timeout, corruption and complete anti-dupe qualification",
    "Purpur/Folia runs and Folia scheduler safety",
]


def snapshot_identity(snapshot):
    """Compare all state and every typed item tag; only NBT compound ordering varies."""
    result = json.loads(json.dumps(snapshot))
    for field in ITEM_FIELDS:
        result[field] = None if result[field] is None else item_nbt(result[field])
    result["world_inventory"] = [None if value is None else item_nbt(value) for value in result["world_inventory"]]
    return result


def validate_snapshot(snapshot, token):
    if not isinstance(snapshot, dict):
        raise ValueError("Missing actual IE2 storage snapshot")
    uuid.UUID(snapshot["world_uuid"])
    expected = {
        "world_name": "unified_ie2_storage_" + token,
        "slimefun_id": "IE_STORAGE_UNIT_1", "stored_item_id": "IE_MAGSTEEL", "block_material": "OAK_LOG",
        "capacity": 1024, "stored_amount": 37, "ledger_amount": "37", "ledger_void_excess": "false",
        "void_excess": False, "blocked_transfer": False, "total_machine_stock": 101,
        "input_slot": 10, "output_slot": 16,
        "machine_location": [snapshot["world_uuid"], 8, 304, 8],
        "chest_location": [snapshot["world_uuid"], 10, 304, 8],
    }
    for field, value in expected.items():
        if snapshot.get(field) != value or type(snapshot.get(field)) is not type(value):
            raise ValueError("Real IE2 identity/quantity/persistence differs: " + field)
    if snapshot.get("physical_input_base64") is not None:
        raise ValueError("Actual ticker did not consume the physical source input")
    for field in ("cache_template_base64", "physical_output_base64"):
        if not isinstance(snapshot.get(field), str):
            raise ValueError("Missing actual item template/output: " + field)
        item_nbt(snapshot[field])
    inventory = snapshot.get("world_inventory")
    if not isinstance(inventory, list) or len(inventory) != 27:
        raise ValueError("Actual world chest inventory is absent")
    for slot, item in enumerate(inventory):
        if slot in (18, 19, 20, 21):
            if not isinstance(item, str):
                raise ValueError("Genuine registered world item missing")
            item_nbt(item)
        elif item is not None:
            raise ValueError("Unexpected or undebited source stock in physical chest")


def parse_response(text, nonce, action, token):
    records = []
    for line in ANSI.sub("", text).splitlines():
        if PREFIX in line:
            row = json.loads(line.split(PREFIX, 1)[1], object_pairs_hook=unique_object)
            if row.get("nonce") == nonce:
                records.append(row)
    if len(records) != 1:
        raise ValueError("Expected exactly one fresh IE2 probe response")
    row = records[0]
    if (row.get("schema") != 1 or row.get("action") != action or row.get("fixture_token") != token
            or row.get("ok") is not True or row.get("minecraft") != "26.3" or row.get("bound") is not True
            or row.get("guide_visible") is not False or row.get("player_crafting") is not False):
        raise ValueError("Actual IE2 probe failed: " + repr(row))
    status = row.get("status")
    if status == "WAITING_FOR_RUNTIME_LOAD" and action == "inspect":
        return None
    if status == "WAITING_FOR_TICK" and action in ("advance", "capture"):
        return None
    if (action, status) in (("seed", "SEEDED"), ("advance", "ADVANCED")):
        return row
    if action not in ("capture", "inspect") or status != "READY":
        raise ValueError("Unexpected or stale native protocol phase")
    validate_snapshot(row.get("snapshot"), token)
    raw = row.get("raw_display_template_base64")
    if not isinstance(raw, str):
        raise ValueError("Raw historical display-template observation missing")
    item_nbt(raw)
    for group, labels in (("world_inventory", {"slot-" + str(i) for i in range(27)}),
                          ("machine_items", set(ITEM_FIELDS))):
        entries = row.get("item_equality", {}).get(group, [])
        if (len(entries) != len(labels) or {entry.get("entry") for entry in entries} != labels
                or any(any(entry.get(key) is not True for key in ("equals", "similar", "meta_equals"))
                       or type(entry.get("bytes_equal")) is not bool for entry in entries)):
            raise ValueError("Missing/failed actual ItemStack and metadata equality: " + group)
    return row


def compare_roundtrip(boot, restart):
    if boot.get("action") != "capture" or restart.get("action") != "inspect":
        raise ValueError("Round-trip receipts have stale or reversed phases")
    if boot.get("fixture_token") != restart.get("fixture_token"):
        raise ValueError("Round-trip fixture identities differ")
    validate_snapshot(boot.get("snapshot"), boot["fixture_token"])
    validate_snapshot(restart.get("snapshot"), restart["fixture_token"])
    if snapshot_identity(boot["snapshot"]) != snapshot_identity(restart["snapshot"]):
        raise ValueError("Saved world/item/machine state changed across restart")


def verify_unified_artifact(path):
    with zipfile.ZipFile(path) as jar:
        names = jar.namelist()
        if len(names) != len(set(names)) or any(name.lower().endswith(".jar")
                or name.startswith("com/wickidcow/slimefununified/testprobe/") for name in names):
            raise ValueError("Duplicate entry, test-only observer or nested JAR in Unified")
        if any(is_excluded_path(name) for name in names):
            raise ValueError("Owner-excluded content in candidate")
        required = {"plugin.yml", "unified/legacy-source.sha", "unified/addons/infinityexpansion2/source.sha",
                    "io/github/thebusybiscuit/slimefun4/implementation/Slimefun.class",
                    "net/guizhanss/infinityexpansion2/InfinityExpansion2.class",
                    "net/guizhanss/infinityexpansion2/implementation/items/storage/StorageUnit.class",
                    "net/guizhanss/infinityexpansion2/implementation/items/storage/StorageCache.class",
                    "net/guizhanss/infinityexpansion2/implementation/items/storage/StorageInputReceipt.class",
                    "net/guizhanss/infinityexpansion2/implementation/items/storage/StorageOutputReceipt.class"}
        if not required.issubset(names):
            raise ValueError("Compiled actual core/IE2 storage implementation is absent")
        if (jar.read("unified/legacy-source.sha").decode().strip() != CORE_PIN
                or jar.read("unified/addons/infinityexpansion2/source.sha").decode().strip() != IE2_PIN):
            raise ValueError("Pinned actual core/IE2 source differs")
        if not re.search(r"(?m)^api-version:\s*['\"]?26\.3['\"]?\s*$", jar.read("plugin.yml").decode()):
            raise ValueError("Candidate must declare the 26.3 runtime target")


def build_probe(output, dependencies, javac):
    output.mkdir(parents=True, exist_ok=False)
    lock = json.loads((PROBE / "paper-api-lock.json").read_bytes())
    if (len(dependencies) != len(lock["files"]) or len({path.name for path in dependencies}) != len(dependencies)
            or {path.name: sha256(path) for path in dependencies} != lock["files"]):
        raise ValueError("Probe compiler inputs differ from exact provided API lock")
    for path in dependencies:
        with zipfile.ZipFile(path) as jar:
            if any(is_excluded_path(name) or name in ("plugin.yml", "paper-plugin.yml")
                    or name.startswith(("io/github/thebusybiscuit/slimefun4/", "net/guizhanss/infinityexpansion2/"))
                    for name in jar.namelist()):
                raise ValueError("Observer may not compile against implementation JARs")
    version = subprocess.run([javac, "-version"], capture_output=True, text=True, check=True).stdout.strip()
    if not re.search(r"\bjavac 25(?:\.|\s|$)", version):
        raise ValueError("Java 25 javac required")
    source = PROBE / "src/main/java" / (PACKAGE + "IE2StorageProbe.java")
    classes = output / "classes"
    classes.mkdir()
    compiled = subprocess.run([javac, "--release", "25", "-proc:none", "-encoding", "UTF-8", "-cp",
                               os.pathsep.join(str(path.resolve()) for path in dependencies),
                               "-d", str(classes), str(source)], capture_output=True, text=True)
    (output / "javac.log").write_text(compiled.stdout + compiled.stderr)
    if compiled.returncode:
        raise RuntimeError("Observer compilation failed: " + str(output / "javac.log"))
    entries = {path.relative_to(classes).as_posix(): path.read_bytes() for path in classes.rglob("*.class")}
    if ENTRY not in entries or any(not name.startswith(PACKAGE) for name in entries):
        raise ValueError("Unexpected observer compiler output")
    descriptor = PROBE / "src/main/resources/plugin.yml"
    entries["plugin.yml"] = descriptor.read_bytes()
    jar = output / "TestOnly-IE2StorageProbe.jar"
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


def exercise(server, action, token, evidence):
    deadline = time.monotonic() + 120
    attempts = []
    while time.monotonic() < deadline:
        nonce = uuid.uuid4().hex
        start = len(server.lines)
        server.send(f"ie2storageprobe {nonce} {action}")
        block = server.wait_for(lambda text: PREFIX in text and f'"nonce":"{nonce}"' in text, 20, start)
        attempts.append(block)
        evidence.write_text("".join(attempts)) # Keep raw failed/waiting observations before interpreting them.
        row = parse_response(block, nonce, action, token)
        if row is not None:
            return row
        time.sleep(1)
    raise RuntimeError("Actual IE2 ticker/persistence did not reach expected state within bounded window")


def run_phase(directory, java, evidence, phase, token):
    server = Server(directory, java, evidence / f"{phase}.log")
    try:
        server.wait_for(lambda text: "Done (" in text, 240)
        # Paper publishes exact version/API identity during real startup. The
        # console version command also invokes its unrelated online updater;
        # do not require that network side effect to inspect this pinned server.
        identity = PAPER_VERSION.findall("".join(server.lines))
        if len(identity) != 1:
            raise ValueError("Exactly one actual Paper26.3 startup identity required")
        (evidence / f"{phase}-health.txt").write_text(identity[0] + "\n" + health(server, phase == "restart"))
        if phase == "boot":
            exercise(server, "seed", token, evidence / "seed-raw.txt")
            exercise(server, "advance", token, evidence / "advance-raw.txt")
        observed = exercise(server, "capture" if phase == "boot" else "inspect", token, evidence / f"{phase}-raw.txt")
        time.sleep(3) # Let subsequent real ticks run; never invoke the machine ticker from the observer.
        repeated = exercise(server, "inspect", token, evidence / f"{phase}-repeated-raw.txt")
        if snapshot_identity(observed["snapshot"]) != snapshot_identity(repeated["snapshot"]):
            raise ValueError("IE2 machine/world changed after subsequent actual ticks")
        health(server, phase == "restart")
    finally:
        server.stop()
    failures = [line.strip() for line in server.lines if BAD_LOG.search(line) or BAD_SHUTDOWN.search(line)]
    if failures or not any("Stopping server" in line for line in server.lines):
        raise RuntimeError("Strict native error/drain/shutdown gate failed: " + repr(failures[:10]))
    return observed


def policy_bytes():
    return ("modules:\n  slimefun:\n    guide-visible: true\n    player-crafting: true\n"
            "  infinityexpansion2:\n    guide-visible: false\n    player-crafting: false\n").encode()


def seed_mojang_cache(server_jar, source, directory):
    """Reuse only official cache bytes bound by the verified Paper launcher."""
    with zipfile.ZipFile(server_jar) as launcher:
        digest, url, name = launcher.read("META-INF/download-context").decode().strip().split("\t")
    if (not re.fullmatch(r"[0-9a-f]{64}", digest) or name != "mojang_26.3.jar"
            or not re.fullmatch(r"https://piston-data\.mojang\.com/v1/objects/[0-9a-f]{40}/server\.jar", url)):
        raise ValueError("Unexpected official Paper bootstrap cache declaration")
    if source.is_symlink() or not source.is_file() or sha256(source) != digest:
        raise ValueError("Official Mojang cache differs from reviewed Paper download context")
    cache = directory / "cache"
    cache.mkdir(exist_ok=False)
    shutil.copyfile(source, cache / name)
    if sha256(cache / name) != digest:
        raise ValueError("Copied official Mojang cache failed checksum verification")
    return {"name": name, "sha256": digest, "url": url, "source": "verified-existing-official-cache",
            "validation": "SHA-256 from pinned Paper META-INF/download-context"}


def persistence_files(directory):
    """Hash actual persisted world/core files after stop, without changing them."""
    roots = [directory / "data-storage/Slimefun"]
    roots += [path for path in directory.iterdir() if path.is_dir() and path.name.startswith("unified_ie2_storage_")]
    result = {}
    for root in roots:
        if root.is_dir():
            for path in sorted(root.rglob("*")):
                if path.is_symlink():
                    raise ValueError("Symlink in isolated persistent storage")
                if path.is_file() and path.name != "session.lock":
                    result[path.relative_to(directory).as_posix()] = {"size": path.stat().st_size, "sha256": sha256(path)}
    if not any(name.endswith(".mca") for name in result):
        raise ValueError("Actual saved world region data is absent")
    database = directory / "data-storage/Slimefun/block-storage.db"
    clean = directory / "data-storage/Slimefun/.clean-shutdown"
    if not database.is_file() or not database.stat().st_size or not clean.is_file():
        raise ValueError("Real block database or clean-shutdown persistence marker absent")
    with sqlite3.connect(database.resolve().as_uri() + "?mode=ro", uri=True) as db:
        db.execute("PRAGMA query_only = ON")
        if db.execute("PRAGMA quick_check").fetchall() != [("ok",)]:
            raise ValueError("Saved core block database failed quick_check")
    result["data-storage/Slimefun/block-storage.db"]["quick_check"] = "ok"
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--jar", type=Path)
    parser.add_argument("--jar-sha256")
    parser.add_argument("--revision")
    parser.add_argument("--compile-dependency", type=Path, action="append", default=[])
    parser.add_argument("--java-home", type=Path)
    parser.add_argument("--server-lock", type=Path, default=ROOT / "integration/native/paper-26.3-273.json")
    parser.add_argument("--server-jar", type=Path)
    parser.add_argument("--mojang-cache", type=Path, help="Optional official launcher cache; checked against pinned Paper metadata")
    parser.add_argument("--evidence", type=Path, required=True)
    parser.add_argument("--compile-only", action="store_true")
    parser.add_argument("--accept-eula", action="store_true")
    args = parser.parse_args()
    if not args.compile_only and (not args.accept_eula or args.jar is None
            or not re.fullmatch(r"[0-9a-f]{40}", args.revision or "")
            or not re.fullmatch(r"[0-9a-f]{64}", args.jar_sha256 or "")):
        parser.error("Native execution requires exact --jar, --jar-sha256, --revision and --accept-eula")
    args.evidence.mkdir(parents=True, exist_ok=False)
    receipt = {"schema": 1, "revision": args.revision, "state": "NOT_RUN", "runtime_qualified": False,
               "harness_sha256": sha256(Path(__file__)), "source_pins": {"core": CORE_PIN, "infinityexpansion2": IE2_PIN},
               "helper_sha256": {name: sha256(ROOT / "scripts" / name) for name in
                                 ("native_ie2_smoke.py", "native_networks_storage_smoke.py", "check_excluded_source.py")},
               "not_tested": LIMITATIONS, "boot": None, "restart": None}
    try:
        home = args.java_home or (Path(os.environ["JAVA_HOME"]) if os.environ.get("JAVA_HOME") else None)
        java, javac = (str(home / "bin" / name) if home else name for name in ("java", "javac"))
        java_version = subprocess.run([java, "-version"], capture_output=True, text=True, check=True).stderr.strip()
        if not re.search(r'(?:version ")?25[.\s]', java_version):
            raise ValueError("Java 25 required")
        observer, built = build_probe(args.evidence / "test-only-probe", args.compile_dependency, javac)
        receipt.update(java_version=java_version, test_only_probe=built)
        if args.compile_only:
            receipt["probe_compile_status"] = "PASSED"
            return
        if sha256(args.jar) != args.jar_sha256:
            raise ValueError("Candidate bytes differ from authorized exact artifact")
        verify_unified_artifact(args.jar)
        lock = json.loads(args.server_lock.read_bytes())
        if (lock["platform"], lock["minecraft"], lock["java"], lock["sha256"]) != (
                "paper", "26.3", 25, "2279e4e07120679c8847eee24565b37494b8189b7fd9f33767a3757f2f041364"):
            raise ValueError("Reviewed exact Paper 26.3 build273 required")
        receipt.update(unified_sha256=args.jar_sha256, server=lock, server_lock_sha256=sha256(args.server_lock))
        token = uuid.uuid4().hex
        base = ROOT / "build/native-ie2-storage"
        base.mkdir(parents=True, exist_ok=True)
        directory = Path(tempfile.mkdtemp(prefix="paper-26.3-", dir=base))
        receipt.update(isolated_directory=str(directory), fixture_token=token)
        if args.server_jar:
            shutil.copyfile(args.server_jar, directory / "server.jar")
        else:
            request = urllib.request.Request(lock["url"], headers={"User-Agent": "SlimefunUnified-IE2-storage-probe/1"})
            with urllib.request.urlopen(request, timeout=60) as response, (directory / "server.jar").open("wb") as target:
                shutil.copyfileobj(response, target)
        if sha256(directory / "server.jar") != lock["sha256"]:
            raise ValueError("Native Paper bytes differ from pinned server")
        if args.mojang_cache:
            receipt["bootstrap_cache"] = seed_mojang_cache(directory / "server.jar", args.mojang_cache, directory)
        plugins = directory / "plugins"
        for name in ("Slimefun", "bStats", "UnifiedIE2StorageProbe"):
            (plugins / name).mkdir(parents=True)
        shutil.copyfile(args.jar, plugins / "SlimefunUnified.jar")
        shutil.copyfile(observer, plugins / observer.name)
        world = "unified_ie2_storage_" + token
        (plugins / "UnifiedIE2StorageProbe/config.yml").write_text(f"fixture-token: '{token}'\nworld-name: '{world}'\n")
        (directory / ".unified-ie2-storage-fixture").write_text(token + "\n")
        policy = plugins / "Slimefun/UnifiedModules.yml"
        policy.write_bytes(policy_bytes())
        (plugins / "bStats/config.yml").write_text("enabled: false\n")
        (directory / "eula.txt").write_text("eula=true\n")
        (directory / "server.properties").write_text(
            f"server-ip=127.0.0.1\nserver-port={available_port()}\nonline-mode=true\nwhite-list=true\n"
            "enforce-whitelist=true\nmax-players=1\nview-distance=2\nsimulation-distance=2\n"
            f"level-name={world}\nlevel-seed=20261202\nlevel-type=minecraft:normal\n"
            "enable-rcon=false\nenable-query=false\npause-when-empty-seconds=-1\n")
        receipt["boot"] = run_phase(directory, java, args.evidence, "boot", token)
        receipt["boot_persistence"] = persistence_files(directory)
        expected = plugins / "UnifiedIE2StorageProbe/expected-fixture.yml"
        before = expected.read_bytes()
        (args.evidence / "expected-fixture.yml").write_bytes(before)
        if policy.read_bytes() != policy_bytes():
            raise ValueError("Disabled player-policy bytes changed unexpectedly")
        receipt["restart"] = run_phase(directory, java, args.evidence, "restart", token)
        receipt["restart_persistence"] = persistence_files(directory)
        if expected.read_bytes() != before or policy.read_bytes() != policy_bytes():
            raise ValueError("Restart changed immutable expectation or disabled player policy")
        compare_roundtrip(receipt["boot"], receipt["restart"])
        receipt["state"] = "PAPER_IE2_STORAGE_WORLD_ROUNDTRIP_PASSED"
    except Exception as failure:
        receipt["state"] = "FAILED"
        receipt["error"] = str(failure)
        raise
    finally:
        (args.evidence / "receipt.json").write_text(json.dumps(receipt, indent=2) + "\n")
        print(json.dumps(receipt, indent=2))


if __name__ == "__main__":
    main()
