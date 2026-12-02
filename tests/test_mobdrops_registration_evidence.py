"""Temporary validator fixtures only; no fixture is native/gameplay evidence."""
import copy
import hashlib
import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
import uuid
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import mobdrops_registration_evidence as gate
import native_mobdrops_smoke as native


class MobDropsRegistrationEvidenceTest(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        for relative in (*[Path("upstream") / (name + ".sha") for name in gate.PINS],
                         gate.SERVER_LOCK, gate.API_LOCK):
            target = self.root / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / relative, target)
        self.pins = {name: (self.root / "upstream" / (name + ".sha")).read_text().strip()
                     for name in gate.PINS}
        self.addon = {
            "slug": "mobdrops", "repository": "wickidcow/SF_MobDrops",
            "status": "integrated-compile-verified", "integrated_source_sha": self.pins["mobdrops"],
            "runtime_validation": "pending", "native_registration_evidence": gate.PROOF_PATH.as_posix(),
        }
        self.world = str(uuid.uuid4())
        helper = json.loads((ROOT / "test-probes/mobdrops/probe-build-receipt.json").read_bytes())
        receipt = {
            "schema": 1, "revision": hashlib.sha1(b"temporary validator fixture revision").hexdigest(),
            "state": gate.PASSED, "runtime_qualified": False,
            "harness_sha256": self.hash(b"historical harness fixture; never a native claim"),
            "server_helper_sha256": self.hash(b"historical server helper fixture"),
            "not_tested": sorted(gate.LIMITATIONS),
            "boot": {suite: self.scenario(suite) for suite in gate.BOOT_SUITES},
            "restart": {"restart": self.scenario("restart")},
            "java_version": 'openjdk version "25.0.5.1" 2026-10-20', "test_only_probe": helper,
            "unified_sha256": self.hash(b"temporary JAR digest fixture, not an actual artifact"),
            "server": json.loads((ROOT / gate.SERVER_LOCK).read_bytes()),
            "config_sha256": self.hash(native.CONFIG),
            "isolated_directory": "/temporary-validator-fixture/never-launched",
        }
        self.proof = {
            "schema_version": 1, "module": "mobdrops", "source_sha": self.pins["mobdrops"],
            "source_pins": copy.deepcopy(self.pins), "receipt": receipt,
            "tested_inputs": {
                "schema_version": 1, "revision": receipt["revision"], "source_pins": copy.deepcopy(self.pins),
                "receipt_canonical_sha256": gate.canonical_sha256(receipt),
                "source_files": {
                    gate.SOURCE_PATHS["harness_sha256"]: receipt["harness_sha256"],
                    gate.SOURCE_PATHS["server_helper_sha256"]: receipt["server_helper_sha256"],
                    gate.SOURCE_PATHS["source_sha256"]: helper["source_sha256"],
                    gate.SOURCE_PATHS["descriptor_sha256"]: helper["descriptor_sha256"],
                },
                "artifacts": {
                    "SlimefunUnified.jar": receipt["unified_sha256"],
                    "TestOnly-MobDropsNativeProbe.jar": helper["jar_sha256"],
                    receipt["server"]["name"]: receipt["server"]["sha256"],
                },
                "probe_compile_inputs": copy.deepcopy(helper["compile_inputs"]),
                "native_outputs": {
                    "historical-config.yml": self.hash(native.CONFIG),
                    "policy-before.yml": self.hash(native.policy_bytes(True)),
                    "policy-after.yml": self.hash(native.policy_bytes(False)),
                },
            },
        }
        self.path = self.root / gate.PROOF_PATH
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.write()

    @staticmethod
    def hash(data):
        return hashlib.sha256(data).hexdigest()

    def scenario(self, suite):
        policy = suite != "restart"
        empty = suite == "empty"
        names = ["matching", "wrong_entity", "wrong_name", "missing_tag"] if suite in ("baseline", "restart") else ["matching"]
        return {
            "schema": 1, "nonce": uuid.uuid4().hex, "suite": suite, "ok": True,
            "listeners": 2, "command_labels": 4, "bound": True,
            "guide_visible": policy, "player_crafting": policy,
            "rule_count": 0 if empty else 1, "rules_sha256": native.expected_rules_digest(empty),
            "diagnostics": (
                "Unified MobDrops registry: listeners=2/2; command-labels=4/4; "
                f"rules={0 if empty else 1}; closed=false; bound=true; "
                f"guide-visible={str(policy).lower()}; player-crafting={str(policy).lower()}"
            ),
            "world_uuid": self.world, "template_unchanged": True,
            "cases": [{"case": name, "entity_uuid": str(uuid.uuid4()), "death_events": 1,
                       "slimefun_drops": {native.ITEM_ID: native.AMOUNT} if name == "matching" and not empty else {}}
                      for name in names],
        }

    def write(self, proof=None, reseal=False):
        proof = self.proof if proof is None else proof
        if reseal:
            proof["tested_inputs"]["receipt_canonical_sha256"] = gate.canonical_sha256(proof["receipt"])
        self.path.write_text(json.dumps(proof, indent=2) + "\n")

    def fails(self, proof=None, reseal=True, contains=None):
        self.write(proof, reseal=reseal)
        errors = gate.validate(self.root, self.addon)
        self.assertEqual(len(errors), 1, errors)
        if contains:
            self.assertIn(contains, errors[0])

    def test_complete_schema_one_proof_passes_without_gameplay_qualification(self):
        self.assertEqual(gate.validate(self.root, self.addon), [])
        verified = gate.verify(self.root, self.addon)
        self.assertIs(verified["receipt"]["runtime_qualified"], False)
        self.assertIs(verified["receipt"]["restart"]["restart"]["bound"], True)
        self.assertEqual(sum(len(value["cases"]) for value in verified["receipt"]["boot"].values())
                         + len(verified["receipt"]["restart"]["restart"]["cases"]), 12)

    def test_historical_receipt_does_not_require_current_harness_or_probe_bytes(self):
        # A historical run may precede later validation improvements. Its inputs
        # remain in its own immutable inventory; current candidate CI runs anew.
        for relative in gate.SOURCE_PATHS.values():
            path = self.root / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(b"a newer independently tested harness or observer revision\n")
        self.assertEqual(gate.validate(self.root, self.addon), [])
        self.assertEqual(gate.verify(self.root, self.addon)["receipt"]["revision"], self.proof["receipt"]["revision"])
        with patch.object(native, "parse_probe_response", side_effect=AssertionError("new harness parser")), \
             patch.object(native, "expected_rules_digest", return_value="future-scenario-digest"):
            self.assertEqual(gate.validate(self.root, self.addon), [])

    def test_missing_receipt_is_not_integration(self):
        self.path.unlink()
        self.assertTrue(gate.validate(self.root, self.addon))

    def test_manifest_identity_source_and_status_must_match(self):
        for key, value in (("slug", "another-module"), ("repository", "another/source"),
                           ("status", "pending"), ("integrated_source_sha", "a" * 40),
                           ("native_registration_evidence", "some-other-proof.json")):
            with self.subTest(key=key):
                addon = dict(self.addon, **{key: value})
                self.assertTrue(gate.validate(self.root, addon))

    def test_wrong_or_stale_source_pin_for_each_implementation_fails(self):
        for name in gate.PINS:
            with self.subTest(name=name):
                proof = copy.deepcopy(self.proof)
                proof["source_pins"][name] = "a" * 40
                self.fails(proof, contains="pins differ")
                self.write()
                pin = self.root / "upstream" / (name + ".sha")
                pin.write_text("b" * 40 + "\n")
                self.assertTrue(gate.validate(self.root, self.addon))
                pin.write_text(self.pins[name] + "\n")
        for key, value in (("source_sha", "c" * 40), ("source_pins", {}),
                           ("module", "other"), ("schema_version", True)):
            self.fails(dict(self.proof, **{key: value}))

    def test_failed_unrun_skipped_and_compiler_only_receipts_are_rejected(self):
        for state in ("NOT_RUN", "FAILED", "SKIPPED", "BOOT_PASSED", None):
            with self.subTest(state=state):
                proof = copy.deepcopy(self.proof)
                proof["receipt"]["state"] = state
                self.fails(proof)
        for key, value in (("error", "native death failed"), ("skipped", False),
                           ("skip_reason", "not available"), ("probe_compile_status", "PASSED")):
            proof = copy.deepcopy(self.proof)
            proof["receipt"][key] = value
            self.fails(proof)

    def test_full_runtime_claim_and_boolean_schemas_are_rejected(self):
        for value in (True, "false", 0, None):
            proof = copy.deepcopy(self.proof)
            proof["receipt"]["runtime_qualified"] = value
            self.fails(proof)
        for where in ("receipt", "tested_inputs"):
            proof = copy.deepcopy(self.proof)
            proof[where]["schema" if where == "receipt" else "schema_version"] = True
            self.fails(proof)
        proof = copy.deepcopy(self.proof)
        proof["receipt"]["not_tested"].remove("comprehensive anti-dupe")
        self.fails(proof)

    def test_invalid_revision_and_artifact_or_source_hashes_fail(self):
        for key in ("revision", "unified_sha256", "harness_sha256", "server_helper_sha256", "config_sha256"):
            for value in (None, True, "truncated", "A" * (40 if key == "revision" else 64)):
                with self.subTest(key=key, value=value):
                    proof = copy.deepcopy(self.proof)
                    proof["receipt"][key] = value
                    self.fails(proof)

    def test_exact_paper_and_java_target_is_required(self):
        for key, value in (("platform", "purpur"), ("minecraft", "1.21.11"), ("build", 272),
                           ("java", 21), ("sha256", "0" * 64), ("source_commit", "0" * 40),
                           ("size", True), ("name", "other.jar")):
            proof = copy.deepcopy(self.proof)
            proof["receipt"]["server"][key] = value
            self.fails(proof, contains="differs from the reviewed lock")
        for version in ('openjdk version "21.0.8"', 'openjdk version "250.0.1"',
                        'not Java; message contains version "25.0.1"', None):
            proof = copy.deepcopy(self.proof)
            proof["receipt"]["java_version"] = version
            self.fails(proof, contains="Java 25")

    def test_java_options_banner_preserves_actual_anchored_version_observation(self):
        proof = copy.deepcopy(self.proof)
        proof["receipt"]["java_version"] = (
            'Picked up JAVA_TOOL_OPTIONS: -Xmx1536m\n'
            'openjdk version "25.0.5.1" 2026-11-17 LTS\n'
            'OpenJDK Runtime Environment Temurin-25.0.5.1+2'
        )
        self.write(proof, reseal=True)
        self.assertEqual(gate.validate(self.root, self.addon), [])
        for version in (
            'Picked up JAVA_TOOL_OPTIONS: -Dnote=openjdk version "25.0.5"\n'
            'openjdk version "21.0.8"',
            'Picked up JAVA_TOOL_OPTIONS: -Xmx1536m\nopenjdk version "250.0.1"',
        ):
            proof["receipt"]["java_version"] = version
            self.fails(proof, contains="Java 25")

    def test_helper_must_be_separate_provided_api_compile(self):
        changes = (("schema", True), ("test_only", False),
                   ("packaged_implementation_dependencies", ["standalone-addon.jar"]),
                   ("native_execution", "FAILED"), ("compiler", "javac 21.0.8"),
                   ("source_sha256", "bad"), ("descriptor_sha256", None), ("jar_sha256", "bad"))
        for key, value in changes:
            proof = copy.deepcopy(self.proof)
            proof["receipt"]["test_only_probe"][key] = value
            self.fails(proof)
        proof = copy.deepcopy(self.proof)
        proof["receipt"]["test_only_probe"]["paper_api"]["version"] = "1.21.11-R0.1-SNAPSHOT"
        self.fails(proof)

    def test_missing_changed_or_duplicate_compiler_inputs_fail(self):
        for mutation in ("missing_api", "changed_api", "duplicate", "traversal", "invalid_hash"):
            proof = copy.deepcopy(self.proof)
            inputs = proof["receipt"]["test_only_probe"]["compile_inputs"]
            if mutation == "missing_api":
                del inputs[0]
            elif mutation == "changed_api":
                inputs[0]["sha256"] = "0" * 64
            elif mutation == "duplicate":
                inputs.append(copy.deepcopy(inputs[0]))
            elif mutation == "traversal":
                inputs[1]["name"] = "../provided.jar"
            else:
                inputs[1]["sha256"] = "bad"
            self.fails(proof)
        proof = copy.deepcopy(self.proof)
        proof["tested_inputs"]["probe_compile_inputs"][1]["sha256"] = "0" * 64
        self.fails(proof, contains="compiler inputs differ")

    def test_provided_api_identity_is_its_reviewed_bytes_not_download_filename(self):
        proof = copy.deepcopy(self.proof)
        proof["receipt"]["test_only_probe"]["compile_inputs"][0]["name"] = "provided-paper-api.jar"
        proof["tested_inputs"]["probe_compile_inputs"][0]["name"] = "provided-paper-api.jar"
        self.write(proof, reseal=True)
        self.assertEqual(gate.validate(self.root, self.addon), [])

    def test_preserved_inventory_binds_receipt_revision_sources_and_artifacts(self):
        proof = copy.deepcopy(self.proof)
        proof["receipt"]["isolated_directory"] = "/relabeled-old-run"
        self.fails(proof, reseal=False, contains="preserved inventory")
        for key, value in (("revision", "a" * 40), ("receipt_canonical_sha256", "0" * 64),
                           ("source_pins", {}), ("source_files", {}), ("artifacts", {}), ("native_outputs", {})):
            proof = copy.deepcopy(self.proof)
            proof["tested_inputs"][key] = value
            self.fails(proof, reseal=False)
        for field in ("harness_sha256", "server_helper_sha256"):
            proof = copy.deepcopy(self.proof)
            proof["receipt"][field] = "a" * 64
            self.fails(proof, contains="Historical harness/helper")
        for field in ("source_sha256", "descriptor_sha256", "jar_sha256"):
            proof = copy.deepcopy(self.proof)
            proof["receipt"]["test_only_probe"][field] = "a" * 64
            self.fails(proof)

    def test_config_and_policy_file_bytes_must_survive_native_run(self):
        proof = copy.deepcopy(self.proof)
        proof["receipt"]["config_sha256"] = self.hash(b"rewritten historical file")
        self.fails(proof, contains="Historical configuration bytes")
        for name in gate.NATIVE_OUTPUTS:
            proof = copy.deepcopy(self.proof)
            proof["tested_inputs"]["native_outputs"][name] = "0" * 64
            self.fails(proof, contains="config or before/after policy")

    def test_every_real_reload_and_restart_case_is_required(self):
        for suite in gate.BOOT_SUITES:
            proof = copy.deepcopy(self.proof)
            del proof["receipt"]["boot"][suite]
            self.fails(proof, contains="All five real")
        for phase in ("boot", "restart"):
            proof = copy.deepcopy(self.proof)
            proof["receipt"][phase] = None
            self.fails(proof)
        proof = copy.deepcopy(self.proof)
        proof["receipt"]["restart"]["restart"]["cases"].pop()
        self.fails(proof, contains="native death cases")

    def test_real_binding_listeners_commands_and_independent_policy_flags_are_required(self):
        for phase, suite, flag in (("boot", "baseline", False), ("restart", "restart", True)):
            for key, value in (("guide_visible", flag), ("player_crafting", flag),
                               ("bound", False), ("listeners", 1), ("command_labels", 3),
                               ("listeners", True), ("schema", True), ("ok", False),
                               ("error", "actual event failure"), ("template_unchanged", False)):
                with self.subTest(phase=phase, key=key):
                    proof = copy.deepcopy(self.proof)
                    proof["receipt"][phase][suite][key] = value
                    self.fails(proof)

    def test_rule_identity_and_deterministic_amount_survive_invalid_empty_and_legacy_reloads(self):
        for suite in gate.BOOT_SUITES:
            for key, value in (("rule_count", 1 if suite == "empty" else 0),
                               ("rules_sha256", "0" * 64)):
                proof = copy.deepcopy(self.proof)
                proof["receipt"]["boot"][suite][key] = value
                self.fails(proof, contains="drop snapshot")
            proof = copy.deepcopy(self.proof)
            proof["receipt"]["boot"][suite]["cases"][0]["slimefun_drops"] = {native.ITEM_ID: 6}
            self.fails(proof, contains="death drop identity/amount")
        for drops in ({}, {"WRONG_ITEM_ID": 3}, {native.ITEM_ID: True}):
            proof = copy.deepcopy(self.proof)
            proof["receipt"]["restart"]["restart"]["cases"][0]["slimefun_drops"] = drops
            self.fails(proof)
        for case in (1, 2, 3):
            proof = copy.deepcopy(self.proof)
            proof["receipt"]["restart"]["restart"]["cases"][case]["slimefun_drops"] = {native.ITEM_ID: 3}
            self.fails(proof)

    def test_replayed_scenarios_entities_and_world_changes_fail(self):
        baseline = self.proof["receipt"]["boot"]["baseline"]
        for key, value in (("nonce", baseline["nonce"]), ("nonce", "not-a-nonce"),
                           ("world_uuid", str(uuid.uuid4())), ("world_uuid", "not-a-world")):
            proof = copy.deepcopy(self.proof)
            proof["receipt"]["restart"]["restart"][key] = value
            self.fails(proof)
        proof = copy.deepcopy(self.proof)
        proof["receipt"]["boot"]["retained"]["cases"][0]["entity_uuid"] = baseline["cases"][0]["entity_uuid"]
        self.fails(proof, contains="reused across native scenarios")
        for count in (0, 2, True):
            proof = copy.deepcopy(self.proof)
            proof["receipt"]["boot"]["baseline"]["cases"][0]["death_events"] = count
            self.fails(proof)

    def test_diagnostics_require_active_module_and_matching_flags(self):
        for old, new in (("closed=false", "closed=true"), ("bound=true", "bound=false"),
                         ("listeners=2/2", "listeners=1/2"), ("command-labels=4/4", "command-labels=3/4"),
                         ("rules=1", "rules=0"), ("guide-visible=true", "guide-visible=false"),
                         ("player-crafting=true", "player-crafting=false")):
            proof = copy.deepcopy(self.proof)
            baseline = proof["receipt"]["boot"]["baseline"]
            baseline["diagnostics"] = baseline["diagnostics"].replace(old, new)
            self.fails(proof, contains="lifecycle or policy diagnostics")
        proof = copy.deepcopy(self.proof)
        proof["receipt"]["boot"]["baseline"]["diagnostics"] += "; closed=false"
        self.fails(proof, contains="duplicated")

    def test_duplicate_keys_non_finite_values_and_symlinks_are_rejected(self):
        self.path.write_text('{"schema_version":1,"schema_version":1}')
        self.assertIn("Duplicate evidence JSON key", gate.validate(self.root, self.addon)[0])
        self.path.write_text('{"schema_version":NaN}')
        self.assertIn("Non-finite", gate.validate(self.root, self.addon)[0])
        self.write()
        elsewhere = self.root / "elsewhere.json"
        self.path.rename(elsewhere)
        self.path.symlink_to(elsewhere)
        self.assertIn("symlink", gate.validate(self.root, self.addon)[0])


if __name__ == "__main__":
    unittest.main()
