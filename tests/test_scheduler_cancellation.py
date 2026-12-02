"""Source-boundary regressions; the actual pinned Java is tested by the JVM gate."""
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import scheduler_cancellation as overlay


class SchedulerSourceBoundaryTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.core = Path(self.tmp.name) / "core"
        self.core.mkdir()
        self.project = Path(__file__).resolve().parents[1]
        # Synthetic anchors isolate filesystem/provenance failure paths here.
        # Real source identity, compilation and behavior are separately enforced
        # against f04d8077 in the Gradle original/patched JVM tasks.
        self.original = ("// preserved original header\nclass PaperScheduler {\n"
                         + overlay.OLD_CANCEL_ALL + overlay.OLD_SUBMIT
                         + overlay.INNER_ANCHOR + "    }\n}\n").encode()
        self.source = self.write(overlay.SOURCE, self.original)
        self.hash_patch = patch.object(overlay, "ORIGINAL_SHA256", overlay.digest(self.original))
        self.hash_patch.start()
        self.addCleanup(self.hash_patch.stop)
        self.head_patch = patch.object(overlay, "core_head", return_value=overlay.CORE_PIN)
        self.head = self.head_patch.start()
        self.addCleanup(self.head_patch.stop)

    def write(self, relative, data):
        path = self.core / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        return path

    def stage(self):
        planned = overlay.plan(self.core, self.project)
        overlay.apply_plan(self.core, planned)
        return planned

    def test_exact_plan_preserves_original_header_and_separate_negative_control(self):
        planned = overlay.plan(self.core, self.project)
        self.assertEqual(self.source.read_bytes(), self.original)
        self.assertFalse((self.core / overlay.RECEIPT).exists())
        overlay.apply_plan(self.core, planned)
        receipt = overlay.verify(self.core)
        self.assertTrue(self.source.read_bytes().startswith(b"// preserved original header\n"))
        self.assertEqual((self.core / "unified/scheduling/original/PaperScheduler.java").read_bytes(), self.original)
        self.assertFalse(receipt["runtime_qualified"])
        self.assertEqual(receipt["native_execution"], "NOT_RUN")

    def test_unreviewed_original_source_rejected_before_any_writes(self):
        self.source.write_bytes(self.original + b"// drift\n")
        with self.assertRaisesRegex(ValueError, "Pinned scheduler source bytes changed"):
            overlay.plan(self.core, self.project)
        self.assertFalse((self.core / "unified").exists())

    def test_unreviewed_core_commit_rejected(self):
        self.head.return_value = "0" * 40
        with self.assertRaisesRegex(ValueError, "exact core pin"):
            overlay.plan(self.core, self.project)

    def test_changed_preflight_source_is_not_overwritten(self):
        planned = overlay.plan(self.core, self.project)
        changed = self.original + b"// another writer\n"
        self.source.write_bytes(changed)
        with self.assertRaisesRegex(ValueError, "changed after preflight"):
            overlay.apply_plan(self.core, planned)
        self.assertEqual(self.source.read_bytes(), changed)
        self.assertFalse((self.core / "unified").exists())

    def test_late_target_collision_is_not_overwritten(self):
        planned = overlay.plan(self.core, self.project)
        target = self.write("unified/scheduling/tests/SchedulerCancellationSelfTest.java", b"another writer")
        with self.assertRaisesRegex(ValueError, "target changed after preflight"):
            overlay.apply_plan(self.core, planned)
        self.assertEqual(target.read_bytes(), b"another writer")
        self.assertEqual(self.source.read_bytes(), self.original)

    def test_symlink_source_rejected(self):
        real = self.write("external.java", self.original)
        self.source.unlink()
        self.source.symlink_to(real)
        with self.assertRaisesRegex(ValueError, "Symlink"):
            overlay.plan(self.core, self.project)

    def test_symlink_target_directory_rejected(self):
        external = self.core / "external"
        external.mkdir()
        (self.core / "unified").symlink_to(external, target_is_directory=True)
        with self.assertRaisesRegex(ValueError, "Symlink"):
            overlay.plan(self.core, self.project)
        self.assertEqual(list(external.iterdir()), [])

    def test_verifier_invalidates_previous_success_before_source_drift_rejection(self):
        self.stage()
        self.write(overlay.REPORT, b'{"passed": true}')
        self.write(overlay.CONTROL_REPORT, b'{"expected_original_failure_control_passed": true}')
        self.source.write_bytes(self.source.read_bytes() + b"// changed\n")
        with self.assertRaisesRegex(ValueError, "Scheduler input changed"):
            overlay.verify(self.core, invalidate=True)
        self.assertFalse((self.core / overlay.REPORT).exists())
        self.assertFalse((self.core / overlay.CONTROL_REPORT).exists())

    def test_verifier_rejects_extra_test_sources(self):
        self.stage()
        self.write("unified/scheduling/tests/Unreviewed.java", b"class Unreviewed {}")
        with self.assertRaisesRegex(ValueError, "Unreviewed scheduler staged input"):
            overlay.verify(self.core)

    def test_verifier_refuses_receipt_symlink_without_touching_external_file(self):
        self.stage()
        external = self.write("external-report.json", b"preserve")
        report = self.core / overlay.REPORT
        report.parent.mkdir(parents=True, exist_ok=True)
        report.symlink_to(external)
        with self.assertRaisesRegex(ValueError, "Symlink"):
            overlay.verify(self.core, invalidate=True)
        self.assertEqual(external.read_bytes(), b"preserve")

    def test_receipt_cannot_promote_native_qualification(self):
        self.stage()
        path = self.core / overlay.RECEIPT
        receipt = json.loads(path.read_bytes())
        receipt["runtime_qualified"] = True
        path.write_text(json.dumps(receipt))
        with self.assertRaisesRegex(ValueError, "Invalid scheduler overlay provenance"):
            overlay.verify(self.core)

    def test_duplicate_input_inventory_rejected(self):
        self.stage()
        path = self.core / overlay.RECEIPT
        receipt = json.loads(path.read_bytes())
        receipt["inputs"].append(receipt["inputs"][0])
        path.write_text(json.dumps(receipt))
        with self.assertRaisesRegex(ValueError, "input inventory changed"):
            overlay.verify(self.core)


if __name__ == "__main__":
    unittest.main()
