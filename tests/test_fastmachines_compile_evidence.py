import copy
import hashlib
import json
from pathlib import Path
import shutil
import tempfile
import unittest

from scripts.fastmachines_compile_evidence import PROOF, verify

ROOT = Path(__file__).resolve().parents[1]


class FastMachinesCompileEvidenceTest(unittest.TestCase):
    """Mutations use disposable copies; historical compiler output is never rewritten."""

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        (self.root / "upstream").mkdir()
        for name in ("fastmachines.sha", "legacy-core.sha", "infinityexpansion2.sha"):
            shutil.copy(ROOT / "upstream" / name, self.root / "upstream" / name)
        shutil.copytree(ROOT / "licenses/fastmachines", self.root / "licenses/fastmachines")
        shutil.copytree(ROOT / PROOF, self.root / PROOF)
        self.addon = next(a for a in json.loads((ROOT / "integration/addons.json").read_bytes())["addons"]
                          if a["slug"] == "fastmachines")
        self.recorded = self.addon["experimental_compile_evidence"]

    def proof(self, name):
        return self.root / PROOF / name

    def rewrite(self, name, change):
        path = self.proof(name)
        data = json.loads(path.read_bytes())
        change(data)
        path.write_text(json.dumps(data))

    def rebind(self):
        """Bind deliberately bad temporary fixtures to exercise semantic checks."""
        source_hash = hashlib.sha256(self.proof("source-receipt.json").read_bytes()).hexdigest()
        api_hash = hashlib.sha256(self.proof("compile-api-receipt.json").read_bytes()).hexdigest()
        xml_hash = hashlib.sha256(self.proof("allocation-tests.xml").read_bytes()).hexdigest()
        self.rewrite("compile-receipt.json", lambda c: (
            c.update(source_receipt_sha256=source_hash, compile_api_receipt_sha256=api_hash),
            c["upstream_allocation_tests"].update(xml_sha256=xml_hash)))
        for name, field in (("source-receipt.json", "source_receipt_sha256"),
                            ("compile-receipt.json", "compile_receipt_sha256"),
                            ("compile-api-receipt.json", "compile_api_receipt_sha256"),
                            ("allocation-tests.xml", "allocation_tests_sha256"),
                            ("build.log", "build_log_sha256")):
            self.recorded[field] = hashlib.sha256(self.proof(name).read_bytes()).hexdigest()

    def test_actual_historical_compile_passes_without_runtime_claims(self):
        verify(self.root, self.addon)

    def test_cannot_relabel_compilation_as_registered_or_runtime_qualified(self):
        original = copy.deepcopy(self.addon)
        for change in (
            lambda a: a.update(status="integrated-compile-verified", integrated_source_sha=a["baseline_source_sha"]),
            lambda a: a.update(runtime_validation="validated"),
            lambda a: a.update(experimental_stage="integrated-experimental-paper-bootstrap-passed"),
            lambda a: a.update(native_registration_evidence="invented.json"),
            lambda a: a["experimental_compile_evidence"].update(native_registration=True),
            lambda a: a["experimental_compile_evidence"].update(artifact_built=True),
            lambda a: a["experimental_compile_evidence"].update(runtime_qualified=True),
        ):
            with self.subTest(change=change):
                addon = copy.deepcopy(original)
                change(addon)
                with self.assertRaises(ValueError):
                    verify(self.root, addon)

    def test_missing_and_changed_receipts_are_not_accepted(self):
        for name in ("source-receipt.json", "compile-receipt.json", "compile-api-receipt.json", "allocation-tests.xml", "build.log"):
            with self.subTest(name=name):
                path = self.proof(name)
                original = path.read_bytes()
                path.unlink()
                with self.assertRaises(OSError):
                    verify(self.root, self.addon)
                path.write_bytes(original + b"\n")
                with self.assertRaisesRegex(ValueError, "digest differs"):
                    verify(self.root, self.addon)
                path.write_bytes(original)

    def test_source_and_shared_pin_drift_is_rejected(self):
        for name in ("fastmachines.sha", "legacy-core.sha", "infinityexpansion2.sha"):
            with self.subTest(name=name):
                path = self.root / "upstream" / name
                original = path.read_bytes()
                path.write_text("f" * 40 + "\n")
                with self.assertRaisesRegex(ValueError, "pin"):
                    verify(self.root, self.addon)
                path.write_bytes(original)

    def test_failed_or_skipped_compiler_receipt_is_rejected_even_when_rehashed(self):
        original = self.proof("compile-receipt.json").read_bytes()
        for field, value in (("compile_status", "failed"), ("compile_status", "skipped"),
                             ("java_release", 21), ("runtime_registered", True),
                             ("runtime_qualified", True), ("artifact_built", True)):
            with self.subTest(field=field, value=value):
                self.proof("compile-receipt.json").write_bytes(original)
                self.rewrite("compile-receipt.json", lambda c: c.update({field: value}))
                self.rebind()
                with self.assertRaises(ValueError):
                    verify(self.root, self.addon)

    def test_manifest_counts_and_run_base_cannot_be_inflated(self):
        for field, value in (("kotlin_sources", 73), ("class_files", 134),
                             ("upstream_allocation_tests_passed", True), ("unified_base", "a" * 40)):
            with self.subTest(field=field):
                addon = copy.deepcopy(self.addon)
                addon["experimental_compile_evidence"][field] = value
                with self.assertRaises(ValueError):
                    verify(self.root, addon)

    def test_missing_duplicate_or_foreign_class_outputs_reject(self):
        original = self.proof("compile-receipt.json").read_bytes()
        for change in (
            lambda c: c["compiled_classes"].pop(),
            lambda c: c["compiled_classes"].__setitem__(0, c["compiled_classes"][1]),
            lambda c: c["compiled_classes"][0].update(path="another/Unrelated.class"),
            lambda c: c["compiled_classes"][0].update(path="../outside.class"),
            lambda c: c["compiled_classes"][0].update(sha256="not-a-digest"),
        ):
            with self.subTest(change=change):
                self.proof("compile-receipt.json").write_bytes(original)
                self.rewrite("compile-receipt.json", change)
                self.rebind()
                with self.assertRaises(ValueError):
                    verify(self.root, self.addon)

    def test_source_inventory_and_unmodified_test_binding_are_required(self):
        original = self.proof("source-receipt.json").read_bytes()
        for change in (
            lambda s: s["staged_files"].pop(),
            lambda s: s.update(kotlin_files=71),
            lambda s: s["resources"].pop(),
            lambda s: s["files"].pop(),
            lambda s: next(f for f in s["files"] if f["upstream_path"].startswith("src/test/")).update(upstream_sha256="a" * 64),
        ):
            with self.subTest(change=change):
                self.proof("source-receipt.json").write_bytes(original)
                self.rewrite("source-receipt.json", change)
                self.rebind()
                with self.assertRaises(ValueError):
                    verify(self.root, self.addon)

    def test_allocation_test_failures_skips_and_missing_cases_reject(self):
        original = self.proof("allocation-tests.xml").read_bytes()
        for bad in (original.replace(b'failures="0"', b'failures="1"'),
                    original.replace(b'skipped="0"', b'skipped="1"'),
                    original.replace(b"multiple crafts produce an exact plan()", b"unrelated()"),
                    original.replace(b'time="0.083"/>', b'time="0.083"><failure>failed</failure></testcase>')):
            with self.subTest(xml=bad[:80]):
                self.proof("allocation-tests.xml").write_bytes(bad)
                self.rebind()
                with self.assertRaisesRegex(ValueError, "allocation test case"):
                    verify(self.root, self.addon)

    def test_optional_api_or_paper_identity_drift_is_rejected(self):
        original = self.proof("compile-receipt.json").read_bytes()
        for change in (
            lambda c: c["compile_api_views"][0].update(usage="runtime dependency"),
            lambda c: next(j for j in c["compile_jars"] if j["file"].startswith("paper-api-")).update(file="paper-api-1.21.11.jar"),
            lambda c: c["compile_jars"].append({"file": "FastMachines-standalone.jar", "sha256": "a" * 64}),
        ):
            with self.subTest(change=change):
                self.proof("compile-receipt.json").write_bytes(original)
                self.rewrite("compile-receipt.json", change)
                self.rebind()
                with self.assertRaises(ValueError):
                    verify(self.root, self.addon)

    def test_failed_final_gradle_completion_cannot_keep_successful_task_receipt(self):
        self.proof("build.log").write_bytes(self.proof("build.log").read_bytes() + b"\nBUILD FAILED in 1s\n")
        self.rebind()
        with self.assertRaisesRegex(ValueError, "Gradle completion"):
            verify(self.root, self.addon)

    def test_test_inputs_cannot_supply_excluded_or_standalone_implementations(self):
        original = self.proof("compile-receipt.json").read_bytes()
        for name in ("SF_MagicExpansion.jar", "FastMachines-standalone.jar", "Slimefun-Legacy.jar"):
            with self.subTest(name=name):
                self.proof("compile-receipt.json").write_bytes(original)
                self.rewrite("compile-receipt.json", lambda c: c["test_jars"].append(
                    {"file": name, "sha256": "a" * 64}))
                self.rebind()
                with self.assertRaisesRegex(ValueError, "compiler/test input"):
                    verify(self.root, self.addon)

    def test_optional_api_class_inventory_cannot_supply_foreign_implementation(self):
        original = self.proof("compile-api-receipt.json").read_bytes()
        for extra in ("net/guizhanss/fastmachines/FastMachines.class", "../outside.class",
                      "io/github/mooy1/infinityexpansion/InfinityExpansion.class"):
            with self.subTest(extra=extra):
                data = json.loads(original)
                data[0]["retained_classes"].append(extra)
                self.proof("compile-api-receipt.json").write_text(json.dumps(data))
                self.rewrite("compile-receipt.json", lambda c: c.update(compile_api_views=data))
                self.rebind()
                with self.assertRaisesRegex(ValueError, "reviewed provider"):
                    verify(self.root, self.addon)

    def test_sources_cannot_be_counted_if_only_staged_as_provenance(self):
        def move(source):
            for entry in source["files"]:
                if entry["upstream_path"].startswith("src/main/kotlin/"):
                    entry["staged_path"] = "provenance/" + entry["staged_path"]
            for entry in source["staged_files"]:
                if entry["path"].startswith("src/main/kotlin/"):
                    entry["path"] = "provenance/" + entry["path"]
        self.rewrite("source-receipt.json", move)
        self.rebind()
        with self.assertRaisesRegex(ValueError, "reviewed compilation path"):
            verify(self.root, self.addon)

    def test_evidence_symlink_cannot_replace_archived_bytes(self):
        path = self.proof("compile-receipt.json")
        outside = self.root / "outside.json"
        outside.write_bytes(path.read_bytes())
        path.unlink()
        path.symlink_to(outside)
        with self.assertRaisesRegex(ValueError, "symlinks"):
            verify(self.root, self.addon)

    def test_new_wrapper_or_validator_does_not_relabel_historical_run(self):
        (self.root / "scripts").mkdir()
        (self.root / "scripts/verify_fastmachines_stage.py").write_text("# Later gate improvement.\n")
        (self.root / "scripts/compile_fastmachines_probe.sh").write_text("# Later bounded retry wrapper.\n")
        verify(self.root, self.addon)


if __name__ == "__main__":
    unittest.main()
