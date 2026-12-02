#!/usr/bin/env python3
"""Real Paper 26.3 MobDrops death/reload/restart checks in a NEW isolated world.

Requires an experimental Unified JAR with MobDrops already bootstrapped. The
observer plugin is compiled separately against the exact Paper API and never
enters Unified.jar. This does not qualify production, full gameplay or Folia.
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
import urllib.request
import uuid
import zipfile

from check_excluded_source import is_excluded_path
from native_ie2_smoke import ANSI, BAD_LOG, REQUIRED_HEALTH, Server, sha256


ROOT = Path(__file__).resolve().parents[1]
PROBE = ROOT / "test-probes/mobdrops"
PREFIX = "UNIFIED_MOBDROPS_PROBE "
PACKAGE = "com/wickidcow/slimefununified/testprobe/"
ENTRY = PACKAGE + "MobDropsNativeProbe.class"
ITEM_ID = "MAGIC_LUMP_1"
AMOUNT = 3
CONFIG = b"""# Historical MobDrops test canary: preserve these exact bytes.
settings:
  autoUpdate: false
drops:
  - entity: ZOMBIE
    name: '&aUnified MobDrops Probe'
    nbtTag: 'unified_mobdrops_probe:eligible'
    drops:
      - slimefunItem: MAGIC_LUMP_1
        chance: 100
        amount: 3
"""
LEGACY_CONFIG = b"""settings:
  autoUpdate: false
drops:
  - entity: ZOMBIE
    name: '&aUnified MobDrops Probe'
    nbtTag: 'unified_mobdrops_probe:eligible'
    slimefunItem: MAGIC_LUMP_1
    chance: 100
    amount: 3
