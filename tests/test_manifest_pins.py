import json
import shutil
import tempfile
import unittest
from pathlib import Path
from scripts.check_manifest_pins import validate

ROOT = Path(__file__).resolve().parents[1]


class ManifestPinsTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        (self.root / "integration").mkdir()
        (self.root / "upstream").mkdir()
        shutil.copy(ROOT / "integration/addons.json", self.root / "integration/addons.json")
        for name in ("legacy-core.sha", "extraheads.sha", "souljars.sha", "slimytreetaps.sha", "mobdrops.sha", "infinityexpansion2.sha", "networksexp.sha"):
            shutil.copy(ROOT / "upstream" / name, self.root / "upstream" / name)
        (self.root / "licenses/networksexp").mkdir(parents=True)
        shutil.copy(ROOT / "licenses/networksexp/sources.json", self.root / "licenses/networksexp/sources.json")
        (self.root / "licenses/mobdrops").mkdir(parents=True)
        shutil.copy(ROOT / "licenses/mobdrops/sources.json", self.root / "licenses/mobdrops/sources.json")
        shutil.copytree(ROOT / "docs/checkpoints/mobdrops-20261202", self.root / "docs/checkpoints/mobdrops-20261202")
        evidence = ROOT / "integration/evidence"
        if evidence.is_dir():
            shutil.copytree(evidence, self.root / "integration/evidence")

    def tearDown(self):
        self.temp.cleanup()

    def mutate(self, fn):
        path = self.root / "integration/addons.json"
        data = json.loads(path.read_text())
        fn(data)
        path.write_text(json.dumps(data))

    def test_baseline_passes(self):
        self.assertEqual(validate(self.root), [])

    def test_loaded_modules_cannot_be_disabled_by_policy(self):
        self.mutate(lambda d: d["scope"].update(bundled_loaded_and_functional=False))
        self.assertTrue(any("bundled_loaded_and_functional" in e for e in validate(self.root)))

    def test_player_access_policy_cannot_become_module_unloading(self):
        self.mutate(lambda d: d["scope"].update(player_access_controls_only=False))
        self.assertTrue(any("player_access_controls_only" in e for e in validate(self.root)))

    def test_stable_release_cannot_skip_runtime_validation(self):
        self.mutate(lambda d: d["scope"].update(stable_release_without_runtime_tests=True))
        self.assertTrue(any("stable releases require" in e for e in validate(self.root)))

    def test_owner_exclusion_cannot_be_integrated(self):
        self.mutate(lambda d: next(a for a in d["addons"] if a["slug"] == "magicexpansion").update(
            status="integrated-compile-verified", integrated_source_sha="a" * 40))
        self.assertTrue(validate(self.root))

    def test_duplicate_repository_rejected(self):
        self.mutate(lambda d: d["addons"][1].update(repository=d["addons"][0]["repository"]))
        self.assertTrue(any("duplicate" in e for e in validate(self.root)))

    def test_duplicate_slug_rejected(self):
        self.mutate(lambda d: d["addons"][1].update(slug=d["addons"][0]["slug"]))
        self.assertTrue(any("duplicate addon slugs" in e for e in validate(self.root)))

    def test_unknown_status_rejected(self):
        self.mutate(lambda d: d["addons"][1].update(status="integrated-untested", integrated_source_sha="a" * 40))
        self.assertTrue(any("unknown integration status" in e for e in validate(self.root)))

    def test_unassembled_module_cannot_claim_integration(self):
        self.mutate(lambda d: next(a for a in d["addons"] if a["slug"] == "mobdrops").update(
            status="integrated-compile-verified", integrated_source_sha="a" * 40))
        self.assertTrue(any("absent from pinned assembly" in e for e in validate(self.root)))

    def test_source_pin_mismatch_rejected(self):
        (self.root / "upstream/extraheads.sha").write_text("b" * 40)
        self.assertTrue(any("disagree" in e for e in validate(self.root)))

    def test_ie2_cannot_claim_integration_without_native_receipt(self):
        pin = (self.root / "upstream/infinityexpansion2.sha").read_text().strip()
        self.mutate(lambda d: next(a for a in d["addons"] if a["slug"] == "infinityexpansion2").update(
            status="integrated-compile-verified", integrated_source_sha=pin))
        (self.root / "integration/evidence/ie2-paper-26.3-bootstrap.json").unlink(missing_ok=True)
        self.assertTrue(any("native registration evidence required" in e for e in validate(self.root)))

    def test_ie2_receipt_rejects_registration_loss_or_duplicate_recipes(self):
        path = self.root / "integration/evidence/ie2-paper-26.3-bootstrap.json"
        original = json.loads(path.read_text())
        for field, value in (("registered", 1), ("mob-card-duplicates", 1), ("guide-visible", "true")):
            with self.subTest(field=field):
                proof = json.loads(json.dumps(original))
                proof["receipt"]["restart"][field] = value
                path.write_text(json.dumps(proof))
                self.assertTrue(any("native registration evidence required" in e for e in validate(self.root)))

    def test_slimytreetaps_source_pin_mismatch_rejected(self):
        (self.root / "upstream/slimytreetaps.sha").write_text("a" * 40)
        self.assertTrue(any("SlimyTreeTaps" in e and "disagree" in e for e in validate(self.root)))

    def test_staged_mobdrops_pin_mismatch_rejected(self):
        (self.root / "upstream/mobdrops.sha").write_text("a" * 40)
        self.assertTrue(any("MobDrops: staged source pin disagrees" in e for e in validate(self.root)))

    def test_missing_staged_mobdrops_pin_rejected(self):
        (self.root / "upstream/mobdrops.sha").unlink()
        self.assertTrue(any("MobDrops: missing historical entry" in e for e in validate(self.root)))

    def test_mobdrops_compiler_receipt_is_bound_to_original_source_receipt(self):
        path = self.root / "docs/checkpoints/mobdrops-20261202/source-receipt.json"
        path.write_text(path.read_text() + "\n")
        self.assertTrue(any("MobDrops: invalid compiled-source milestone" in e for e in validate(self.root)))

    def test_mobdrops_compile_evidence_cannot_claim_native_or_artifact_success(self):
        path = self.root / "integration/addons.json"
        original = path.read_text()
        for field, value in (("native_registration", True), ("artifact_built", True),
                             ("compile_receipt_sha256", "f" * 64)):
            with self.subTest(field=field):
                path.write_text(original)
                self.mutate(lambda d: next(a for a in d["addons"] if a["slug"] == "mobdrops")
                            ["experimental_compile_evidence"].update({field: value}))
                self.assertTrue(any("MobDrops: invalid compiled-source milestone" in e for e in validate(self.root)))

    def test_networks_compile_pin_mismatch_rejected(self):
        (self.root / "upstream/networksexp.sha").write_text("a" * 40)
        self.assertTrue(any("Networks:" in e and "disagree" in e for e in validate(self.root)))

    def test_networks_compile_cannot_claim_integration(self):
        self.mutate(lambda d: next(a for a in d["addons"] if a["slug"] == "networksexp").update(
            status="integrated-compile-verified", integrated_source_sha="9757e25a9e7f63588c7d94813dd02323bf3054d9",
            experimental_stage="source-compile-verified-not-registered"))
        self.assertTrue(any("Networks:" in e and "pending" in e for e in validate(self.root)))

    def test_networks_source_review_mismatch_rejected(self):
        path = self.root / "licenses/networksexp/sources.json"
        review = json.loads(path.read_text())
        review["networks"]["commit"] = "b" * 40
        path.write_text(json.dumps(review))
        self.assertTrue(any("Networks:" in e and "disagree" in e for e in validate(self.root)))

    def networks_proof_fixture(self):
        # Synthetic receipt shape is used only inside this temporary test root.
        # It is never written as actual native evidence or an integration claim.
        original = json.loads((self.root / "integration/evidence/ie2-paper-26.3-bootstrap.json").read_text())
        source = (self.root / "upstream/networksexp.sha").read_text().strip()
        proof = {"source_sha": source,
                 "core_source_sha": (self.root / "upstream/legacy-core.sha").read_text().strip(),
                 "ie2_source_sha": (self.root / "upstream/infinityexpansion2.sha").read_text().strip(),
                 "receipt": {"revision": "a" * 40, "unified_sha256": "b" * 64,
                             "state": "BOOT_RESTART_REGISTRATION_PASSED", "runtime_qualified": False,
                             "server": {"platform": "paper", "minecraft": "26.3", "java": 25},
                             "policy_ids": {"networksexp": "networks", "infinityexpansion2": "infinityexpansion2"}}}
        for phase, flag in (("boot", "true"), ("restart", "false")):
            proof["receipt"][phase] = {
                "modules": {"infinityexpansion2": original["receipt"][phase], "networksexp": {
                    "registered": 300, "enabled": 300, "duplicate-ids": 0, "identity-mismatches": 0,
                    "sentinels": "4/4", "closed": "false", "bound": "true", "guide-visible": flag,
                    "player-crafting": flag, "ids-sha256": "c" * 64, "world-count": 3,
                    "world-ids-sha256": "d" * 64}},
                "database": {"path": "plugins/Networks/CargoStorageUnits.db", "quick_check": "ok",
                             "schema_sha256": "e" * 64, "table_rows": {"drawer": 0},
                             "database_sha256": "f" * 64, "config_path": "plugins/Networks/config.yml",
                             "config_sha256": "0" * 64}}
        relative = "integration/evidence/networks-paper-26.3-bootstrap.json"
        self.mutate(lambda d: next(a for a in d["addons"] if a["slug"] == "networksexp").update(
            status="integrated-compile-verified", integrated_source_sha=source,
            experimental_stage="integrated-experimental-paper-bootstrap-passed", native_registration_evidence=relative))
        path = self.root / relative
        path.write_text(json.dumps(proof))
        return path, proof

    def test_networks_native_evidence_is_required_for_promotion(self):
        path, _ = self.networks_proof_fixture()
        self.assertEqual(validate(self.root), [])
        path.unlink()
        self.assertTrue(any("Networks:" in e and "invalid" in e for e in validate(self.root)))

    def test_networks_promotion_rejects_wrong_source_platform_or_policy_identity(self):
        path, original = self.networks_proof_fixture()
        changes = (
            lambda p: p.update(source_sha="f" * 40),
            lambda p: p.update(core_source_sha="f" * 40),
            lambda p: p.update(ie2_source_sha="f" * 40),
            lambda p: p["receipt"].update(state="FAILED"),
            lambda p: p["receipt"].update(runtime_qualified=True),
            lambda p: p["receipt"]["server"].update(minecraft="1.21.11"),
            lambda p: p["receipt"]["policy_ids"].update(networksexp="networksexp"),
        )
        for index, change in enumerate(changes):
            with self.subTest(index=index):
                proof = json.loads(json.dumps(original))
                change(proof)
                path.write_text(json.dumps(proof))
                self.assertTrue(any("Networks:" in e for e in validate(self.root)))

    def test_networks_promotion_rejects_lost_worlds_items_or_companion_ie2(self):
        path, original = self.networks_proof_fixture()
        for module, key, value in (("networksexp", "registered", 299),
                                   ("networksexp", "world-count", 2),
                                   ("networksexp", "world-ids-sha256", "1" * 64),
                                   ("networksexp", "player-crafting", "true"),
                                   ("networksexp", "enabled", True),
                                   ("infinityexpansion2", "mob-card-recipes", 87),
                                   ("infinityexpansion2", "mob-card-duplicates", 1)):
            with self.subTest(module=module, field=key):
                proof = json.loads(json.dumps(original))
                proof["receipt"]["restart"]["modules"][module][key] = value
                path.write_text(json.dumps(proof))
                self.assertTrue(any("Networks:" in e for e in validate(self.root)))

    def test_networks_promotion_rejects_missing_or_changed_historical_database(self):
        path, original = self.networks_proof_fixture()
        for key, value in (("path", "plugins/Slimefun/CargoStorageUnits.db"), ("quick_check", "failed"),
                           ("schema_sha256", "1" * 64), ("table_rows", {}), ("table_rows", {"drawer": 1}),
                           ("config_path", "plugins/Networks/new.yml"), ("database_sha256", "missing")):
            with self.subTest(field=key, value=value):
                proof = json.loads(json.dumps(original))
                proof["receipt"]["restart"]["database"][key] = value
                path.write_text(json.dumps(proof))
                self.assertTrue(any("Networks:" in e for e in validate(self.root)))

    def test_missing_historical_entry_rejected(self):
        self.mutate(lambda d: d["addons"].pop())
        self.assertTrue(any("44" in e for e in validate(self.root)))


if __name__ == "__main__":
    unittest.main()
