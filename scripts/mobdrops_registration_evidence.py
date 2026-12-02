#!/usr/bin/env python3
"""Validate the immutable first-passing MobDrops Paper registration evidence.

This gate accepts an actual native_mobdrops_smoke receipt, wrapped with the four
reviewed source pins and a preserved tested-input inventory. It does not run a
server, promote an addon, or qualify gameplay. A later native harness change must
not invalidate an older passing run: recorded source hashes are bound to that
run's revision and inventory, never compared unconditionally to current files.
Current candidate CI must separately execute its current native test suite.

The wrapper's tested_inputs contains schema_version, revision, source_pins,
receipt_canonical_sha256 (SHA-256 of UTF-8 JSON with sorted keys, compact
separators, ensure_ascii=False), source_files (path -> SHA-256), artifacts
(filename -> SHA-256), probe_compile_inputs (the compiler's name/hash list),
and native_outputs (historical-config.yml and both policy file hashes). Preserve
these fields and the original receipt together; they are evidence, not values
to relabel when HEAD changes. The inventory is a consistency check, not a
cryptographic attestation of an otherwise untrusted run.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re
import stat
import uuid

PROOF_PATH = Path("integration/evidence/mobdrops-paper-26.3-bootstrap.json")
SERVER_LOCK = Path("integration/native/paper-26.3-273.json")
API_LOCK = Path("test-probes/mobdrops/paper-api-lock.json")
PINS = ("legacy-core", "infinityexpansion2", "networksexp", "mobdrops")
BOOT_SUITES = ("baseline", "retained", "empty", "legacy", "restored")
PASSED = "PAPER_DEATH_RELOAD_POLICY_RESTART_PASSED"
SOURCE_PATHS = {
    "harness_sha256": "scripts/native_mobdrops_smoke.py",
    "server_helper_sha256": "scripts/native_ie2_smoke.py",
    "source_sha256": (
        "test-probes/mobdrops/src/main/java/"
        "com/wickidcow/slimefununified/testprobe/MobDropsNativeProbe.java"
    ),
    "descriptor_sha256": "test-probes/mobdrops/src/main/resources/plugin.yml",
}
# Schema-1 historical fixtures, deliberately independent of future harness edits.
CONFIG_SHA256 = "6e34e257f994e329832fcaf1db557ad197a6b89e87f7bd35bc6497317da7146b"
RULES_SHA256 = "7b176fb9bb7fc7622ebfe99ff9fe608b41441e558d6842467f483575276b7ac7"
EMPTY_RULES_SHA256 = "4f53cda18c2baa0c0354bb5f9a3ecbe5ed12ab4d8e11ba873c2f11161202b945"
NATIVE_OUTPUTS = {
    "historical-config.yml": CONFIG_SHA256,
    "policy-before.yml": "8a7d62c59eefde3305256e64a0498fb1d36f15a37370c6382293e6fb16adccbf",
    "policy-after.yml": "eb24fc6046cdece12a9c4cd5aebb5a7ccbae3dcee7a99b83168dfadf2de1f591",
}
LIMITATIONS = {
    "actual player Guide/crafting UI and OP bypass", "machine/storage item world round-trips",
    "full migration", "automation", "comprehensive anti-dupe", "Folia scheduler safety",
    "Purpur and Folia native runs", "other-addon gameplay",
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def object_value(value, name):
    require(isinstance(value, dict), name + " must be an object")
    return value


def digest(value, name, length=64):
    require(isinstance(value, str) and re.fullmatch(r"[a-f0-9]{%d}" % length, value),
            name + " must be an exact lowercase hexadecimal digest")
    return value


def canonical_sha256(value):
    """Hash a preserved JSON receipt without changing its recorded content."""
    data = json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=False, allow_nan=False).encode("utf-8")
    return hashlib.sha256(data).hexdigest()


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, "Duplicate evidence JSON key: " + key)
        result[key] = value
    return result


def invalid_constant(value):
    raise ValueError("Non-finite evidence JSON value: " + value)


def read_bytes(root, relative):
    path = root
    require(not path.is_symlink(), "Evidence root must not be a symlink")
    for part in relative.parts:
        path = path / part
        require(not path.is_symlink(), "Evidence input must not traverse a symlink: " + str(relative))
    require(stat.S_ISREG(path.stat().st_mode), "Evidence input is not a regular file: " + str(relative))
    return path.read_bytes()


def read_json(root, relative):
    return object_value(json.loads(read_bytes(root, relative), object_pairs_hook=unique_object,
                                   parse_constant=invalid_constant), str(relative))


def require_identity(actual, expected, fields, name):
    actual = object_value(actual, name)
    for field in fields:
        require(field in actual and field in expected
                and type(actual[field]) is type(expected[field]) and actual[field] == expected[field],
                name + " differs from the reviewed lock at " + field)


def compiler_inventory(value):
    require(isinstance(value, list) and value, "Probe compiler-input inventory is missing")
    result = {}
    for entry in value:
        entry = object_value(entry, "Probe compiler input")
        name = entry.get("name")
        require(isinstance(name, str) and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._+-]*\.jar", name),
                "Probe compiler input must name a provided JAR, without path traversal")
        require(name not in result, "Duplicate probe compiler input: " + name)
        result[name] = digest(entry.get("sha256"), "Probe compiler input " + name)
    return result


def verify_probe(receipt, api_lock):
    helper = object_value(receipt.get("test_only_probe"), "Test-only probe compiler receipt")
    require(type(helper.get("schema")) is int and helper["schema"] == 1,
            "Unsupported test-only probe compiler receipt schema")
    require(helper.get("test_only") is True and helper.get("packaged_implementation_dependencies") == [],
            "Probe must remain test-only with no packaged implementation dependencies")
    # This nested field describes the compiler step, not the later native run.
    require(helper.get("native_execution") == "NOT_RUN", "Unexpected probe compiler-stage native state")
    require(isinstance(helper.get("compiler"), str)
            and re.fullmatch(r"javac 25(?:[.+-][A-Za-z0-9.+-]+)?", helper["compiler"]),
            "The observer must have been compiled by Java 25")
    require_identity(helper.get("paper_api"), api_lock,
                     ("group", "artifact", "version", "sha256", "java"), "Probe Paper API")
    require((api_lock.get("group"), api_lock.get("artifact"), api_lock.get("version"), api_lock.get("java"))
            == ("io.papermc.paper", "paper-api", "26.3.build.273-stable", 25),
            "The reviewed observer API must target Paper 26.3 build 273 / Java 25")
    inputs = compiler_inventory(helper.get("compile_inputs"))
    api_sha = digest(api_lock.get("sha256"), "Probe API lock")
    require(sum(value == api_sha for value in inputs.values()) == 1,
            "Exactly one copy of the reviewed Paper API bytes is required in probe compiler inputs")
    for field in ("source_sha256", "descriptor_sha256", "jar_sha256"):
        digest(helper.get(field), "Test-only probe " + field)
    return helper, inputs


def verify_diagnostics(record, suite, policy):
    text = record.get("diagnostics")
    prefix = "Unified MobDrops registry: "
    require(isinstance(text, str) and text.startswith(prefix), "Actual MobDrops diagnostics are missing")
    fields = {}
    for segment in text[len(prefix):].split("; "):
        key, separator, value = segment.partition("=")
        require(separator and key not in fields, "Malformed or duplicated MobDrops diagnostic field")
        fields[key] = value
    expected = {
        "listeners": "2/2", "command-labels": "4/4", "rules": "0" if suite == "empty" else "1",
        "closed": "false", "bound": "true", "guide-visible": str(policy).lower(),
        "player-crafting": str(policy).lower(),
    }
    require(all(fields.get(key) == value for key, value in expected.items()),
            "Actual MobDrops lifecycle or policy diagnostics disagree with the native observation")


def verify_schema_one_scenario(record, suite, policy):
    # This is deliberately a historical schema reader, independent of the live
    # harness parser. New runtime scenarios must not reinterpret an old receipt.
    require(record.get("suite") == suite and record.get("ok") is True,
            "The actual native helper did not pass the requested scenario")
    require(type(record.get("listeners")) is int and record["listeners"] == 2
            and type(record.get("command_labels")) is int and record["command_labels"] == 4
            and record.get("bound") is True,
            "Actual MobDrops listeners/commands/shared-host binding are incomplete")
    require(record.get("guide_visible") is policy and record.get("player_crafting") is policy,
            "Actual independent policy flags differ from the requested boot/restart state")
    empty = suite == "empty"
    require(type(record.get("rule_count")) is int and record["rule_count"] == (0 if empty else 1)
            and record.get("rules_sha256") == (EMPTY_RULES_SHA256 if empty else RULES_SHA256),
            "Actual drop snapshot differs from the schema-1 historical rule identities")
    require(record.get("template_unchanged") is True, "A real death changed the registered item template")
    expected_cases = {"matching": 0 if empty else 3}
    if suite in ("baseline", "restart"):
        expected_cases.update(wrong_entity=0, wrong_name=0, missing_tag=0)
    cases = record.get("cases")
    require(isinstance(cases, list) and len(cases) == len(expected_cases)
            and all(isinstance(case, dict) for case in cases)
            and {case.get("case") for case in cases} == set(expected_cases),
            "Missing, duplicate or unexpected native death cases")
    for case in cases:
        require(type(case.get("death_events")) is int and case["death_events"] == 1,
                "Each actual entity must emit exactly one observed death event")
        drops = case.get("slimefun_drops")
        require(isinstance(drops, dict)
                and all(isinstance(key, str) and key and type(amount) is int and amount > 0
                        for key, amount in drops.items()), "Malformed actual Slimefun drop amounts")
        require(drops.get("MAGIC_LUMP_1", 0) == expected_cases[case["case"]],
                "Actual death drop identity/amount differs from the deterministic expectation")


def verify_scenarios(receipt):
    boot = object_value(receipt.get("boot"), "Boot scenarios")
    restart = object_value(receipt.get("restart"), "Restart scenarios")
    require(set(boot) == set(BOOT_SUITES) and set(restart) == {"restart"},
            "All five real death/reload scenarios and the real restart scenario are required")
    worlds, nonces, entities = set(), set(), set()
    for suite, value in (*[(name, boot[name]) for name in BOOT_SUITES], ("restart", restart["restart"])):
        record = object_value(value, "Native scenario " + suite)
        require(type(record.get("schema")) is int and record["schema"] == 1,
                "Unsupported native scenario schema")
        nonce = digest(record.get("nonce"), "Native scenario nonce", 32)
        require(nonce not in nonces, "A stale native scenario nonce was reused")
        nonces.add(nonce)
        require(not any(key in record for key in ("error", "skipped", "skip_reason")),
                "A native scenario contains skipped or failed execution")
        policy = suite != "restart"
        verify_schema_one_scenario(record, suite, policy)
        verify_diagnostics(record, suite, policy)
        worlds.add(uuid.UUID(record["world_uuid"]))
        for case in record["cases"]:
            entity = uuid.UUID(case["entity_uuid"])
            require(entity not in entities, "An entity observation was reused across native scenarios")
            entities.add(entity)
    require(len(worlds) == 1, "The actual world identity changed during reload or restart")
    require(len(entities) == 12, "Twelve distinct real entity deaths are required")


def verify(root, addon):
    """Return preserved evidence or raise on missing, stale, failed or partial proof."""
    root = Path(root)
    addon = object_value(addon, "MobDrops manifest row")
    require(addon.get("slug") == "mobdrops" and addon.get("repository") == "wickidcow/SF_MobDrops",
            "Evidence belongs only to the reviewed MobDrops module")
    require(addon.get("status") == "integrated-compile-verified", "MobDrops is not marked integrated")
    pins = {name: digest(read_bytes(root, Path("upstream") / (name + ".sha")).decode().strip(),
                         "Current " + name + " source pin", 40) for name in PINS}
    require(addon.get("integrated_source_sha") == pins["mobdrops"],
            "The integrated MobDrops source differs from the current reviewed pin")
    if "native_registration_evidence" in addon:
        require(addon["native_registration_evidence"] == PROOF_PATH.as_posix(),
                "MobDrops manifest points at a different native evidence file")
    proof = read_json(root, PROOF_PATH)
    require(type(proof.get("schema_version")) is int and proof["schema_version"] == 1
            and proof.get("module") == "mobdrops", "Unsupported MobDrops evidence wrapper")
    require(proof.get("source_sha") == pins["mobdrops"] and proof.get("source_pins") == pins,
            "Native evidence source/core/IE2/Networks pins differ from the reviewed implementation")
    receipt = object_value(proof.get("receipt"), "Native receipt")
    require(type(receipt.get("schema")) is int and receipt["schema"] == 1, "Unsupported native receipt schema")
    require(receipt.get("state") == PASSED and receipt.get("runtime_qualified") is False,
            "Actual passing Paper death/reload/policy/restart evidence is required; full qualification stays false")
    require(not any(key in receipt for key in ("error", "skipped", "skip_reason", "probe_compile_status")),
            "Skipped, failed or compiler-only receipts cannot prove native integration")
    revision = digest(receipt.get("revision"), "Tested Unified revision", 40)
    for field in ("unified_sha256", "harness_sha256", "server_helper_sha256", "config_sha256"):
        digest(receipt.get(field), "Native receipt " + field)
    require(receipt["config_sha256"] == CONFIG_SHA256,
            "Historical configuration bytes differ from the observed schema-1 canary")
    require(isinstance(receipt.get("java_version"), str)
            and re.search(r'(?m)^(?:openjdk|java) version "25(?:[.\"+-])', receipt["java_version"]),
            "The actual native server must have run on Java 25")
    limitations = receipt.get("not_tested")
    require(isinstance(limitations, list) and all(isinstance(value, str) for value in limitations)
            and LIMITATIONS.issubset(limitations), "Native receipt lost its gameplay/platform qualification limits")
    server_lock = read_json(root, SERVER_LOCK)
    require((server_lock.get("platform"), server_lock.get("minecraft"), server_lock.get("java"))
            == ("paper", "26.3", 25), "Native evidence requires Paper 26.3 / Java 25")
    require_identity(receipt.get("server"), server_lock,
                     ("platform", "minecraft", "build", "java", "name", "sha256", "size", "source_commit"),
                     "Native Paper server")
    digest(server_lock.get("sha256"), "Native Paper lock")
    digest(server_lock.get("source_commit"), "Native Paper source revision", 40)
    helper, compile_inputs = verify_probe(receipt, read_json(root, API_LOCK))

    inventory = object_value(proof.get("tested_inputs"), "Preserved tested-input inventory")
    require(type(inventory.get("schema_version")) is int and inventory["schema_version"] == 1,
            "Unsupported tested-input inventory schema")
    require(inventory.get("revision") == revision
            and inventory.get("receipt_canonical_sha256") == canonical_sha256(receipt),
            "The native receipt or tested revision differs from its preserved inventory")
    require(inventory.get("source_pins") == pins,
            "Implementation source pins differ from the preserved tested-revision inventory")
    expected_sources = {SOURCE_PATHS[field]: receipt[field]
                        for field in ("harness_sha256", "server_helper_sha256")}
    expected_sources.update({SOURCE_PATHS[field]: helper[field]
                             for field in ("source_sha256", "descriptor_sha256")})
    require(inventory.get("source_files") == expected_sources,
            "Historical harness/helper source hashes differ from the tested-input inventory")
    require(inventory.get("artifacts") == {
        "SlimefunUnified.jar": receipt["unified_sha256"],
        "TestOnly-MobDropsNativeProbe.jar": helper["jar_sha256"],
        server_lock["name"]: server_lock["sha256"],
    }, "Tested Unified/helper/server artifact hashes differ from the preserved inventory")
    require(compiler_inventory(inventory.get("probe_compile_inputs")) == compile_inputs,
            "Historical probe compiler inputs differ from their preserved inventory")
    require(inventory.get("native_outputs") == NATIVE_OUTPUTS,
            "Historical config or before/after policy bytes differ from the native output inventory")
    verify_scenarios(receipt)
    return proof


def validate(root, addon):
    """Manifest-checker interface: an empty error list only for complete proof."""
    try:
        verify(root, addon)
    except (OSError, ValueError, TypeError, KeyError, AttributeError) as failure:
        return ["MobDrops: native registration evidence required: " + str(failure)]
    return []


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    args = parser.parse_args()
    try:
        manifest = read_json(args.root, Path("integration/addons.json"))
        rows = [row for row in manifest["addons"] if row.get("slug") == "mobdrops"]
        require(len(rows) == 1, "Exactly one MobDrops manifest row is required")
        errors = validate(args.root, rows[0])
    except (OSError, ValueError, TypeError, KeyError, AttributeError) as failure:
        errors = ["MobDrops: native registration evidence required: " + str(failure)]
    if errors:
        for error in errors:
            print(error)
        return 1
    print("MobDrops native registration evidence passed; full runtime qualification remains false")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
