"""Purpur platform/provenance rejection tests; fixtures are not native evidence."""
import contextlib
import copy
import gzip
import hashlib
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch
import uuid
import zipfile

from scripts import native_ie2_purpur_smoke as probe


class PurpurBootstrapBoundaryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.lock = json.loads(probe.LOCK_PATH.read_text())
        self.nonce = "a" * 32
        self.world_name = "isolated_purpur_fixture"
        self.identity = {
            "schema": 1, "nonce": self.nonce, "server_name": "Purpur", "minecraft_version": "26.3",
            "server_version": "26.3-2661-HEAD@86a804a (MC: 26.3)", "bukkit_version": "26.3-R0.1-SNAPSHOT",
            "worlds": [{"name": name, "uuid": str(uuid.uuid4()), "environment": environment,
                        "folder": str(self.root / name)} for name, environment in (
                            (self.world_name, "NORMAL"), (self.world_name + "_nether", "NETHER"),
                            (self.world_name + "_the_end", "THE_END"))],
        }
        self.registry = json.loads(probe.BASELINE.read_text())["receipt"]["boot"]

    def parse(self, record=None, text=None):
        if text is None:
            text = "[INFO]: " + probe.PREFIX + json.dumps(record or self.identity)
        return probe.parse_identity(text, self.nonce, self.root, self.world_name)

    def census(self, value=None):
        return "Unified IE2 registry: " + "; ".join(f"{key}={entry}" for key, entry in (value or self.registry).items())

    def test_exact_purpur_lock_and_official_metadata(self):
        probe.validate_lock(self.lock)
        data = (probe.ROOT / "integration/native/purpur-26.3-2661.metadata.json").read_bytes()
        self.assertEqual(probe.validate_metadata(data, self.lock)["build"], "2661")

    def test_other_platform_older_runtime_java_build_checksum_or_url_rejected(self):
        for key, value in (("platform", "paper"), ("platform", "folia"), ("minecraft", "1.21.11"),
                           ("minecraft", "26.2"), ("java", 21), ("build", 2660), ("build", True),
                           ("url", "https://example.invalid/server.jar"), ("md5", "f" * 32),
                           ("sha256", "f" * 64), ("metadata_url", probe.METADATA_URL + "/latest")):
            with self.subTest(key=key, value=value), self.assertRaisesRegex(ValueError, "reviewed official"):
                probe.validate_lock(dict(self.lock, **{key: value}))

    def test_changed_or_unsuccessful_official_metadata_cannot_pass(self):
        original = (probe.ROOT / "integration/native/purpur-26.3-2661.metadata.json").read_bytes()
        for data in (original + b" ", original.replace(b'"SUCCESS"', b'"FAILURE"'),
                     original.replace(probe.SERVER_MD5.encode(), b"0" * 32)):
            with self.subTest(data=data[:50]), self.assertRaises(ValueError):
                probe.validate_metadata(data, self.lock)

    def test_changed_supplied_server_rejected_before_archive_loading(self):
        server = self.root / "server.jar"
        server.write_bytes(b"not an official Purpur binary")
        with self.assertRaisesRegex(ValueError, "size/SHA-256"):
            probe.validate_server(server, self.lock)

    def test_actual_brand_version_build_and_worlds_are_required(self):
        self.assertEqual(self.parse(), self.identity)
        for key, value in (("server_name", "Paper"), ("server_name", "Folia"),
                           ("minecraft_version", "26.2"), ("server_version", "26.3-2660-HEAD@86a804a"),
                           ("server_version", "git-Purpur-26610 (MC: 26.3)"), ("bukkit_version", "1.21-R0.1")):
            with self.subTest(key=key, value=value), self.assertRaisesRegex(ValueError, "exact locked Purpur"):
                self.parse(dict(self.identity, **{key: value}))

    def test_missing_duplicate_or_external_world_identity_rejected(self):
        mutations = (
            lambda x: x["worlds"].pop(),
            lambda x: x["worlds"][1].update(uuid=x["worlds"][0]["uuid"]),
            lambda x: x["worlds"][0].update(uuid=str(uuid.UUID(int=0))),
            lambda x: x["worlds"][0].update(folder=str(self.root.parent / "not-this-fixture")),
            lambda x: x["worlds"][0].update(name="foreign_world"),
        )
        for mutate in mutations:
            value = copy.deepcopy(self.identity)
            mutate(value)
            with self.subTest(value=value), self.assertRaises(ValueError):
                self.parse(value)

    def test_nonce_duplicates_and_duplicate_json_fields_cannot_pass(self):
        with self.assertRaisesRegex(ValueError, "fresh"):
            self.parse(dict(self.identity, nonce="b" * 32))
        reply = probe.PREFIX + json.dumps(self.identity)
        with self.assertRaisesRegex(ValueError, "fresh"):
            self.parse(text=reply + "\n" + reply)
        with self.assertRaisesRegex(ValueError, "Duplicate JSON"):
            self.parse(text=reply.replace('"schema": 1', '"schema": 1, "schema": 1'))

    def test_registry_matches_full_pinned_identity_and_exact_once_recipe_baseline(self):
        self.assertEqual(probe.registration(self.census(), True), self.registry)
        for key, value in (("registered", 247), ("enabled", 247), ("mob-card-recipes", 87),
                           ("ids-sha256", "a" * 64), ("mob-card-duplicates", 1), ("bound", "false")):
            changed = dict(self.registry, **{key: value})
            with self.subTest(key=key), self.assertRaises(ValueError):
                probe.registration(self.census(changed), True)
        with self.assertRaisesRegex(ValueError, "Duplicate IE2"):
            probe.registration(self.census() + "; registered=248", True)

    def test_both_independent_policy_flags_must_be_false_on_restart(self):
        changed = dict(self.registry, **{"guide-visible": "false", "player-crafting": "false"})
        self.assertEqual(probe.registration(self.census(changed), False), changed)
        for field in ("guide-visible", "player-crafting"):
            with self.subTest(field=field), self.assertRaises(ValueError):
                probe.registration(self.census(dict(changed, **{field: "true"})), False)

    def test_restart_requires_new_nonce_same_world_uuids_and_registry(self):
        before = {"identity": self.identity, "registry": self.registry}
        after = copy.deepcopy(before)
        after["identity"]["nonce"] = "b" * 32
        after["registry"].update({"guide-visible": "false", "player-crafting": "false"})
        probe.compare_observations(before, after, restart=True)
        after["identity"]["worlds"][0]["uuid"] = str(uuid.uuid4())
        with self.assertRaisesRegex(ValueError, "world UUID"):
            probe.compare_observations(before, after, restart=True)
        with self.assertRaisesRegex(ValueError, "stale"):
            probe.compare_observations(before, before)

    def test_failed_native_observation_always_reaches_stop(self):
        server = Mock()
        server.lines = []
        with patch.object(probe.ie2, "Server", return_value=server), \
                patch.object(probe, "observe", side_effect=TimeoutError("actual diagnostics did not arrive")):
            with self.assertRaises(TimeoutError):
                probe.run_phase(self.root, "unused", self.root, "boot", self.world_name, True)
        server.stop.assert_called_once_with()

    def test_error_log_cannot_become_pass_after_clean_observations(self):
        first = {"identity": self.identity, "registry": self.registry}
        second = copy.deepcopy(first)
        second["identity"]["nonce"] = "b" * 32
        for message in ("[ERROR]: actual runtime failure", "Networks database worker did not stop"):
            server = Mock()
            server.lines = [message, "Stopping server"]
            with self.subTest(message=message), patch.object(probe.ie2, "Server", return_value=server), \
                    patch.object(probe, "observe", side_effect=[(first, "initial"), (second, "final")]), \
                    patch.object(probe.time, "sleep"):
                with self.assertRaisesRegex(RuntimeError, "Strict Purpur"):
                    probe.run_phase(self.root, "unused", self.root, "boot", self.world_name, True)
                server.stop.assert_called_once_with()

    def test_invalid_candidate_is_recorded_as_failure_without_a_server(self):
        product = self.root / "product.jar"
        product.write_bytes(b"test-only checksum rejection fixture")
        evidence = self.root / "evidence"
        arguments = ["--jar", str(product), "--jar-sha256", "a" * 64, "--revision", "b" * 40,
                     "--evidence", str(evidence), "--accept-eula"]
        with patch.object(probe.ie2, "Server") as server, patch.object(probe, "fetch") as fetch, \
                contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(probe.main(arguments), 1)
        server.assert_not_called()
        fetch.assert_not_called()
        receipt = json.loads((evidence / "receipt.json").read_text())
        self.assertEqual(receipt["state"], "FAILED")
        self.assertIs(receipt["runtime_qualified"], False)
        with self.assertRaises(FileExistsError):
            probe.main(arguments)

    def test_product_descriptor_cannot_enable_folia_or_older_platform(self):
        for descriptor in ("api-version: '26.3'\nfolia-supported: true\n",
                           "api-version: '1.21'\nfolia-supported: false\n"):
            path = self.root / "descriptor-fixture.jar"
            with zipfile.ZipFile(path, "w") as archive:
                archive.writestr("plugin.yml", descriptor)
            with self.subTest(descriptor=descriptor), self.assertRaisesRegex(ValueError, "normal 26.3"):
                probe.validate_product(path)

    def test_import_and_cli_do_not_depend_on_current_directory(self):
        result = subprocess.run([sys.executable, str(Path(probe.__file__)), "--help"],
                                cwd=self.root, capture_output=True, text=True, timeout=10)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("--jar-sha256", result.stdout)

    def test_preserved_first_native_evidence_keeps_original_hashes_and_qualification_limits(self):
        evidence = probe.PROBE / "evidence/purpur-2661-main-55d5c517"
        provenance = json.loads((evidence / "provenance.json").read_text())
        for name, record in provenance["preserved_files"].items():
            with self.subTest(name=name):
                data = (evidence / name).read_bytes()
                self.assertEqual(hashlib.sha256(data).hexdigest(), record["sha256"])
                self.assertEqual(len(data), record["bytes"])
                if name.endswith(".gz"):
                    raw = gzip.decompress(data)
                    self.assertEqual(hashlib.sha256(raw).hexdigest(), record["uncompressed_sha256"])
                    self.assertEqual(len(raw), record["uncompressed_bytes"])
        receipt = json.loads((evidence / "receipt.json").read_text())
        self.assertEqual(receipt["revision"], provenance["product"]["revision"])
        self.assertEqual(receipt["unified_sha256"], provenance["product"]["unified_sha256"])
        self.assertEqual(receipt["harness_sha256"], provenance["executed_source_files"]["scripts/native_ie2_purpur_smoke.py"])
        self.assertEqual(receipt["state"], "PURPUR_BOOT_RESTART_REGISTRATION_PASSED")
        self.assertIs(receipt["runtime_qualified"], False)
        self.assertIs(provenance["native_execution"]["hosted_native_ci"], False)
        self.assertIs(provenance["native_execution"]["stable_release_ready"], False)
        probe.compare_observations(receipt["boot"]["final"], receipt["restart"]["first"], restart=True)
        for phase in ("boot", "restart"):
            self.assertEqual(receipt[phase]["exit_code"], 0)
            self.assertEqual(receipt[phase]["strict_errors"], [])

    def test_workflow_uses_same_run_product_and_preserves_bounded_failure_evidence(self):
        workflow = (probe.ROOT / ".github/workflows/unified-core-prototype.yml").read_text()
        job = workflow.split("\n  purpur-ie2-boot-restart:\n", 1)[1]
        self.assertIn("needs: prototype-core", job)
        self.assertIn("ref: ${{ github.sha }}", job)
        self.assertIn("name: SlimefunUnified-EXPERIMENTAL-NOT-PRODUCTION", job)
        self.assertIn("timeout-minutes: 30", job)
        self.assertIn("timeout --signal=INT --kill-after=100s 1000s", job)
        self.assertIn('--revision "${{ github.sha }}"', job)
        self.assertIn('--jar-sha256 "$product_sha256"', job)
        self.assertIn("scripts/native_ie2_purpur_smoke.py", job)
        self.assertIn("--accept-eula", job)
        self.assertIn("if: always()", job)
        self.assertIn("path: build/purpur-ie2-native-evidence", job)
        for forbidden in ("run-id:", "repository:", "continue-on-error:", "|| true", "--compile-only"):
            self.assertNotIn(forbidden, job)


if __name__ == "__main__":
    unittest.main()
