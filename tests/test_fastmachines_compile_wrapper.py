import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class FastMachinesWrapperTest(unittest.TestCase):
    """Test orchestration with disposable fake commands, never gameplay or compilation."""

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.project = self.root / "project"
        self.work = self.root / "work"
        scripts = self.project / "scripts"
        scripts.mkdir(parents=True)
        for name in ("compile_fastmachines_probe.sh", "gradle_http_retry.py"):
            shutil.copy(ROOT / "scripts" / name, scripts / name)
        for name in ("prepare_ie2_compile.py", "prepare_fastmachines_compile.py", "check_excluded_source.py"):
            (scripts / name).write_text("# Orchestration fixture only.\n")
        (self.project / "upstream").mkdir()
        for name in ("legacy-core.sha", "infinityexpansion2.sha", "fastmachines.sha"):
            (self.project / "upstream" / name).write_text("a" * 40 + "\n")
        self.bin = self.root / "bin"
        self.bin.mkdir()
        self.command("git", '''from pathlib import Path
import sys
args = sys.argv[1:]
if args[0] == "init":
    Path(args[-1]).mkdir(parents=True)
elif "rev-parse" in args:
    print("a" * 40)
''')
        self.gradle = self.command("gradle-fixture", '''import json, os
from pathlib import Path
import sys
Path("invocation.json").write_text(json.dumps(sys.argv[1:]))
receipt = Path(".unified-fastmachines/build/reports/fastmachines/compile-receipt.json")
receipt.parent.mkdir(parents=True)
if os.environ["WRAPPER_TEST_MODE"] != "missing":
    receipt.write_text('{"fixture":"not compiler evidence"}\\n')
if os.environ["WRAPPER_TEST_MODE"] == "failed":
    print("FAILURE: Build failed with an exception.")
    print("* What went wrong:")
    print("Execution failed for task ':unifiedFastMachinesCompile:compileKotlin'.")
    print("> Compilation failed; receipt invalid")
    print("BUILD FAILED in 1s")
    raise SystemExit(17)
print("BUILD SUCCESSFUL in 1s (orchestration fixture only)")
''')

    def command(self, name, body):
        path = self.bin / name
        path.write_text("#!/usr/bin/env python3\n" + body)
        path.chmod(0o755)
        return path

    def run_probe(self, mode):
        environment = os.environ.copy()
        environment.update(PATH=str(self.bin) + os.pathsep + environment["PATH"],
                           FASTMACHINES_PROBE_WORK_DIR=str(self.work),
                           FASTMACHINES_GRADLE_BIN=str(self.gradle),
                           FASTMACHINES_PROBE_OFFLINE="1", WRAPPER_TEST_MODE=mode)
        result = subprocess.run(["bash", str(self.project / "scripts/compile_fastmachines_probe.sh")],
                                env=environment, capture_output=True, text=True, timeout=15)
        logs = list((self.project / "build/gradle-attempts/fastmachines").glob("gradle-*/attempt-*.log"))
        self.assertEqual(len(logs), 1, result.stdout + result.stderr)
        self.assertIn("[gradle-http-retry] attempt 1/3", result.stderr)
        return result, logs[0].read_text()

    def test_success_keeps_receipt_and_exact_attempt_log(self):
        result, log = self.run_probe("success")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("orchestration fixture only", log)
        self.assertTrue((self.work / "core/.unified-fastmachines/build/reports/fastmachines/compile-receipt.json").is_file())
        args = json.loads((self.work / "core/invocation.json").read_text())
        self.assertIn("--offline", args)
        self.assertIn("--max-workers=2", args)
        self.assertIn(":unifiedFastMachinesCompile:writeFastMachinesCompileReceipt", args)

    def test_compiler_failure_is_not_retried_and_removes_early_receipt(self):
        result, log = self.run_probe("failed")
        self.assertEqual(result.returncode, 17, result.stderr)
        self.assertIn("Compilation failed; receipt invalid", log)
        self.assertNotIn("compilation/allocation tests passed", result.stdout)
        self.assertFalse((self.work / "core/.unified-fastmachines/build/reports/fastmachines/compile-receipt.json").exists())

    def test_zero_exit_without_receipt_is_still_failure_and_keeps_log(self):
        result, log = self.run_probe("missing")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("BUILD SUCCESSFUL", log)
        self.assertNotIn("compilation/allocation tests passed", result.stdout)


if __name__ == "__main__":
    unittest.main()
