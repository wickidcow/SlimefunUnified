"""Fail-closed runtime wiring and receipt boundaries, not mock gameplay evidence."""
import json
from pathlib import Path
import unittest

import test_mobdrops_runtime as fixture


stage = fixture.stage
verify = fixture.verify
ROOT = fixture.ROOT


class MobDropsActivationTest(unittest.TestCase):
    write = staticmethod(fixture.MobDropsStageTest.write)

    def setUp(self):
        fixture.MobDropsStageTest.setUp(self)
        for relative in (
            "overlay/" + verify.BRIDGE, "overlay/mobdrops/runtime.gradle.kts",
            "licenses/mobdrops/ACTIVATION-NOTICE.md",
        ):
            self.write(self.project, relative, (ROOT / relative).read_bytes())
        self.write(self.core, "build.gradle.kts", b"sourceCompatibility = JavaVersion.VERSION_25\nspotless {\n    java {\n    }\n}\n")
        self.write(self.core, verify.CORE_MAIN, (
            '                "infinityexpansion2", net.guizhanss.infinityexpansion2.InfinityExpansion2.start(this, getFile()));\n'
            '    public void onDisable() {\n        // remaining shared shutdown\n    }\n'
        ).encode())
        self.write(self.core, verify.CATALOG,
                   (ROOT / "src/main/java/com/wickidcow/slimefununified/policy/ModuleCatalog.java").read_bytes())

    def run_stage(self):
        stage.stage(self.core, self.addon, self.project, activate_runtime=True)

    def test_activation_preserves_source_contract_and_wires_actual_host(self):
        self.run_stage()
        verify.verify_stage(self.core)
        source = json.loads((self.core / stage.RECEIPT).read_bytes())
        self.assertTrue(source["runtime_activation"])
        self.assertFalse(source["runtime_registered"])
        self.assertFalse(source["artifact_built"])
        self.assertEqual((self.core / stage.PACKAGE / "SfMobDrops.java").read_bytes(),
                         (ROOT / "overlay/mobdrops" / stage.PACKAGE / "SfMobDrops.java").read_bytes())
        self.assertEqual((self.core / stage.ASSET_ROOT / "upstream-plugin.yml").read_bytes(),
                         self.entries["src/main/resources/plugin.yml"][1])
        self.assertFalse((self.core / "src/main/resources/plugin.yml").exists())
        self.assertIn(verify.START, (self.core / verify.CORE_MAIN).read_text())
        self.assertIn(verify.CATALOG_ENTRY, (self.core / verify.CATALOG).read_text())

    def test_bad_bootstrap_anchor_rejects_before_new_source_writes(self):
        self.write(self.core, verify.CORE_MAIN, b"unreviewed core lifecycle\n")
        with self.assertRaisesRegex(ValueError, "anchor drift"):
            self.run_stage()
        self.assertFalse((self.core / stage.PACKAGE).exists())
        self.assertFalse((self.core / stage.RECEIPT).exists())

    def test_foreign_module_build_receipt_requires_correct_stage_order(self):
        self.write(self.core, ".unified-networksexp/source-receipt.json", b"{}\n")
        with self.assertRaisesRegex(ValueError, "before Networks staging"):
            self.run_stage()
        self.assertFalse((self.core / stage.PACKAGE).exists())

    def test_missing_packaging_overlay_is_rejected_before_writes(self):
        (self.project / "overlay/mobdrops/runtime.gradle.kts").unlink()
        before = (self.core / verify.CORE_MAIN).read_bytes()
        with self.assertRaisesRegex(ValueError, "Missing regular file"):
            self.run_stage()
        self.assertEqual((self.core / verify.CORE_MAIN).read_bytes(), before)
        self.assertFalse((self.core / stage.PACKAGE).exists())

    def test_reused_bridge_is_receipted_and_mutation_invalidates_old_results(self):
        self.write(self.core, verify.BRIDGE, (ROOT / "overlay" / verify.BRIDGE).read_bytes())
        self.run_stage()
        for relative in (verify.COMPILE_RECEIPT, verify.RUNTIME_RECEIPT):
            self.write(self.core, relative, b'{"status":"passed"}')
        with (self.core / verify.BRIDGE).open("a") as output:
            output.write("// changed after staging\n")
        with self.assertRaisesRegex(ValueError, "differs from reviewed bytes"):
            verify.verify_stage(self.core, invalidate_receipt=True)
        self.assertFalse((self.core / verify.COMPILE_RECEIPT).exists())
        self.assertFalse((self.core / verify.RUNTIME_RECEIPT).exists())

    def test_shared_wiring_cannot_be_removed_while_other_module_additions_are_allowed(self):
        self.run_stage()
        gradle = self.core / "build.gradle.kts"
        with gradle.open("a") as output:
            output.write('\napply(from = "reviewed-sibling-module.gradle.kts")\n')
        verify.verify_stage(self.core)
        main = self.core / verify.CORE_MAIN
        main.write_text(main.read_text().replace(verify.START, "// startup removed"))
        with self.assertRaisesRegex(ValueError, "runtime wiring changed"):
            verify.verify_stage(self.core)

    def test_finalizer_orders_scoped_cleanup_before_worker_retention_guard(self):
        self.run_stage()
        main = self.core / verify.CORE_MAIN
        main.write_text(main.read_text().replace("    public void onDisable() {",
                        "    public void onDisable() {\n        " + verify.NETWORKS_STOP))
        with self.assertRaisesRegex(ValueError, "Finalize MobDrops shutdown"):
            verify.verify_stage(self.core)
        unchanged = (self.core / "build.gradle.kts").read_bytes()
        stage.finalize_runtime(self.core)
        verify.verify_stage(self.core)
        self.assertLess(main.read_text().index(verify.STOP), main.read_text().index(verify.NETWORKS_STOP))
        self.assertEqual((self.core / "build.gradle.kts").read_bytes(), unchanged)
        after = main.read_bytes()
        stage.finalize_runtime(self.core)
        self.assertEqual(main.read_bytes(), after)

    def test_finalizer_drift_cannot_silently_move_unreviewed_shutdown_code(self):
        self.run_stage()
        main = self.core / verify.CORE_MAIN
        main.write_text(main.read_text().replace("    public void onDisable() {",
                        "    public void onDisable() {\n        " + verify.NETWORKS_STOP + "\n        thirdPartyShutdown();"))
        before = main.read_bytes()
        with self.assertRaisesRegex(ValueError, "anchor drift"):
            stage.finalize_runtime(self.core)
        self.assertEqual(main.read_bytes(), before)

    def test_activation_is_not_an_in_place_source_milestone_upgrade(self):
        stage.stage(self.core, self.addon, self.project)
        with self.assertRaisesRegex(ValueError, "already staged"):
            self.run_stage()
        with self.assertRaisesRegex(ValueError, "runtime activation is required"):
            stage.finalize_runtime(self.core)


if __name__ == "__main__":
    unittest.main()
