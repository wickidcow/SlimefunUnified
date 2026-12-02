"""Native report-parser fixtures; these are not server/gameplay evidence."""
import copy
import contextlib
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
import uuid
import zipfile
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import native_mobdrops_smoke as probe


class NativeMobDropsReceiptTest(unittest.TestCase):
    def sample(self, suite="baseline", policy=True):
        cases = ["matching", "wrong_entity", "wrong_name", "missing_tag"] if suite in ("baseline", "restart") else ["matching"]
        return {
            "schema": 1, "nonce": "a" * 32, "suite": suite, "ok": True,
            "server_name": "Paper", "minecraft_version": "26.3", "server_version": "26.3-273-f9a9898",
            "listeners": 2, "command_labels": 4, "bound": True,
            "guide_visible": policy, "player_crafting": policy,
            "rule_count": 0 if suite == "empty" else 1,
            "rules_sha256": probe.expected_rules_digest(suite == "empty"),
            "world_uuid": "69c18a13-a624-4c08-a412-123456789abc", "template_unchanged": True,
            "cases": [{"case": name, "entity_uuid": str(uuid.uuid4()), "death_events": 1,
                       "slimefun_drops": {probe.ITEM_ID: probe.AMOUNT} if name == "matching" and suite != "empty" else {}}
                      for name in cases],
        }

    def parse(self, record, suite=None, policy=None):
        return probe.parse_probe_response(
            "[Server thread/INFO]: " + probe.PREFIX + json.dumps(record), "a" * 32,
            record["suite"] if suite is None else suite,
            record["guide_visible"] if policy is None else policy)

    def test_valid_scenarios_and_both_policies_off(self):
        for suite in ("baseline", "retained", "empty", "legacy", "restored", "restart"):
            with self.subTest(suite=suite):
                record = self.sample(suite, policy=suite != "restart")
                self.assertIs(self.parse(record)["ok"], True)

    def test_stale_nonce_and_duplicate_responses_fail(self):
        record = self.sample()
        text = probe.PREFIX + json.dumps(record)
        with self.assertRaisesRegex(ValueError, "exactly one fresh"):
            probe.parse_probe_response(text, "b" * 32, "baseline", True)
        with self.assertRaisesRegex(ValueError, "exactly one fresh"):
            probe.parse_probe_response(text + "\n" + text, "a" * 32, "baseline", True)

    def test_running_server_identity_is_required_without_update_lookup(self):
        for field, value in (("server_name", "Unknown"), ("minecraft_version", "1.21.11"),
                             ("server_version", None), ("server_version", "unknown")):
            with self.subTest(field=field):
                record = self.sample()
                record[field] = value
                with self.assertRaisesRegex(ValueError, "running server identity"):
                    self.parse(record)
        self.assertNotIn("version", probe.HEALTH_COMMANDS)

    def test_incomplete_registration_or_wrong_flags_fail(self):
        for field, value in (("listeners", 1), ("listeners", 3), ("command_labels", 3),
                             ("bound", False), ("guide_visible", False), ("player_crafting", False),
                             ("ok", False), ("template_unchanged", False), ("schema", 2),
                             ("listeners", 2.0), ("rule_count", True)):
            with self.subTest(field=field, value=value):
                record = self.sample()
                record[field] = value
                with self.assertRaises(ValueError):
                    self.parse(record, policy=True)

    def test_changed_snapshot_or_empty_fallback_fails(self):
        for field, value in (("rule_count", 2), ("rules_sha256", "0" * 64)):
            record = self.sample()
            record[field] = value
            with self.assertRaises(ValueError):
                self.parse(record)
        empty = self.sample("empty")
        empty["rule_count"] = 1
        empty["rules_sha256"] = probe.expected_rules_digest(False)
        with self.assertRaises(ValueError):
            self.parse(empty)

    def test_missing_duplicate_or_unobserved_entity_cases_fail(self):
        record = self.sample()
        for changed in (record["cases"][:-1], record["cases"] + [record["cases"][0]],
                        [record["cases"][0]] * len(record["cases"])):
            invalid = copy.deepcopy(record)
            invalid["cases"] = changed
            with self.assertRaises(ValueError):
                self.parse(invalid)
        for events in (0, 2):
            invalid = copy.deepcopy(record)
            invalid["cases"][0]["death_events"] = events
            with self.assertRaises(ValueError):
                self.parse(invalid)
        invalid = copy.deepcopy(record)
        invalid["cases"][1]["entity_uuid"] = invalid["cases"][0]["entity_uuid"]
        with self.assertRaises(ValueError):
            self.parse(invalid)

    def test_unknown_suite_and_boolean_event_count_fail(self):
        with self.assertRaises(ValueError):
            self.parse(self.sample(), suite="unknown")
        record = self.sample()
        record["cases"][0]["death_events"] = True
        with self.assertRaises(ValueError):
            self.parse(record)

    def test_wrong_drop_amount_identity_or_filter_match_fails(self):
        for case_index, drops in ((0, {}), (0, {probe.ITEM_ID: 6}),
                                  (0, {"ANOTHER_ID": 3}), (1, {probe.ITEM_ID: 3}),
                                  (0, {probe.ITEM_ID: True}), (0, {probe.ITEM_ID: -1})):
            with self.subTest(case=case_index, drops=drops):
                invalid = self.sample()
                invalid["cases"][case_index]["slimefun_drops"] = drops
                with self.assertRaises(ValueError):
                    self.parse(invalid)

    def test_world_and_entity_identifiers_must_be_real_uuid_shapes(self):
        record = self.sample()
        record["world_uuid"] = "not-a-world"
        with self.assertRaises(ValueError):
            self.parse(record)
        record = self.sample()
        record["cases"][0]["entity_uuid"] = "not-an-entity"
        with self.assertRaises(ValueError):
            self.parse(record)

    def test_policy_fixture_changes_only_mobdrops_flags(self):
        enabled, disabled = probe.policy_bytes(True), probe.policy_bytes(False)
        self.assertIn(b"slimefun:\n    guide-visible: true\n    player-crafting: true", disabled)
        self.assertEqual(disabled.count(b"false"), 2)
        self.assertEqual(enabled.replace(b"  mobdrops:\n    guide-visible: true\n    player-crafting: true",
                                         b"  mobdrops:\n    guide-visible: false\n    player-crafting: false"), disabled)


