import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import test_networks_compile_probe as fixtures
from prepare_networks_compile import stage
from prepare_networks_runtime import stage_runtime
from verify_networks_stage import verify_stage
import hashlib


class NetworksRuntimeReceiptBoundaryTest(unittest.TestCase):
    def setUp(self):
        self.fixture = fixtures.NetworksSourceBoundaryTest(
            "test_pinned_stage_preserves_shared_code_headers_identity_and_binary_resources")
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        stage(self.fixture.core, self.fixture.addon, self.fixture.project)
        self.child = self.fixture.core / ".unified-networksexp"
        self.receipt_path = self.child / "source-receipt.json"
        self.receipt = json.loads(self.receipt_path.read_bytes())
        self.receipt["runtime_overlay"] = True
        guarded = self.fixture.core / "runtime.gradle.kts"
        guarded.write_bytes(b"// Original reviewed runtime configuration.\n")
        self.receipt["runtime_root_guarded_inputs"] = [
            {"path": "runtime.gradle.kts", "sha256": hashlib.sha256(guarded.read_bytes()).hexdigest()},
            {"path": "src/main/resources/plugin.yml", "sha256": hashlib.sha256(
                (self.fixture.core / "src/main/resources/plugin.yml").read_bytes()).hexdigest()},
        ]
        self.write_receipt()

    def write_receipt(self):
        self.receipt_path.write_text(json.dumps(self.receipt))

    def test_actual_guard_accepts_unchanged_source_and_runtime_wiring(self):
        verify_stage(self.child)

    def test_changed_runtime_dependency_wiring_invalidates_old_pass(self):
        old_pass = self.child / "build/reports/networksexp/compile-receipt.json"
        old_pass.parent.mkdir(parents=True)
        old_pass.write_text('{"compile_status":"passed"}')
        (self.fixture.core / "runtime.gradle.kts").write_text("// Added unreviewed runtime input")
        with self.assertRaisesRegex(ValueError, "runtime root wiring changed"):
            verify_stage(self.child, invalidate_receipt=True)
        self.assertFalse(old_pass.exists())

    def test_replaced_shared_descriptor_is_rejected(self):
        (self.fixture.core / "src/main/resources/plugin.yml").write_text("name: Networks\n")
        with self.assertRaisesRegex(ValueError, "runtime root wiring changed"):
            verify_stage(self.child)

    def test_removed_runtime_guard_is_rejected(self):
        self.receipt.pop("runtime_root_guarded_inputs")
        self.write_receipt()
        with self.assertRaisesRegex(ValueError, "Missing Networks runtime root wiring guard"):
            verify_stage(self.child)

    def test_guard_does_not_follow_symlink_to_an_unreviewed_file(self):
        file = self.fixture.core / "runtime.gradle.kts"
        outside = self.fixture.root / "outside.gradle.kts"
        outside.write_bytes(file.read_bytes())
        file.unlink()
        file.symlink_to(outside)
        with self.assertRaisesRegex(ValueError, "Symlink"):
            verify_stage(self.child)

    def test_runtime_staging_rejects_symlink_root_before_source_changes(self):
        alias = self.fixture.root / "aliased-core"
        alias.symlink_to(self.fixture.core, target_is_directory=True)
        before = self.fixture.snapshot(self.fixture.core)
        with self.assertRaisesRegex(ValueError, "symlink roots"):
            stage_runtime(alias, self.fixture.addon, self.fixture.project)
        self.assertEqual(before, self.fixture.snapshot(self.fixture.core))


if __name__ == "__main__":
    unittest.main()
