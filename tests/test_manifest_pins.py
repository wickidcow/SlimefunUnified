import copy
import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
import uuid
from pathlib import Path
from scripts import mobdrops_registration_evidence as mobdrops_gate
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
        shutil.copy(ROOT / "upstream/fastmachines.sha", self.root / "upstream/fastmachines.sha")
        shutil.copytree(ROOT / "licenses/fastmachines", self.root / "licenses/fastmachines")
        shutil.copytree(ROOT / "docs/checkpoints/fastmachines-source-compile-2026-12-02",
                        self.root / "docs/checkpoints/fastmachines-source-compile-2026-12-02")
        evidence = ROOT / "integration/evidence"
        if evidence.is_dir():
            shutil.copytree(evidence, self.root / "integration/evidence")
        for relative in (mobdrops_gate.SERVER_LOCK, mobdrops_gate.API_LOCK,
                         Path("test-probes/mobdrops/probe-build-receipt.json")):
            target = self.root / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / relative, target)

    def tearDown(self):
        self.temp.cleanup()

    def mutate(self, fn):
        path = self.root / "integration/addons.json"
        data = json.loads(path.read_text())
        fn(data)
        path.write_text(json.dumps(data))

    def mobdrops_row(self):
        manifest = json.loads((self.root / "integration/addons.json").read_text())
        return next(row for row in manifest["addons"] if row["slug"] == "mobdrops")

    def pending_mobdrops(self):
        # Keep these tests valid after the real manifest has been promoted too.
        row = self.mobdrops_row()
        milestone = row.get("source_compile_milestone", row["experimental_compile_evidence"])
        self.mutate(lambda data: next(a for a in data["addons"] if a["slug"] == "mobdrops").update(
            status="pending", integrated_source_sha=None,
            experimental_stage="source-compile-verified-not-registered",
            experimental_compile_evidence=milestone))

    def mobdrops_proof_fixture(self):
        # Synthetic evidence exists only in this disposable fixture. It must
        # never be committed or described as an observed native run.
        row = self.mobdrops_row()
        milestone = row.get("source_compile_milestone", row["experimental_compile_evidence"])
        pins = {name: (self.root / "upstream" / (name + ".sha")).read_text().strip()
                for name in mobdrops_gate.PINS}
        helper = json.loads((self.root / "test-probes/mobdrops/probe-build-receipt.json").read_text())
        server = json.loads((self.root / mobdrops_gate.SERVER_LOCK).read_text())
        world = str(uuid.uuid4())

        def scenario(suite):
            empty, policy = suite == "empty", suite != "restart"
            cases = ["matching", "wrong_entity", "wrong_name", "missing_tag"] if suite in (
                "baseline", "restart") else ["matching"]
            return {
                "schema": 1, "nonce": uuid.uuid4().hex, "suite": suite, "ok": True,
                "listeners": 2, "command_labels": 4, "bound": True,
                "guide_visible": policy, "player_crafting": policy,
                "rule_count": 0 if empty else 1,
                "rules_sha256": mobdrops_gate.EMPTY_RULES_SHA256 if empty else mobdrops_gate.RULES_SHA256,
                "diagnostics": (
                    "Unified MobDrops registry: listeners=2/2; command-labels=4/4; "
                    f"rules={0 if empty else 1}; closed=false; bound=true; "
                    f"guide-visible={str(policy).lower()}; player-crafting={str(policy).lower()}"
                ),
                "world_uuid": world, "template_unchanged": True,
                "cases": [{"case": name, "entity_uuid": str(uuid.uuid4()), "death_events": 1,
                           "slimefun_drops": {"MAGIC_LUMP_1": 3} if name == "matching" and not empty else {}}
                          for name in cases],
            }

        receipt = {
            "schema": 1, "revision": "a" * 40, "state": mobdrops_gate.PASSED,
            "runtime_qualified": False, "unified_sha256": "b" * 64,
            "harness_sha256": "c" * 64, "server_helper_sha256": "d" * 64,
            "config_sha256": mobdrops_gate.CONFIG_SHA256,
            "not_tested": sorted(mobdrops_gate.LIMITATIONS),
            "java_version": 'openjdk version "25.0.5.1" 2026-10-20',
            "test_only_probe": helper, "server": server,
            "boot": {suite: scenario(suite) for suite in mobdrops_gate.BOOT_SUITES},
            "restart": {"restart": scenario("restart")},
        }
        proof = {
            "schema_version": 1, "module": "mobdrops", "source_sha": pins["mobdrops"],
            "source_pins": pins, "receipt": receipt,
            "tested_inputs": {
                "schema_version": 1, "revision": receipt["revision"], "source_pins": pins,
                "receipt_canonical_sha256": mobdrops_gate.canonical_sha256(receipt),
                "source_files": {
                    mobdrops_gate.SOURCE_PATHS[field]: receipt[field]
                    for field in ("harness_sha256", "server_helper_sha256")
                } | {mobdrops_gate.SOURCE_PATHS[field]: helper[field]
                     for field in ("source_sha256", "descriptor_sha256")},
                "artifacts": {"SlimefunUnified.jar": receipt["unified_sha256"],
                              "TestOnly-MobDropsNativeProbe.jar": helper["jar_sha256"],
                              server["name"]: server["sha256"]},
                "probe_compile_inputs": helper["compile_inputs"],
                "native_outputs": mobdrops_gate.NATIVE_OUTPUTS,
            },
        }
        self.mutate(lambda data: next(a for a in data["addons"] if a["slug"] == "mobdrops").update(
            status="integrated-compile-verified", integrated_source_sha=pins["mobdrops"],
            experimental_stage="integrated-experimental-paper-bootstrap-passed",
            native_registration_evidence=mobdrops_gate.PROOF_PATH.as_posix(),
            source_compile_milestone=milestone,
            experimental_compile_evidence={
                "revision": receipt["revision"], "unified_jar_sha256": receipt["unified_sha256"],
                "java_release": 25, "artifact_built": True, "native_registration": True,
            }))
        path = self.root / mobdrops_gate.PROOF_PATH
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(proof))
        return path, proof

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
        self.mutate(lambda d: next(a for a in d["addons"] if a["status"] == "pending"
                                  and a["slug"] != "mobdrops").update(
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
        self.pending_mobdrops()
        path = self.root / "integration/addons.json"
        original = path.read_text()
        for field, value in (("native_registration", True), ("artifact_built", True),
                             ("compile_receipt_sha256", "f" * 64)):
            with self.subTest(field=field):
                path.write_text(original)
                self.mutate(lambda d: next(a for a in d["addons"] if a["slug"] == "mobdrops")
                            ["experimental_compile_evidence"].update({field: value}))
                self.assertTrue(any("MobDrops: invalid compiled-source milestone" in e for e in validate(self.root)))

    def test_mobdrops_promotion_requires_complete_durable_native_proof(self):
        path, _ = self.mobdrops_proof_fixture()
        self.assertEqual(validate(self.root), [])
        path.unlink()
        errors = validate(self.root)
        self.assertTrue(any("MobDrops: native registration evidence required" in e for e in errors))
        self.assertTrue(any("SF_MobDrops: marked integrated but absent" in e for e in errors))

    def test_mobdrops_source_receipts_cannot_substitute_for_native_proof(self):
        path, _ = self.mobdrops_proof_fixture()
        for filename in ("source-receipt.json", "compile-receipt.json"):
            with self.subTest(filename=filename):
                shutil.copyfile(self.root / "docs/checkpoints/mobdrops-20261202" / filename, path)
                self.assertTrue(any("MobDrops: native registration evidence required" in e
                                    for e in validate(self.root)))

    def test_mobdrops_native_validator_failures_propagate_through_manifest(self):
        path, original = self.mobdrops_proof_fixture()
        changes = (
            lambda p: p["source_pins"].update(networksexp="f" * 40),
            lambda p: p["receipt"].update(state="NOT_RUN"),
            lambda p: p["receipt"].update(runtime_qualified=True),
            lambda p: p["receipt"]["boot"]["baseline"]["cases"][0]["slimefun_drops"].update(MAGIC_LUMP_1=2),
            lambda p: p["receipt"]["restart"]["restart"].update(world_uuid=str(uuid.uuid4())),
        )
        for index, change in enumerate(changes):
            with self.subTest(index=index):
                proof = copy.deepcopy(original)
                change(proof)
                proof["tested_inputs"]["receipt_canonical_sha256"] = mobdrops_gate.canonical_sha256(proof["receipt"])
                path.write_text(json.dumps(proof))
                self.assertTrue(any("MobDrops: native registration evidence required" in e
                                    for e in validate(self.root)))

    def test_mobdrops_primary_evidence_must_describe_the_native_tested_artifact(self):
        self.mobdrops_proof_fixture()
        manifest = self.root / "integration/addons.json"
        original = manifest.read_text()
        for key, value in (("artifact_built", False), ("native_registration", False),
                           ("native_registration", 1), ("java_release", 21),
                           ("revision", "e" * 40), ("unified_jar_sha256", "f" * 64)):
            with self.subTest(key=key, value=value):
                manifest.write_text(original)
                self.mutate(lambda d: next(a for a in d["addons"] if a["slug"] == "mobdrops")
                            ["experimental_compile_evidence"].update({key: value}))
                self.assertTrue(any("MobDrops: native registration evidence required" in e
                                    for e in validate(self.root)))

    def test_mobdrops_promotion_preserves_historical_source_milestone_independently(self):
        self.mobdrops_proof_fixture()
        manifest = self.root / "integration/addons.json"
        original = manifest.read_text()
        changes = (
            lambda a: a.pop("source_compile_milestone"),
            lambda a: a["source_compile_milestone"].update(native_registration=True),
            lambda a: a["source_compile_milestone"].update(artifact_built=True),
            lambda a: a["source_compile_milestone"].update(compile_receipt_sha256="f" * 64),
            lambda a: a["source_compile_milestone"].update(kind="native-registration"),
        )
        for index, change in enumerate(changes):
            with self.subTest(index=index):
                manifest.write_text(original)
                self.mutate(lambda d: change(next(a for a in d["addons"] if a["slug"] == "mobdrops")))
                self.assertTrue(any("MobDrops: invalid compiled-source milestone" in e
                                    for e in validate(self.root)))
        manifest.write_text(original)
        source = self.root / "docs/checkpoints/mobdrops-20261202/source-receipt.json"
        source.write_text(source.read_text() + "\n")
        self.assertTrue(any("MobDrops: invalid compiled-source milestone" in e for e in validate(self.root)))

    def test_mobdrops_historical_compiler_receipt_cannot_be_relabelled_native(self):
        self.mobdrops_proof_fixture()
        path = self.root / "docs/checkpoints/mobdrops-20261202/compile-receipt.json"
        compiled = json.loads(path.read_text())
        compiled.update(runtime_registered=True, artifact_built=True)
        path.write_text(json.dumps(compiled))
        self.mutate(lambda d: next(a for a in d["addons"] if a["slug"] == "mobdrops")
                    ["source_compile_milestone"].update(
                        compile_receipt_sha256=hashlib.sha256(path.read_bytes()).hexdigest()))
        self.assertTrue(any("MobDrops: invalid compiled-source milestone" in e for e in validate(self.root)))

    def test_pending_mobdrops_primary_evidence_stays_source_only(self):
        self.mobdrops_proof_fixture()
        self.pending_mobdrops()
        self.assertEqual(validate(self.root), [])
        self.mutate(lambda d: next(a for a in d["addons"] if a["slug"] == "mobdrops")
                    ["experimental_compile_evidence"].update(native_registration=True))
        self.assertTrue(any("MobDrops: invalid compiled-source milestone" in e for e in validate(self.root)))

    def test_mobdrops_promotion_requires_exact_stage_path_and_pin(self):
        self.mobdrops_proof_fixture()
        manifest = self.root / "integration/addons.json"
        original = manifest.read_text()
        for key, value in (("experimental_stage", "source-compile-verified-not-registered"),
                           ("native_registration_evidence", None),
                           ("native_registration_evidence", "integration/evidence/other.json"),
                           ("integrated_source_sha", "f" * 40)):
            with self.subTest(key=key):
                manifest.write_text(original)
                self.mutate(lambda d: next(a for a in d["addons"] if a["slug"] == "mobdrops").update({key: value}))
                self.assertTrue(any("MobDrops: native registration evidence required" in e
                                    for e in validate(self.root)))

    def test_pending_mobdrops_stage_cannot_be_removed_to_skip_milestone(self):
        self.pending_mobdrops()
        self.mutate(lambda d: next(a for a in d["addons"] if a["slug"] == "mobdrops")
                    .pop("experimental_stage"))
        self.assertTrue(any("MobDrops:" in e for e in validate(self.root)))

    def test_cli_and_package_import_both_enforce_native_gate(self):
        path, _ = self.mobdrops_proof_fixture()
        scripts = self.root / "scripts"
        scripts.mkdir()
        for name in ("check_manifest_pins.py", "mobdrops_registration_evidence.py",
                     "fastmachines_compile_evidence.py"):
            shutil.copyfile(ROOT / "scripts" / name, scripts / name)
        commands = (
            [sys.executable, str(scripts / "check_manifest_pins.py")],
            [sys.executable, "-I", "-c",
             "import sys; sys.path.insert(0, sys.argv[1]); "
             "from scripts.check_manifest_pins import validate; "
             "raise SystemExit(bool(validate(sys.argv[1])))", str(self.root)],
        )
        for present in (True, False):
            if not present:
                path.unlink()
            for command in commands:
                with self.subTest(present=present, command=command[:2]):
                    result = subprocess.run(command, cwd=self.temp.name, capture_output=True, text=True)
                    self.assertEqual(result.returncode, 0 if present else 1, result.stdout + result.stderr)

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

    def test_fastmachines_compile_cannot_claim_registration(self):
        pin = (self.root / "upstream/fastmachines.sha").read_text().strip()
        self.mutate(lambda d: next(a for a in d["addons"] if a["slug"] == "fastmachines").update(
            status="integrated-compile-verified", integrated_source_sha=pin))
        self.assertTrue(any("FastMachines: invalid compiled-source milestone" in e for e in validate(self.root)))

    def test_fastmachines_compile_requires_preserved_receipts(self):
        (self.root / "docs/checkpoints/fastmachines-source-compile-2026-12-02/compile-receipt.json").unlink()
        self.assertTrue(any("FastMachines: invalid compiled-source milestone" in e for e in validate(self.root)))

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