class NativeArtifactBoundaryTest(unittest.TestCase):
    def jar(self, directory, extra=None):
        path = Path(directory) / "unified.jar"
        contents = {
            "plugin.yml": b"name: Slimefun\napi-version: '26.3'\n",
            "dev/walshy/sfmobdrops/SfMobDrops.class": b"fixture",
            "dev/walshy/sfmobdrops/drops/MobDrop.class": b"fixture",
            "unified/addons/mobdrops/config.yml": probe.CONFIG,
            "unified/addons/mobdrops/source.sha": b"8943594f006a443ce8a77113f76709c871d03697\n",
            "unified/addons/mobdrops/COPYING-MIT": b"fixture license",
        }
        contents.update(extra or {})
        with zipfile.ZipFile(path, "w") as archive:
            for name, data in contents.items():
                archive.writestr(name, data)
        return path

    def test_helper_jar_and_classes_are_never_accepted_inside_unified(self):
        with tempfile.TemporaryDirectory() as temporary:
            probe.verify_unified_artifact(self.jar(temporary))
            for extra in ({probe.ENTRY: b"test helper"}, {"nested/helper.jar": b"jar"},
                          {"src/Magic_Expansion/Implementation.class": b"excluded"}):
                with self.subTest(extra=extra), self.assertRaises(ValueError):
                    probe.verify_unified_artifact(self.jar(temporary, extra))

    def test_compile_only_mode_never_starts_a_server_or_claims_native_pass(self):
        with tempfile.TemporaryDirectory() as temporary:
            evidence = Path(temporary) / "evidence"
            argv = ["native_mobdrops_smoke.py", "--compile-only", "--paper-api", "provided-api.jar",
                    "--evidence", str(evidence)]
            with patch.object(sys, "argv", argv), patch.object(probe, "Server") as server, \
                 patch.object(probe, "build_probe", return_value=(Path("probe.jar"), {"native_execution": "NOT_RUN"})), \
                 patch.object(probe.subprocess, "run") as java:
                java.return_value.stderr = 'openjdk version "25.0.5"'
                with contextlib.redirect_stdout(io.StringIO()):
                    probe.main()
                server.assert_not_called()
            receipt = json.loads((evidence / "receipt.json").read_bytes())
            self.assertEqual(receipt["state"], "NOT_RUN")
            self.assertEqual(receipt["probe_compile_status"], "PASSED")
            self.assertIs(receipt["runtime_qualified"], False)
            self.assertIsNone(receipt["boot"])

    def test_old_target_and_different_source_pin_are_rejected(self):
        with tempfile.TemporaryDirectory() as temporary:
            for extra in ({"plugin.yml": b"api-version: '1.21'\n"},
                          {"unified/addons/mobdrops/source.sha": b"0" * 40}):
                with self.subTest(extra=extra), self.assertRaises(ValueError):
                    probe.verify_unified_artifact(self.jar(temporary, extra))


if __name__ == "__main__":
    unittest.main()
