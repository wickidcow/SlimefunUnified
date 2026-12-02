import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class Ie2CompileWrapperTest(unittest.TestCase):
    """Disposable orchestration fixtures; never compiler or gameplay evidence."""

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.project = self.root / "project"
        scripts = self.project / "scripts"
        scripts.mkdir(parents=True)
        for name in ("compile_ie2_probe.sh", "gradle_http_retry.py"):
            shutil.copyfile(ROOT / "scripts" / name, scripts / name)
        for name in ("prepare_ie2_compile.py", "check_excluded_source.py"):
            (scripts / name).write_text("# Orchestration fixture only.\n")
        pins = self.project / "upstream"
        pins.mkdir()
        for name in ("legacy-core.sha", "infinityexpansion2.sha"):
            (pins / name).write_text("a" * 40 + "\n")
        self.bin = self.root / "bin"
        self.bin.mkdir()
        self.argv = self.root / "invocation.json"
        self.work = self.root / "checkout-path.txt"
        gradle_body = '''#!/usr/bin/env python3
import json, os, sys
from pathlib import Path
Path(os.environ["IE2_WRAPPER_ARGV"]).write_text(json.dumps(sys.argv[1:]))
Path(os.environ["IE2_WRAPPER_CHECKOUT"]).write_text(str(Path.cwd()))
if os.environ["IE2_WRAPPER_MODE"] == "compiler-failure":
    print("FAILURE: Build failed with an exception.")
    print("* What went wrong:")
    print("Execution failed for task ':compileKotlin'.")
    print("> Compilation failed: orchestration fixture")
    print("BUILD FAILED in 1s")
    raise SystemExit(17)
print("BUILD SUCCESSFUL in 1s (orchestration fixture only)")
'''
        git = self.bin / "git"
        git.write_text('''#!/usr/bin/env python3
from pathlib import Path
import sys
args = sys.argv[1:]
if args[0] == "init":
    directory = Path(args[-1])
    directory.mkdir(parents=True)
    wrapper = directory / "gradlew"
    wrapper.write_text(''' + repr(gradle_body) + ''')
    wrapper.chmod(0o755)
elif "rev-parse" in args:
    print("a" * 40)
''')
        git.chmod(0o755)

    def run_probe(self, mode):
        env = os.environ.copy()
        env.update(PATH=str(self.bin) + os.pathsep + env["PATH"],
                   IE2_WRAPPER_ARGV=str(self.argv), IE2_WRAPPER_CHECKOUT=str(self.work),
                   IE2_WRAPPER_MODE=mode)
        result = subprocess.run(["bash", str(self.project / "scripts/compile_ie2_probe.sh")],
                                env=env, capture_output=True, text=True, timeout=15)
        logs = list((self.project / "build/gradle-attempts/ie2").glob("gradle-*/attempt-*.log"))
        self.assertEqual(len(logs), 1, result.stdout + result.stderr)
        self.assertIn("[gradle-http-retry] attempt 1/3", result.stderr)
        self.assertFalse(Path(self.work.read_text()).exists(), "Disposable checkout was not removed")
        return result, logs[0].read_text()

    def test_success_preserves_command_and_log_after_checkout_cleanup(self):
        result, log = self.run_probe("success")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(self.argv.read_text()),
                         ["--no-daemon", "-PpaperApiVersion=26.3.build.+", "compileKotlin", "compileJava"])
        self.assertIn("BUILD SUCCESSFUL in 1s (orchestration fixture only)", log)

    def test_compiler_failure_is_not_retried_or_hidden(self):
        result, log = self.run_probe("compiler-failure")
        self.assertEqual(result.returncode, 17, result.stdout + result.stderr)
        self.assertIn("Compilation failed: orchestration fixture", log)
        self.assertNotIn("BUILD SUCCESSFUL", log)


if __name__ == "__main__":
    unittest.main()
