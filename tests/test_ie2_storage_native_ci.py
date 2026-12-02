"""IE2 CI input/failure boundaries; these fixtures are not native proof."""
import contextlib
import copy
import hashlib
import io
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from scripts import run_ie2_storage_native_ci as runner
from scripts.run_networks_storage_native_ci import run_native


class IE2StorageCiTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.jar = self.root / "SlimefunUnified.jar"
        self.jar.write_bytes(b"unit-test runner fixture, never an actual compiled product")
        self.digest = hashlib.sha256(self.jar.read_bytes()).hexdigest()
        self.evidence = self.root / "evidence"
        self.args = ["--jar", str(self.jar), "--jar-sha256", self.digest,
                     "--revision", "a" * 40, "--evidence", str(self.evidence), "--accept-eula"]
        self.apis = []
        for name in json.loads(runner.API_LOCK.read_text())["files"]:
            path = self.root / name
            path.write_bytes(b"unit-test API fixture")
            self.apis.append(path)

    def test_ie2_own_lock_must_agree_before_the_verified_downloader_runs(self):
        with patch.object(runner, "obtain_inputs", return_value=self.apis) as download:
            self.assertEqual(runner.obtain_ie2_inputs(self.root), self.apis)
        download.assert_called_once_with(self.root, lock_path=runner.DOWNLOAD_LOCK)
        original = json.loads(runner.DOWNLOAD_LOCK.read_text())
        path = self.root / "download-lock.json"
        for mutate in (lambda d: d["inputs"][0].update(sha256="b" * 64),
                       lambda d: d["inputs"].pop(),
                       lambda d: d["inputs"].append(copy.deepcopy(d["inputs"][0])),
                       lambda d: d["inputs"].__setitem__(1, d["inputs"][0])):
            changed = copy.deepcopy(original)
            mutate(changed)
            path.write_text(json.dumps(changed))
            with self.subTest(changed=changed), patch.object(runner, "obtain_inputs") as download:
                with self.assertRaisesRegex(ValueError, "inventories disagree"):
                    runner.obtain_ie2_inputs(self.root, download_lock=path)
                download.assert_not_called()
        lock = json.loads(runner.API_LOCK.read_text())
        for field, value in (("java", 21), ("minecraft", "1.21.11"), ("files", {})):
            path.write_text(json.dumps(dict(lock, **{field: value})))
            with self.subTest(field=field), patch.object(runner, "obtain_inputs") as download:
                with self.assertRaisesRegex(ValueError, "inventories disagree"):
                    runner.obtain_ie2_inputs(self.root, api_lock=path)
                download.assert_not_called()

    def test_matching_hash_inventory_cannot_bypass_approved_download_locations(self):
        lock = json.loads(runner.DOWNLOAD_LOCK.read_text())
        lock["inputs"][0]["url"] = "https://unreviewed.example/compiler.jar"
        path = self.root / "download-lock.json"
        path.write_text(json.dumps(lock))
        with self.assertRaisesRegex(ValueError, "Invalid pinned probe compiler input"):
            runner.obtain_ie2_inputs(self.root, download_lock=path)

    def test_actual_revision_digest_all_apis_and_bounded_runner_are_retained(self):
        self.assertIs(runner.run_native, run_native)
        with patch.object(runner, "obtain_ie2_inputs", return_value=self.apis), \
                patch.object(runner, "run_native", return_value=0) as native:
            self.assertEqual(runner.main(self.args), 0)
        command, timeout = native.call_args.args
        self.assertEqual(timeout, 900)
        self.assertEqual(command[:2], [sys.executable, str(runner.NATIVE_SCRIPT)])
        for flag, value in (("--jar", str(self.jar)), ("--jar-sha256", self.digest),
                            ("--revision", "a" * 40), ("--evidence", str(self.evidence / "native"))):
            self.assertEqual(command[command.index(flag) + 1], value)
        self.assertEqual([command[i+1] for i, x in enumerate(command) if x == "--compile-dependency"],
                         list(map(str, self.apis)))
        self.assertNotIn("--compile-only", command)
        receipt = json.loads((self.evidence / "ci-inputs.json").read_text())
        self.assertIs(receipt["runtime_qualified"], False)
        self.assertEqual(receipt["unified_sha256"], self.digest)
        self.assertFalse((self.evidence / "native/receipt.json").exists(), "Wrapper cannot invent native evidence")

    def test_failures_and_timeout_preserve_original_receipts_and_exit_codes(self):
        for code in (7, 124):
            evidence = self.root / ("failure-" + str(code))
            args = self.args + ["--evidence", str(evidence)]
            raw = b'{"state":"FAILED","runtime_qualified":false}\n'
            def fail(command, timeout):
                path = Path(command[command.index("--evidence") + 1])
                path.mkdir()
                (path / "receipt.json").write_bytes(raw)
                return code
            with self.subTest(code=code), patch.object(runner, "obtain_ie2_inputs", return_value=self.apis), \
                    patch.object(runner, "run_native", side_effect=fail):
                self.assertEqual(runner.main(args), code)
            self.assertEqual((evidence / "native/receipt.json").read_bytes(), raw)
            receipt = json.loads((evidence / "ci-inputs.json").read_text())
            self.assertEqual(receipt["native_returncode"], code)
            self.assertEqual(receipt["state"], "TIMED_OUT" if code == 124 else "NATIVE_EXITED")

    def test_changed_product_or_download_failure_cannot_start_native_execution(self):
        self.jar.write_bytes(b"altered")
        with patch.object(runner, "obtain_ie2_inputs") as download, patch.object(runner, "run_native") as native, \
                contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(runner.main(self.args), 1)
        download.assert_not_called()
        native.assert_not_called()
        args = self.args + ["--jar-sha256", hashlib.sha256(self.jar.read_bytes()).hexdigest(),
                            "--evidence", str(self.root / "download-failure")]
        with patch.object(runner, "obtain_ie2_inputs", side_effect=ValueError("API checksum mismatch")), \
                patch.object(runner, "run_native") as native, contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(runner.main(args), 1)
        native.assert_not_called()
        self.assertFalse((self.root / "download-failure/native").exists())

    def test_prior_evidence_and_input_boundaries_are_preserved(self):
        for args in (self.args[:-1], self.args + ["--revision", "main"],
                     self.args + ["--timeout", "0"], self.args + ["--timeout", "901"]):
            with self.subTest(args=args), contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                runner.main(args)
        self.evidence.mkdir()
        original = self.evidence / "receipt.json"
        original.write_bytes(b"earlier real attempt")
        with self.assertRaises(FileExistsError):
            runner.main(self.args)
        self.assertEqual(original.read_bytes(), b"earlier real attempt")

    def test_same_run_exact_checkout_workflow_never_tolerates_native_failure(self):
        workflow = (runner.ROOT / ".github/workflows/unified-core-prototype.yml").read_text()
        remainder = workflow.split("\n  paper-ie2-storage-roundtrip:\n", 1)[1]
        job = re.split(r"(?m)^  [a-zA-Z0-9_-]+:\s*$", remainder, maxsplit=1)[0]
        for required in ("needs: prototype-core", "ref: ${{ github.sha }}", "actions/download-artifact@v4",
                         "name: SlimefunUnified-EXPERIMENTAL-NOT-PRODUCTION", '--revision "${{ github.sha }}"',
                         "scripts/run_ie2_storage_native_ci.py", "if: always()", "timeout-minutes: 40",
                         "path: build/ie2-storage-native-evidence", "if-no-files-found: error"):
            self.assertIn(required, job)
        for forbidden in ("run-id:", "repository:", "continue-on-error:", "|| true", "--compile-only"):
            self.assertNotIn(forbidden, job)
        result = subprocess.run([sys.executable, str(Path(runner.__file__)), "--help"],
                                cwd=self.root, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)


if __name__ == "__main__":
    unittest.main()
