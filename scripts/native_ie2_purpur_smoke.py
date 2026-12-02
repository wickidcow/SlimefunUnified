#!/usr/bin/env python3
"""Strict, separate Purpur 26.3 IE2 bootstrap/registration/world-UUID restart probe.

The original Paper harness/proofs are unchanged. A separately compiled read-only
Bukkit observer reports the actual server identity and world UUIDs. This probe
does not qualify gameplay, migration, anti-dupe, crash recovery or Folia safety.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import socket
import subprocess
import tempfile
import time
import traceback
import urllib.request
import uuid
import zipfile

if __package__:
    from . import native_ie2_smoke as ie2
    from .check_excluded_source import is_excluded_path
    from .run_mobdrops_native_ci import obtain_inputs
else:
    import native_ie2_smoke as ie2
    from check_excluded_source import is_excluded_path
    from run_mobdrops_native_ci import obtain_inputs


ROOT = Path(__file__).resolve().parents[1]
PROBE = ROOT / "test-probes/ie2-purpur"
LOCK_PATH = ROOT / "integration/native/purpur-26.3-2661.json"
API_LOCK = ROOT / "test-probes/mobdrops/compile-inputs.json"
BASELINE = ROOT / "integration/evidence/ie2-paper-26.3-bootstrap.json"
PREFIX = "UNIFIED_PURPUR_BOOTSTRAP "
PACKAGE = "com/wickidcow/slimefununified/testprobe/"
ENTRY = PACKAGE + "PurpurBootstrapProbe.class"
SOURCE = PROBE / "src/main/java" / (PACKAGE + "PurpurBootstrapProbe.java")
DESCRIPTOR = PROBE / "src/main/resources/plugin.yml"
BUILD = 2661
SERVER_SHA256 = "2497b774580107ff0b9bc14fed86e87282162f9971fdaa3dd6836304b03dbcc5"
SERVER_MD5 = "555bf273fec88a7d0912c4de918b1f3f"
METADATA_SHA256 = "6e5fb5508f72a39bbffe2dafcc82315515d206e8018c94d94c941655f0bfd290"
SOURCE_COMMIT = "86a804a61427a8a194a52971a4bdcf78f908450a"
IE2_PIN = "5ef7e82dc745f0e27bfc33717ab55e012e9ce567"
METADATA_URL = "https://api.purpurmc.org/v2/purpur/26.3/2661"
COMMANDS = ("ie2 doctor status", "sf doctor core", "sf doctor status", "sf doctor addons status")
# Preserve the combined host's database drain warning failures in this platform probe.
BAD_SHUTDOWN = re.compile(
    r"Networks database shutdown exceeded its drain deadline|Networks database worker did not stop|"
    r"Networks could not write the final drawer recovery checkpoint|Failed to close the Networks drawer database cleanly"
)
LIMITATIONS = ["saved item/machine world round-trips", "migration from existing server data",
               "player Guide/manual-crafting UI and OP bypass", "automation", "anti-dupe",
               "crash recovery", "Folia scheduler safety", "other-addon gameplay"]


def unique_object(pairs):
    value = dict(pairs)
    if len(value) != len(pairs):
        raise ValueError("Duplicate JSON observation field")
    return value


def read_json(data):
    return json.loads(data, object_pairs_hook=unique_object)


def validate_lock(lock):
    expected = {"schema": 1, "platform": "purpur", "minecraft": "26.3", "build": BUILD, "java": 25,
                "name": "purpur-26.3-2661.jar", "metadata_url": METADATA_URL,
                "url": METADATA_URL + "/download", "md5": SERVER_MD5, "sha256": SERVER_SHA256,
                "metadata_sha256": METADATA_SHA256, "source_commit": SOURCE_COMMIT, "size": 58186754}
    if any(type(lock.get(key)) is not type(value) or lock.get(key) != value for key, value in expected.items()):
        raise ValueError("This probe requires the reviewed official Purpur 26.3 build 2661 / Java 25 lock")


def validate_metadata(data, lock):
    validate_lock(lock)
    if hashlib.sha256(data).hexdigest() != lock["metadata_sha256"]:
        raise ValueError("Official Purpur build metadata differs from the reviewed bytes")
    metadata = read_json(data)
    if ((metadata.get("project"), metadata.get("version"), metadata.get("build"), metadata.get("result"),
         metadata.get("md5")) != ("purpur", "26.3", str(BUILD), "SUCCESS", SERVER_MD5)
            or not metadata.get("commits") or metadata["commits"][-1].get("hash") != SOURCE_COMMIT):
        raise ValueError("Purpur build metadata does not describe the exact successful official build")
    return metadata


def validate_server(path, lock):
    validate_lock(lock)
    if path.stat().st_size != lock["size"] or ie2.sha256(path) != lock["sha256"]:
        raise ValueError("Purpur server size/SHA-256 differs from the exact reviewed official binary")
    with path.open("rb") as stream:
        published = hashlib.file_digest(stream, lambda: hashlib.md5(usedforsecurity=False)).hexdigest()
    if published != lock["md5"]:
        raise ValueError("Purpur server differs from the publisher's MD5")
    with zipfile.ZipFile(path) as archive:
        version = read_json(archive.read("version.json"))
        if (version.get("id"), version.get("java_version")) != ("26.3", 25):
            raise ValueError("Purpur server embeds an unexpected Minecraft/Java version")


def validate_product(path):
    with zipfile.ZipFile(path) as archive:
        names = archive.namelist()
        if len(names) != len(set(names)) or any(name.endswith(".jar") or name.startswith(PACKAGE) for name in names):
            raise ValueError("Unified contains duplicate entries, a nested JAR or test-observer classes")
        if any(is_excluded_path(name) for name in names):
            raise ValueError("Owner-excluded content in the candidate")
        descriptor = archive.read("plugin.yml").decode()
        if (not re.search(r"(?m)^api-version:\s*['\"]?26\.3['\"]?\s*$", descriptor)
                or not re.search(r"(?m)^folia-supported:\s*false\s*$", descriptor)):
            raise ValueError("Purpur requires the normal 26.3 experimental artifact without a Folia override")
        pin = archive.read("unified/addons/infinityexpansion2/source.sha").decode().strip()
        if pin != IE2_PIN or "net/guizhanss/infinityexpansion2/InfinityExpansion2.class" not in names:
            raise ValueError("The exact source-compiled IE2 implementation is required")
        return {name: archive.read(name).decode().strip() for name in names if name.endswith(".sha")}


def build_probe(output, inputs, javac):
    expected = read_json(API_LOCK.read_bytes())
    paths = [inputs / entry["name"] for entry in expected["inputs"]]
    if len(paths) != 6 or len({path.name for path in paths}) != 6:
        raise ValueError("Unexpected provided compiler inventory")
    for record, path in zip(expected["inputs"], paths):
        if path.is_symlink() or ie2.sha256(path) != record["sha256"]:
            raise ValueError("Provided compiler API bytes changed: " + record["name"])
        with zipfile.ZipFile(path) as archive:
            names = archive.namelist()
            if any(is_excluded_path(name) or name in ("plugin.yml", "paper-plugin.yml") for name in names):
                raise ValueError("Observer classpath must contain only reviewed provided APIs/libraries")
    output.mkdir(parents=True, exist_ok=False)
    version = subprocess.run([javac, "-version"], capture_output=True, text=True, check=True, timeout=20).stdout.strip()
    if not re.fullmatch(r"javac 25(?:\.[\w.+-]+)?", version):
        raise ValueError("Java 25 javac is required")
    classes = output / "classes"
    classes.mkdir()
    result = subprocess.run([javac, "--release", "25", "-proc:none", "-encoding", "UTF-8", "-cp",
                             os.pathsep.join(str(path.resolve()) for path in paths), "-d", str(classes), str(SOURCE)],
                            capture_output=True, text=True, timeout=90)
    (output / "javac.log").write_text(result.stdout + result.stderr)
    if result.returncode:
        raise RuntimeError("Read-only Purpur observer compilation failed; see javac.log")
    entries = {path.relative_to(classes).as_posix(): path.read_bytes() for path in classes.rglob("*.class")}
    if set(entries) != {ENTRY} or int.from_bytes(entries[ENTRY][6:8], "big") != 69:
        raise ValueError("Unexpected read-only observer class output")
    entries["plugin.yml"] = DESCRIPTOR.read_bytes()
    jar = output / "TestOnly-PurpurBootstrapProbe.jar"
    with zipfile.ZipFile(jar, "x", compression=zipfile.ZIP_DEFLATED) as archive:
        for name, data in sorted(entries.items()):
            entry = zipfile.ZipInfo(name, (2026, 12, 2, 0, 0, 0))
            entry.compress_type = zipfile.ZIP_DEFLATED
            archive.writestr(entry, data)
    receipt = {"schema": 1, "compiler": version, "test_only": True, "native_execution": "NOT_RUN",
               "source_sha256": ie2.sha256(SOURCE), "descriptor_sha256": ie2.sha256(DESCRIPTOR),
               "jar_sha256": ie2.sha256(jar), "compile_lock_sha256": ie2.sha256(API_LOCK),
               "compile_inputs": [{"name": path.name, "sha256": ie2.sha256(path)} for path in paths],
               "packaged_implementation_dependencies": []}
    (output / "probe-build-receipt.json").write_text(json.dumps(receipt, indent=2) + "\n")
    return jar, receipt


def parse_identity(text, nonce, directory, world_name):
    records = []
    for line in ie2.ANSI.sub("", text).splitlines():
        if PREFIX in line:
            record = read_json(line.split(PREFIX, 1)[1])
            if record.get("nonce") == nonce:
                records.append(record)
    if len(records) != 1:
        raise ValueError("Expected exactly one fresh read-only Purpur observer reply")
    record = records[0]
    if (record.get("schema") != 1 or record.get("server_name") != "Purpur"
            or record.get("minecraft_version") != "26.3"
            or not re.match(r"^26\.3(?:[.\-]|$)", record.get("bukkit_version", ""))
            or not re.search(r"(?:^26\.3-2661(?:[-+ @]|$)|git-Purpur-2661(?:[- (]|$))",
                             record.get("server_version", ""))):
        raise ValueError("Running server brand/Minecraft/build is not the exact locked Purpur target")
    worlds = record.get("worlds", [])
    if (len(worlds) != 3 or {world.get("environment") for world in worlds} != {"NORMAL", "NETHER", "THE_END"}
            or len({world.get("name") for world in worlds}) != 3
            or not any(world.get("name") == world_name and world.get("environment") == "NORMAL" for world in worlds)):
        raise ValueError("The three actual isolated loaded world identities were not observed")
    identities = set()
    for world in worlds:
        identity = uuid.UUID(world["uuid"])
        if not identity.int or identity in identities:
            raise ValueError("Missing or duplicate native world UUID")
        identities.add(identity)
        path = Path(world["folder"]).resolve()
        if path == directory.resolve() or not path.is_relative_to(directory.resolve()):
            raise ValueError("Observed world is outside the new isolated fixture")
    return record


def registration(text, policy_enabled):
    matches = ie2.CENSUS.findall(ie2.ANSI.sub("", text))
    if len(matches) != 1:
        raise ValueError("Expected one fresh IE2 registration census")
    fields = matches[0].split("; ")
    if len({field.split("=", 1)[0] for field in fields}) != len(fields):
        raise ValueError("Duplicate IE2 census field")
    observed = ie2.census(text)
    baseline = read_json(BASELINE.read_bytes())
    if baseline.get("source_sha") != IE2_PIN:
        raise ValueError("Reviewed IE2 identity baseline has a different source pin")
    expected = dict(baseline["receipt"]["boot"])
    expected.update({key: str(policy_enabled).lower() for key in ("guide-visible", "player-crafting")})
    if observed != expected:
        raise ValueError("IE2 identities/recipes/independent policy differ from the pinned registry baseline")
    return observed


def policy_bytes(enabled):
    flag = str(enabled).lower()
    return ("modules:\n  slimefun:\n    guide-visible: true\n    player-crafting: true\n"
            f"  infinityexpansion2:\n    guide-visible: {flag}\n    player-crafting: {flag}\n").encode()


def observe(server, directory, world_name, policy_enabled, restart):
    deadline = time.monotonic() + 90
    while time.monotonic() < deadline:
        nonce = uuid.uuid4().hex
        start = len(server.lines)
        for command in COMMANDS:
            server.send(command)
        server.send("unifiedpurpurprobe " + nonce)
        text = server.wait_for(lambda value: "Addon callback failures observed:" in value
                               and "Previous clean shutdown:" in value and ie2.CENSUS.search(value)
                               and PREFIX in value and f'"nonce":"{nonce}"' in value, 20, start)
        if all(token in text for token in ie2.REQUIRED_HEALTH):
            if restart and "Previous clean shutdown: Yes" not in text:
                raise RuntimeError("Core did not acknowledge the previous clean shutdown")
            return {"identity": parse_identity(text, nonce, directory, world_name),
                    "registry": registration(text, policy_enabled)}, text
        time.sleep(2)
    raise RuntimeError("Shared core did not reach finalized healthy readiness")


def compare_observations(first, second, restart=False):
    for key in ("server_name", "server_version", "minecraft_version", "bukkit_version", "worlds"):
        if first["identity"][key] != second["identity"][key]:
            raise ValueError("Server or world UUID identity changed: " + key)
    if first["identity"]["nonce"] == second["identity"]["nonce"]:
        raise ValueError("A stale observer reply cannot prove a second observation")
    for key, value in first["registry"].items():
        expected = "false" if restart and key in ("guide-visible", "player-crafting") else value
        if second["registry"].get(key) != expected:
            raise ValueError("IE2 registry/recipe/policy changed unexpectedly: " + key)


def run_phase(directory, java, reports, phase, world_name, policy_enabled):
    server = ie2.Server(directory, java, reports / (phase + ".log"))
    try:
        server.wait_for(lambda text: "Done (" in text, 240)
        first, initial = observe(server, directory, world_name, policy_enabled, phase == "restart")
        time.sleep(5)
        second, final = observe(server, directory, world_name, policy_enabled, phase == "restart")
        compare_observations(first, second)
        (reports / (phase + "-diagnostics.txt")).write_text(initial + final, encoding="utf-8")
    finally:
        server.stop()
    errors = [line.strip() for line in server.lines if ie2.BAD_LOG.search(line) or BAD_SHUTDOWN.search(line)]
    if errors or not any("Stopping server" in line for line in server.lines):
        raise RuntimeError("Strict Purpur error/shutdown gate failed: " + repr(errors[:10]))
    return {"first": first, "final": second, "strict_errors": [], "exit_code": server.process.returncode,
            "log_sha256": ie2.sha256(reports / (phase + ".log")), "clean_stop_observed": True}


def available_port():
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        return listener.getsockname()[1]


def fetch(url):
    request = urllib.request.Request(url, headers={"User-Agent": ie2.USER_AGENT})
    with urllib.request.urlopen(request, timeout=60) as response:
        return response.read()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--jar", type=Path, required=True)
    parser.add_argument("--jar-sha256", required=True)
    parser.add_argument("--revision", required=True)
    parser.add_argument("--server-lock", type=Path, default=LOCK_PATH)
    parser.add_argument("--server-jar", type=Path)
    parser.add_argument("--inputs", type=Path, help="Existing exact provided compiler inputs; read-only")
    parser.add_argument("--java-home", type=Path)
    parser.add_argument("--evidence", type=Path, required=True)
    parser.add_argument("--accept-eula", action="store_true")
    args = parser.parse_args(argv)
    if (not args.accept_eula or not re.fullmatch(r"[a-f0-9]{40}", args.revision)
            or not re.fullmatch(r"[a-f0-9]{64}", args.jar_sha256)):
        parser.error("Exact candidate revision/SHA-256 and explicit isolated EULA acceptance are required")
    evidence = args.evidence.resolve()
    evidence.mkdir(parents=True, exist_ok=False)
    receipt = {"schema": 1, "module": "infinityexpansion2", "revision": args.revision,
               "unified_sha256": args.jar_sha256, "state": "NOT_RUN", "runtime_qualified": False,
               "harness_sha256": ie2.sha256(Path(__file__)), "server_helper_sha256": ie2.sha256(ROOT / "scripts/native_ie2_smoke.py"),
               "baseline_sha256": ie2.sha256(BASELINE), "boot": None, "restart": None, "not_tested": LIMITATIONS}
    try:
        if ie2.sha256(args.jar) != args.jar_sha256:
            raise ValueError("Unified candidate differs from the supplied exact artifact digest")
        receipt["source_pins"] = validate_product(args.jar)
        lock = read_json(args.server_lock.read_bytes())
        validate_lock(lock)
        metadata = fetch(lock["metadata_url"])
        (evidence / "official-build-metadata.json").write_bytes(metadata)
        validate_metadata(metadata, lock)
        receipt.update(server=lock, official_metadata_sha256=hashlib.sha256(metadata).hexdigest())
        java_home = args.java_home or (Path(os.environ["JAVA_HOME"]) if os.environ.get("JAVA_HOME") else None)
        java = str(java_home / "bin/java") if java_home else "java"
        javac = str(java_home / "bin/javac") if java_home else "javac"
        version = subprocess.run([java, "-version"], capture_output=True, text=True, check=True, timeout=20).stderr.strip()
        if not re.search(r'(?:version ")?25[.\s]', version):
            raise ValueError("Java 25 is required")
        receipt["java_version"] = version
        inputs = args.inputs
        if inputs is None:
            inputs = ROOT / "build/purpur-probe-api"
            obtain_inputs(inputs)
        helper, helper_receipt = build_probe(evidence / "test-only-probe", inputs, javac)
        receipt["test_only_probe"] = helper_receipt
        base = ROOT / "build/native-ie2-purpur"
        base.mkdir(parents=True, exist_ok=True)
        directory = Path(tempfile.mkdtemp(prefix="purpur-26.3-", dir=base))
        receipt["isolated_directory"] = str(directory)
        server_jar = directory / "server.jar"
        if args.server_jar:
            shutil.copyfile(args.server_jar, server_jar)
        else:
            server_jar.write_bytes(fetch(lock["url"]))
        validate_server(server_jar, lock)
        plugins = directory / "plugins"
        plugins.mkdir()
        shutil.copyfile(args.jar, plugins / "SlimefunUnified.jar")
        if ie2.sha256(plugins / "SlimefunUnified.jar") != args.jar_sha256:
            raise ValueError("Copied product artifact changed before launch")
        shutil.copyfile(helper, plugins / helper.name)
        (plugins / "bStats").mkdir()
        (plugins / "bStats/config.yml").write_text("enabled: false\n")
        (plugins / "Slimefun").mkdir()
        policy = plugins / "Slimefun/UnifiedModules.yml"
        policy.write_bytes(policy_bytes(True))
        world_name = "unified_purpur_" + uuid.uuid4().hex
        receipt["world_name"] = world_name
        (directory / "eula.txt").write_text("eula=true\n")
        (directory / "server.properties").write_text(
            f"server-ip=127.0.0.1\nserver-port={available_port()}\nonline-mode=true\nwhite-list=true\n"
            "enforce-whitelist=true\nmax-players=1\nview-distance=2\nsimulation-distance=2\n"
            f"level-name={world_name}\nlevel-seed=20261202\nlevel-type=minecraft:normal\n"
            "enable-rcon=false\nenable-query=false\npause-when-empty-seconds=-1\n")
        receipt["boot"] = run_phase(directory, java, evidence, "boot", world_name, True)
        if policy.read_bytes() != policy_bytes(True):
            raise ValueError("Initial IE2 player policy bytes changed unexpectedly")
        (evidence / "policy-before.yml").write_bytes(policy.read_bytes())
        policy.write_bytes(policy_bytes(False))
        receipt["restart"] = run_phase(directory, java, evidence, "restart", world_name, False)
        if policy.read_bytes() != policy_bytes(False):
            raise ValueError("Restart changed the requested policy-disabled fixture")
        (evidence / "policy-after.yml").write_bytes(policy.read_bytes())
        compare_observations(receipt["boot"]["final"], receipt["restart"]["first"], restart=True)
        receipt["state"] = "PURPUR_BOOT_RESTART_REGISTRATION_PASSED"
        return 0
    except (Exception, KeyboardInterrupt) as failure:
        receipt.update(state="FAILED", error=str(failure), error_type=type(failure).__name__, traceback=traceback.format_exc())
        return 1
    finally:
        (evidence / "receipt.json").write_text(json.dumps(receipt, indent=2) + "\n")
        print(json.dumps(receipt, indent=2), flush=True)


if __name__ == "__main__":
    raise SystemExit(main())
