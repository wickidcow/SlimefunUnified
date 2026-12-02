"""Runner/CI boundary tests; temporary files are never actual native evidence."""
import contextlib
import copy
import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from scripts import run_networks_storage_native_ci as runner


class NetworksStorageNativeCiTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.product = self.root / "SlimefunUnified.jar"
        self.product.write_bytes(b"temporary runner fixture, never an actual product or native receipt")
        self.digest = hashlib.sha256(self.product.read_bytes()).hexdigest()
        self.evidence = self.root / "evidence"
        self.args = ["--jar", str(self.product), "--jar-sha256", self.digest,
                     "--revision", "a" * 40, "--evidence", str(self.evidence), "--accept-eula"]
        self.inputs = []
        for record in json.loads(runner.DOWNLOAD_LOCK.read_text())["inputs"]:
            path = self.root / record["name"]
            path.write_bytes(("temporary compiler fixture: " + record["name"]).encode())
            self.inputs.append(path)

    def receipt(self):
        return json.loads((self.evidence / "ci-inputs.json").read_text())

    def test_existing_exact_inventory_reuses_the_same_downloader(self):
        with patch.object(runner, "obtain_inputs", return_value=self.inputs) as obtain:
            self.assertEqual(runner.obtain_networks_inputs(self.root), self.inputs)
        obtain.assert_called_once_with(self.root, lock_path=runner.DOWNLOAD_LOCK)

    def test_changed_missing_extra_or_duplicate_shared_api_fails_before_download(self):
        lock = json.loads(runner.DOWNLOAD_LOCK.read_text())
        changes = (
            lambda data: data["inputs"][0].update(sha256="a" * 64),
            lambda data: data["inputs"].pop(),
            lambda data: data["inputs"].append(dict(data["inputs"][0], name="another-api.jar")),
            lambda data: data["inputs"].__setitem__(1, data["inputs"][0]),
        )
        path = self.root / "download-lock.json"
        for change in changes:
            data = copy.deepcopy(lock)
            change(data)
            path.write_text(json.dumps(data))
            with self.subTest(data=data), patch.object(runner, "obtain_inputs") as obtain:
                with self.assertRaisesRegex(ValueError, "inventories disagree"):
                    runner.obtain_networks_inputs(self.root, download_lock=path)
                obtain.assert_not_called()

    def test_networks_own_api_lock_cannot_drift(self):
        path = self.root / "api-lock.json"
        lock = json.loads(runner.API_LOCK.read_text())
        for key, value in (("java", 21), ("minecraft", "1.21.11"), ("files", {})):
            path.write_text(json.dumps(dict(lock, **{key: value})))
            with self.subTest(key=key), patch.object(runner, "obtain_inputs") as obtain:
                with self.assertRaisesRegex(ValueError, "inventories disagree"):
                    runner.obtain_networks_inputs(self.root, api_lock=path)
                obtain.assert_not_called()

    def test_official_url_checks_are_not_bypassed_by_matching_hashes(self):
        path = self.root / "download-lock.json"
        lock = json.loads(runner.DOWNLOAD_LOCK.read_text())
        lock["inputs"][0]["url"] = "https://unreviewed.example/api.jar"
        path.write_text(json.dumps(lock))
        with self.assertRaisesRegex(ValueError, "Invalid pinned probe compiler input"):
            runner.obtain_networks_inputs(self.root / "downloads", download_lock=path)

    def test_exact_product_revision_hash_and_all_six_apis_reach_strict_harness(self):
        with patch.object(runner, "obtain_networks_inputs", return_value=self.inputs), \
                patch.object(runner, "run_native", return_value=0) as native:
            self.assertEqual(runner.main(self.args + ["--java-home", str(self.root / "jdk"),
                                                    "--server-jar", str(self.root / "server.jar")]), 0)
        command, timeout = native.call_args.args
        self.assertEqual(command[:2], [sys.executable, str(runner.NATIVE_SCRIPT)])
        self.assertEqual(command[command.index("--revision") + 1], "a" * 40)
        self.assertEqual(command[command.index("--jar-sha256") + 1], self.digest)
        self.assertEqual(command[command.index("--jar") + 1], str(self.product))
        self.assertEqual(command[command.index("--evidence") + 1], str(self.evidence / "native"))
        self.assertEqual([command[i + 1] for i, value in enumerate(command) if value == "--compile-dependency"],
                         list(map(str, self.inputs)))
        self.assertEqual(command[command.index("--java-home") + 1], str(self.root / "jdk"))
        self.assertEqual(command[command.index("--server-jar") + 1], str(self.root / "server.jar"))
        self.assertNotIn("--compile-only", command)
        self.assertEqual(timeout, 900)
        receipt = self.receipt()
        self.assertEqual((receipt["revision"], receipt["unified_sha256"]), ("a" * 40, self.digest))
        self.assertEqual(receipt["native_returncode"], 0)
        self.assertIs(receipt["runtime_qualified"], False)
        self.assertFalse((self.evidence / "native/receipt.json").exists(), "Wrapper must never invent native proof")

    def test_native_failure_status_and_original_evidence_survive(self):
        original = b'{"state":"FAILED","error":"actual test rejection"}\n'

        def failed_native(command, timeout):
            directory = Path(command[command.index("--evidence") + 1])
            directory.mkdir()
            (directory / "receipt.json").write_bytes(original)
            (directory / "boot.log").write_text("original server failure log\n")
            return 7

        with patch.object(runner, "obtain_networks_inputs", return_value=self.inputs), \
                patch.object(runner, "run_native", side_effect=failed_native):
            self.assertEqual(runner.main(self.args), 7)
        self.assertEqual((self.evidence / "native/receipt.json").read_bytes(), original)
        self.assertEqual((self.evidence / "native/boot.log").read_text(), "original server failure log\n")
        self.assertEqual(self.receipt()["native_returncode"], 7)

    def test_changed_candidate_fails_before_download_or_native_execution(self):
        self.product.write_bytes(b"changed candidate bytes")
        with patch.object(runner, "obtain_networks_inputs") as inputs, \
                patch.object(runner, "run_native") as native, contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(runner.main(self.args), 1)
        inputs.assert_not_called()
        native.assert_not_called()
        self.assertEqual(self.receipt()["state"], "FAILED")

    def test_download_failure_has_its_own_evidence_without_a_fake_native_receipt(self):
        with patch.object(runner, "obtain_networks_inputs", side_effect=ValueError("API checksum mismatch")), \
                patch.object(runner, "run_native") as native, contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(runner.main(self.args), 1)
        native.assert_not_called()
        self.assertEqual(self.receipt()["error"], "API checksum mismatch")
        self.assertIsNone(self.receipt()["native_returncode"])
        self.assertFalse((self.evidence / "native").exists())

    def test_existing_evidence_is_never_overwritten(self):
        self.evidence.mkdir()
        original = self.evidence / "receipt.json"
        original.write_bytes(b"preserved original run")
        with self.assertRaises(FileExistsError), patch.object(runner, "obtain_networks_inputs") as inputs:
            runner.main(self.args)
        inputs.assert_not_called()
        self.assertEqual(original.read_bytes(), b"preserved original run")

    def test_missing_eula_invalid_revision_and_unbounded_timeout_are_rejected(self):
        for arguments in (self.args[:-1], self.args + ["--revision", "main"],
                          self.args + ["--timeout", "0"], self.args + ["--timeout", "901"]):
            with self.subTest(arguments=arguments), contextlib.redirect_stderr(io.StringIO()):
                with self.assertRaises(SystemExit) as failure:
                    runner.main(arguments)
                self.assertEqual(failure.exception.code, 2)
        self.assertFalse(self.evidence.exists())

    @unittest.skipUnless(os.name == "posix", "CI runner owns a POSIX process group")
    def test_timeout_allows_original_finally_evidence_but_never_becomes_success(self):
        original = self.root / "original-child-receipt"
        program = (
            "import pathlib, sys, time\n"
            "try:\n"
            "    time.sleep(30)\n"
            "except KeyboardInterrupt:\n"
            "    pass\n"
            "finally:\n"
            "    pathlib.Path(sys.argv[1]).write_text('original interrupted child evidence')\n"
        )
        self.assertEqual(runner.run_native([sys.executable, "-c", program, str(original)], timeout=0.4, grace=2), 124)
        self.assertEqual(original.read_text(), "original interrupted child evidence")

    @unittest.skipUnless(os.name == "posix", "CI runner owns a POSIX process group")
    def test_timeout_kills_a_stalled_harness_and_its_descendant(self):
        descendant = self.root / "descendant.pid"
        program = (
            "import pathlib, signal, subprocess, sys, time\n"
            "signal.signal(signal.SIGINT, signal.SIG_IGN)\n"
            "child = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(30)'])\n"
            "pathlib.Path(sys.argv[1]).write_text(str(child.pid))\n"
            "time.sleep(30)\n"
        )
        self.assertEqual(runner.run_native([sys.executable, "-c", program, str(descendant)], timeout=0.4, grace=0.1), 124)
        pid = int(descendant.read_text())
        status = Path(f"/proc/{pid}/status")
        try:
            process_status = status.read_text()
        except FileNotFoundError:
            # Reaping may remove /proc between an existence check and a read.
            # An absent process is the expected fully reaped success case.
            pass
        else:
            # Linux may retain an already dead orphan briefly for init to reap.
            self.assertRegex(process_status, r"State:\s+[ZX]\b")

    def test_cli_and_package_import_are_independent_of_current_directory(self):
        for command in ([sys.executable, str(Path(runner.__file__)), "--help"],
                        [sys.executable, "-I", "-c",
                         "import sys; sys.path.insert(0, sys.argv[1]); "
                         "from scripts.run_networks_storage_native_ci import main; main(['--help'])", str(runner.ROOT)]):
            result = subprocess.run(command, cwd=self.root, capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertIn("--revision", result.stdout)

    def test_workflow_uses_same_run_product_exact_checkout_and_always_preserves_evidence(self):
        workflow = (runner.ROOT / ".github/workflows/unified-core-prototype.yml").read_text()
        job = workflow.split("\n  paper-networks-storage-roundtrip:\n", 1)[1]
        self.assertIn("needs: prototype-core", job)
        self.assertIn("timeout-minutes:", job)
        self.assertIn("ref: ${{ github.sha }}", job)
        self.assertIn("actions/download-artifact@v4", job)
        self.assertIn("name: SlimefunUnified-EXPERIMENTAL-NOT-PRODUCTION", job)
        self.assertIn('--revision "${{ github.sha }}"', job)
        self.assertIn("scripts/run_networks_storage_native_ci.py", job)
        self.assertIn("--accept-eula", job)
        self.assertIn("if: always()", job)
        self.assertIn("path: build/networks-storage-native-evidence", job)
        for forbidden in ("run-id:", "repository:", "continue-on-error:", "|| true", "--compile-only"):
            self.assertNotIn(forbidden, job)


if __name__ == "__main__":
    unittest.main()