"""
INVALID_CONFIG = CONFIG.replace(b"chance: 100", b"chance: .nan")
EMPTY_CONFIG = b"settings:\n  autoUpdate: false\ndrops: []\n"
# The observer reports the running server API identity in each nonce-scoped result.
# The console version command also performs an unrelated external update lookup.
HEALTH_COMMANDS = ("sf doctor core", "sf doctor status", "sf doctor addons status")
LIMITATIONS = [
    "actual player Guide/crafting UI and OP bypass", "machine/storage item world round-trips",
    "full migration", "automation", "comprehensive anti-dupe", "Folia scheduler safety",
    "Purpur and Folia native runs", "other-addon gameplay",
]


def policy_bytes(enabled):
    flag = str(enabled).lower()
    return ("modules:\n  slimefun:\n    guide-visible: true\n    player-crafting: true\n"
            f"  mobdrops:\n    guide-visible: {flag}\n    player-crafting: {flag}\n").encode()


def expected_rules_digest(empty=False):
    rules = [] if empty else [{
        "entity": "ZOMBIE", "all": False, "name": "\u00a7aUnified MobDrops Probe",
        "tag": "unified_mobdrops_probe:eligible",
        "drops": [{"id": ITEM_ID, "chance": 100.0, "amount": AMOUNT}],
    }]
    data = json.dumps(rules, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()
    return hashlib.sha256(data).hexdigest()


def parse_probe_response(text, nonce, suite, policy_enabled):
    """A stale nonce, incomplete case, extra matching drop or failed helper cannot pass."""
    if suite not in ("baseline", "retained", "empty", "legacy", "restored", "restart"):
        raise ValueError("Unknown native MobDrops scenario")
    records = []
    for line in ANSI.sub("", text).splitlines():
        if PREFIX not in line:
            continue
        record = json.loads(line.split(PREFIX, 1)[1])
        if record.get("nonce") == nonce:
            records.append(record)
    if len(records) != 1:
        raise ValueError("Expected exactly one fresh native probe response")
    record = records[0]
    if record.get("schema") != 1 or record.get("suite") != suite or record.get("ok") is not True:
        raise ValueError("Native helper rejected the actual runtime: " + repr(record))
    if (record.get("server_name") != "Paper" or record.get("minecraft_version") != "26.3"
        or not isinstance(record.get("server_version"), str) or "26.3" not in record["server_version"]):
        raise ValueError("Native observer reported an unexpected running server identity")
    if (type(record.get("listeners")) is not int or record["listeners"] != 2
        or type(record.get("command_labels")) is not int or record["command_labels"] != 4
        or record.get("bound") is not True):
        raise ValueError("MobDrops listeners/commands/shared-host binding are incomplete")
    if record.get("guide_visible") is not policy_enabled or record.get("player_crafting") is not policy_enabled:
        raise ValueError("The requested policy flags were not actually loaded")
    empty = suite == "empty"
    if (type(record.get("rule_count")) is not int or record["rule_count"] != (0 if empty else 1)
        or record.get("rules_sha256") != expected_rules_digest(empty)):
        raise ValueError("The actual configured drop snapshot differs from the intended historical rules")
    if record.get("template_unchanged") is not True:
        raise ValueError("A real death mutated the registered Slimefun item template")
    uuid.UUID(record["world_uuid"])
    expected_cases = {"matching": 0 if empty else AMOUNT}
    if suite in ("baseline", "restart"):
        expected_cases.update(wrong_entity=0, wrong_name=0, missing_tag=0)
    cases = record.get("cases", [])
    if len(cases) != len(expected_cases) or {case.get("case") for case in cases} != set(expected_cases):
        raise ValueError("Missing, duplicate or unexpected native death cases")
    ids = set()
    for case in cases:
        entity = uuid.UUID(case["entity_uuid"])
        if entity in ids or type(case.get("death_events")) is not int or case["death_events"] != 1:
            raise ValueError("Each actual entity must emit exactly one observed death event")
        ids.add(entity)
        drops = case.get("slimefun_drops")
        if not isinstance(drops, dict) or any(type(value) is not int or value < 1 for value in drops.values()):
            raise ValueError("Malformed actual Slimefun drop amounts")
        if drops.get(ITEM_ID, 0) != expected_cases[case["case"]]:
            raise ValueError("Actual death drop identity/amount differs from the deterministic expectation")
    return record


def verify_unified_artifact(path):
    with zipfile.ZipFile(path) as jar:
        names = jar.namelist()
        if len(names) != len(set(names)):
            raise ValueError("Duplicate Unified archive entries")
        if any(name.startswith(PACKAGE) or name.lower().endswith(".jar") for name in names):
            raise ValueError("A test helper or nested JAR entered the Unified distribution")
        if any(is_excluded_path(name) for name in names):
            raise ValueError("Owner-excluded content in Unified artifact")
        required = {"plugin.yml", "dev/walshy/sfmobdrops/SfMobDrops.class",
                    "dev/walshy/sfmobdrops/drops/MobDrop.class", "unified/addons/mobdrops/config.yml",
                    "unified/addons/mobdrops/source.sha", "unified/addons/mobdrops/COPYING-MIT"}
        if not required.issubset(names):
            raise ValueError("A genuinely source-packaged MobDrops artifact is required")
        if jar.read("unified/addons/mobdrops/source.sha").decode().strip() != "8943594f006a443ce8a77113f76709c871d03697":
            raise ValueError("MobDrops artifact source pin differs from the reviewed probe")
        descriptor = jar.read("plugin.yml").decode()
        if not re.search(r"(?m)^api-version:\s*['\"]?26\.3['\"]?\s*$", descriptor):
            raise ValueError("The tested artifact must declare the 26.3 runtime target")


def validate_compile_inputs(paper_api, dependencies):
    lock = json.loads((PROBE / "paper-api-lock.json").read_bytes())
    if sha256(paper_api) != lock["sha256"]:
        raise ValueError("Paper probe API differs from the exact reviewed 26.3 bytes")
    jars = [Path(paper_api), *map(Path, dependencies)]
    if len({path.resolve() for path in jars}) != len(jars):
        raise ValueError("Duplicate probe compiler dependency")
    for path in jars:
        with zipfile.ZipFile(path) as jar:
            names = jar.namelist()
            if (any(is_excluded_path(name) for name in names)
                or any(name in ("plugin.yml", "paper-plugin.yml") for name in names)
                or "io/github/thebusybiscuit/slimefun4/implementation/Slimefun.class" in names
                or any(name.startswith("dev/walshy/sfmobdrops/") for name in names)):
                raise ValueError("Probe classpath must contain provided APIs/libraries, never addon/core implementations")
    return lock, [{"name": path.name, "sha256": sha256(path)} for path in jars]


def build_probe(output, paper_api, dependencies, javac):
    """Compile only this test helper, with no Slimefun or addon binary dependency."""
    output = Path(output)
    output.mkdir(parents=True, exist_ok=False)
    lock, inputs = validate_compile_inputs(paper_api, dependencies)
    version = subprocess.run([javac, "-version"], capture_output=True, text=True, check=True).stdout.strip()
    if not re.search(r"\bjavac 25(?:\.|\s|$)", version):
        raise ValueError("Java 25 javac is required")
    source = PROBE / "src/main/java" / PACKAGE / "MobDropsNativeProbe.java"
    classes = output / "classes"
    classes.mkdir()
    compile_result = subprocess.run(
        [javac, "--release", "25", "-proc:none", "-encoding", "UTF-8", "-cp",
         os.pathsep.join(str(Path(path).resolve()) for path in [paper_api, *dependencies]),
         "-d", str(classes), str(source)], capture_output=True, text=True,
    )
    (output / "javac.log").write_text(compile_result.stdout + compile_result.stderr)
    if compile_result.returncode:
        raise RuntimeError("Test-only helper compilation failed; see " + str(output / "javac.log"))
    entries = {path.relative_to(classes).as_posix(): path.read_bytes() for path in classes.rglob("*.class")}
    if ENTRY not in entries or any(not name.startswith(PACKAGE) for name in entries):
        raise ValueError("Unexpected test-only probe compiler output")
    descriptor = PROBE / "src/main/resources/plugin.yml"
    entries["plugin.yml"] = descriptor.read_bytes()
    jar = output / "TestOnly-MobDropsNativeProbe.jar"
    with zipfile.ZipFile(jar, "x", compression=zipfile.ZIP_DEFLATED) as archive:
        for name, data in sorted(entries.items()):
            entry = zipfile.ZipInfo(name, (2026, 12, 2, 0, 0, 0))
            entry.compress_type = zipfile.ZIP_DEFLATED
            archive.writestr(entry, data)
    receipt = {
        "schema": 1, "compiler": version, "paper_api": lock, "compile_inputs": inputs,
        "source_sha256": sha256(source), "descriptor_sha256": sha256(descriptor),
        "jar_sha256": sha256(jar), "test_only": True, "native_execution": "NOT_RUN",
        "packaged_implementation_dependencies": [],
    }
    (output / "probe-build-receipt.json").write_text(json.dumps(receipt, indent=2) + "\n")
    return jar, receipt


def health(server, phase):
    deadline = time.monotonic() + 90
    while time.monotonic() < deadline:
        start = len(server.lines)
        for command in HEALTH_COMMANDS:
            server.send(command)
        block = server.wait_for(lambda text: "Previous clean shutdown:" in text
                                and "Addon callback failures observed:" in text, 20, start)
        if all(token in block for token in REQUIRED_HEALTH):
            if phase == "restart" and "Previous clean shutdown: Yes" not in block:
                raise RuntimeError("The actual core did not recognize its prior clean shutdown")
            return block
        time.sleep(2)
    raise RuntimeError("Native shared core did not become healthy")


def exercise(server, suite, policy_enabled):
    nonce = uuid.uuid4().hex
    start = len(server.lines)
    server.send(f"mobdropsprobe {nonce} {suite}")
    block = server.wait_for(lambda text: PREFIX in text and f'"nonce":"{nonce}"' in text, 25, start)
    return parse_probe_response(block, nonce, suite, policy_enabled)


def replace_and_reload(server, config, data, success):
    # Test-owned bytes in a newly created isolated directory; never a user world.
    temporary = config.with_suffix(".probe-new")
    temporary.write_bytes(data)
    temporary.replace(config)
    start = len(server.lines)
    server.send("mobdrops reload")
    expected = "Reloaded config!" if success else "Reload failed; previous mob drops are still active."
    block = server.wait_for(lambda text: "Reloaded config!" in text or "Reload failed;" in text, 20, start)
    if expected not in block:
        raise RuntimeError("The actual MobDrops reload command produced the wrong outcome")
    if config.read_bytes() != data:
        raise RuntimeError("MobDrops unexpectedly rewrote the historical configuration")


def run_phase(directory, java, evidence, phase, policy_enabled):
    server = Server(directory, java, evidence / f"{phase}.log")
    observed = {}
    config = directory / "plugins/SFMobDrops/config.yml"
    try:
        server.wait_for(lambda text: "Done (" in text, 240)
        (evidence / f"{phase}-health.txt").write_text(health(server, phase))
        observed["baseline" if phase == "boot" else "restart"] = exercise(
            server, "baseline" if phase == "boot" else "restart", policy_enabled)
        if phase == "boot":
            replace_and_reload(server, config, INVALID_CONFIG, False)
            observed["retained"] = exercise(server, "retained", policy_enabled)
            replace_and_reload(server, config, EMPTY_CONFIG, True)
            observed["empty"] = exercise(server, "empty", policy_enabled)
            replace_and_reload(server, config, LEGACY_CONFIG, True)
            observed["legacy"] = exercise(server, "legacy", policy_enabled)
            replace_and_reload(server, config, CONFIG, True)
            observed["restored"] = exercise(server, "restored", policy_enabled)
        if config.read_bytes() != CONFIG:
            raise RuntimeError("Historical config was not preserved/restored byte for byte")
        if len({record["world_uuid"] for record in observed.values()}) != 1:
            raise RuntimeError("Death/reload scenarios unexpectedly switched world identity")
        health(server, phase)
    finally:
        server.stop()
    errors = [line.strip() for line in server.lines if BAD_LOG.search(line)]
    if errors or not any("Stopping server" in line for line in server.lines):
        raise RuntimeError("Native health/shutdown failed: " + repr(errors[:10]))
    if config.read_bytes() != CONFIG:
        raise RuntimeError("Shutdown rewrote historical MobDrops config")
    return observed


def available_port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--jar", type=Path)
    parser.add_argument("--paper-api", type=Path, required=True)
    parser.add_argument("--compile-dependency", type=Path, action="append", default=[])
    parser.add_argument("--server-lock", type=Path, default=ROOT / "integration/native/paper-26.3-273.json")
    parser.add_argument("--server-jar", type=Path)
    parser.add_argument("--evidence", type=Path, required=True)
    parser.add_argument("--revision")
    parser.add_argument("--java-home", type=Path)
    parser.add_argument("--accept-eula", action="store_true")
    parser.add_argument("--compile-only", action="store_true", help="Compile the isolated observer; never start a server")
    args = parser.parse_args()
    if not args.compile_only and not args.accept_eula:
        parser.error("Use --accept-eula to accept Minecraft EULA for this isolated test")
    if not args.compile_only and (args.jar is None or not re.fullmatch(r"[a-f0-9]{40}", args.revision or "")):
        parser.error("--revision must be the exact Unified candidate commit")
    args.evidence.mkdir(parents=True, exist_ok=False)
    receipt = {"schema": 1, "revision": args.revision, "state": "NOT_RUN", "runtime_qualified": False,
               "harness_sha256": sha256(Path(__file__)),
               "server_helper_sha256": sha256(ROOT / "scripts/native_ie2_smoke.py"),
               "not_tested": LIMITATIONS, "boot": None, "restart": None}
    try:
        toolchain = args.java_home or (Path(os.environ["JAVA_HOME"]) if os.environ.get("JAVA_HOME") else None)
        java = str(toolchain / "bin/java") if toolchain else "java"
        javac = str(toolchain / "bin/javac") if toolchain else "javac"
        java_version = subprocess.run([java, "-version"], capture_output=True, text=True, check=True).stderr.strip()
        if not re.search(r'(?:version ")?25[.\s]', java_version):
            raise ValueError("Java 25 is required")
        probe_jar, probe_receipt = build_probe(args.evidence / "test-only-probe", args.paper_api,
                                               args.compile_dependency, javac)
        receipt.update(java_version=java_version, test_only_probe=probe_receipt)
        if args.compile_only:
            receipt["probe_compile_status"] = "PASSED"
            return
        verify_unified_artifact(args.jar)
        lock = json.loads(args.server_lock.read_bytes())
        if (lock["platform"], lock["minecraft"], lock["java"]) != ("paper", "26.3", 25):
            raise ValueError("This isolated probe requires the pinned Paper 26.3 / Java 25 target")
        receipt.update(unified_sha256=sha256(args.jar), server=lock, java_version=java_version,
                       test_only_probe=probe_receipt, config_sha256=hashlib.sha256(CONFIG).hexdigest())
        base = ROOT / "build/native-mobdrops"
        base.mkdir(parents=True, exist_ok=True)
        directory = Path(tempfile.mkdtemp(prefix="paper-26.3-", dir=base))
        receipt["isolated_directory"] = str(directory)
        if args.server_jar:
            shutil.copyfile(args.server_jar, directory / "server.jar")
        else:
            request = urllib.request.Request(lock["url"], headers={"User-Agent": "SlimefunUnified-MobDrops-native-probe/1"})
            with urllib.request.urlopen(request, timeout=60) as response, (directory / "server.jar").open("wb") as out:
                shutil.copyfileobj(response, out)
        if sha256(directory / "server.jar") != lock["sha256"]:
            raise ValueError("Native Paper server SHA-256 mismatch")
        plugins = directory / "plugins"
        for name in ("SFMobDrops", "Slimefun", "bStats"):
            (plugins / name).mkdir(parents=True)
        shutil.copyfile(args.jar, plugins / "SlimefunUnified.jar")
        shutil.copyfile(probe_jar, plugins / probe_jar.name)
        (plugins / "SFMobDrops/config.yml").write_bytes(CONFIG)
        policy = plugins / "Slimefun/UnifiedModules.yml"
        policy.write_bytes(policy_bytes(True))
        (plugins / "bStats/config.yml").write_text("enabled: false\n")
        (directory / "eula.txt").write_text("eula=true\n")
        (directory / "server.properties").write_text(
            f"server-ip=127.0.0.1\nserver-port={available_port()}\nonline-mode=true\nwhite-list=true\n"
            "enforce-whitelist=true\nmax-players=1\nview-distance=2\nsimulation-distance=2\n"
            "level-name=world\nlevel-seed=20261202\nlevel-type=minecraft:normal\n"
            "enable-rcon=false\nenable-query=false\npause-when-empty-seconds=-1\n")
        receipt["boot"] = run_phase(directory, java, args.evidence, "boot", True)
        if policy.read_bytes() != policy_bytes(True):
            raise RuntimeError("The initial isolated policy bytes changed unexpectedly")
        (args.evidence / "policy-before.yml").write_bytes(policy.read_bytes())
        # Only this test-owned policy file changes offline; GUI/manual-craft semantics are not claimed.
        policy.write_bytes(policy_bytes(False))
        receipt["restart"] = run_phase(directory, java, args.evidence, "restart", False)
        if policy.read_bytes() != policy_bytes(False):
            raise RuntimeError("The disabled policy bytes were not preserved through restart")
        (args.evidence / "policy-after.yml").write_bytes(policy.read_bytes())
        (args.evidence / "historical-config.yml").write_bytes((plugins / "SFMobDrops/config.yml").read_bytes())
        first, restarted = receipt["boot"]["baseline"], receipt["restart"]["restart"]
        if first["world_uuid"] != restarted["world_uuid"] or first["rules_sha256"] != restarted["rules_sha256"]:
            raise RuntimeError("Historical world identity or MobDrops rules changed across restart")
        receipt["state"] = "PAPER_DEATH_RELOAD_POLICY_RESTART_PASSED"
    except Exception as failure:
        receipt["state"] = "FAILED"
        receipt["error"] = str(failure)
        raise
    finally:
        (args.evidence / "receipt.json").write_text(json.dumps(receipt, indent=2) + "\n")
        print(json.dumps(receipt, indent=2))


if __name__ == "__main__":
    main()
