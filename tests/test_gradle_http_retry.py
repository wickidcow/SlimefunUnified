"""Observed Gradle HTTP chains and real child-process behavior; no Gradle/network runs."""
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import gradle_http_retry as retry


# These are the two reported PR82 failure forms, with their causal indentation.
CENTRAL_429 = """FAILURE: Build failed with an exception.

* What went wrong:
A problem occurred configuring root project 'Slimefun'.
> Could not resolve all artifacts for configuration 'classpath'.
   > Could not resolve org.jetbrains.kotlin:kotlin-gradle-plugin:2.3.21.
     Required by:
         buildscript of root project 'Slimefun'
      > Could not resolve org.jetbrains.kotlin:kotlin-gradle-plugin:2.3.21.
         > Could not parse POM https://plugins.gradle.org/m2/org/jetbrains/kotlin/kotlin-gradle-plugin/2.3.21/kotlin-gradle-plugin-2.3.21.pom
Configuration cache entry stored.
            > Could not resolve org.jetbrains.kotlin:kotlin-gradle-plugins-bom:2.3.21.
               > Could not resolve org.jetbrains.kotlin:kotlin-gradle-plugins-bom:2.3.21.
                  > Could not get resource 'https://plugins.gradle.org/m2/org/jetbrains/kotlin/kotlin-gradle-plugins-bom/2.3.21/kotlin-gradle-plugins-bom-2.3.21.pom'.
                     > Could not GET 'https://repo.maven.apache.org/maven2/org/jetbrains/kotlin/kotlin-gradle-plugins-bom/2.3.21/kotlin-gradle-plugins-bom-2.3.21.pom'.
                        > Received status code 429 from server: Too Many Requests
> There are 3 more failures with identical causes.

* Try:
> Run with --stacktrace option to get the stack trace.

BUILD FAILED in 31s
"""
PAPER_502 = """FAILURE: Build failed with an exception.

* What went wrong:
Configuration cache state could not be cached: field `provider` of task `:compileKotlin`: error writing value of type 'org.gradle.api.internal.provider.DefaultProvider'
> Could not resolve all files for configuration ':compileClasspath'.
   > Could not resolve io.papermc.paper:paper-api:26.3.build.+.
     Required by:
         root project 'Slimefun'
      > Could not resolve io.papermc.paper:paper-api:26.3.build.273-stable.
         > Could not get resource 'https://repo.papermc.io/repository/maven-public/io/papermc/paper/paper-api/26.3.build.273-stable/paper-api-26.3.build.273-stable.module'.
            > Could not GET 'https://repo.papermc.io/repository/maven-public/io/papermc/paper/paper-api/26.3.build.273-stable/paper-api-26.3.build.273-stable.module'.
               > Received status code 502 from server: Bad Gateway

* Try:
> Run with --stacktrace option to get the stack trace.

BUILD FAILED in 1m 37s
"""
COMPILE_FAILURE = """FAILURE: Build failed with an exception.
* What went wrong:
Execution failed for task ':compileJava'.
> Compilation failed; see the compiler output below.
* Try:
> Check your code.
BUILD FAILED in 2s
"""


class ClassificationTests(unittest.TestCase):
    def test_observed_central_bom_redirect_429(self):
        result = retry.classify(CENTRAL_429)
        self.assertTrue(result.retryable, result.reason)
        self.assertEqual(result.statuses, (429,))

    def test_observed_paper_module_502_under_cache_wrapper(self):
        result = retry.classify(PAPER_502)
        self.assertTrue(result.retryable, result.reason)
        self.assertEqual(result.statuses, (502,))

    def test_observed_kotlin_task_context_with_registered_plugin_suffix(self):
        previous = next(line for line in PAPER_502.splitlines() if line.startswith("Configuration cache state"))
        context = "Execution failed for task ':compileKotlin' (registered by plugin 'org.jetbrains.kotlin.jvm')."
        result = retry.classify(PAPER_502.replace(previous, context))
        self.assertTrue(result.retryable, result.reason)
        self.assertEqual(result.statuses, (502,))
        self.assertFalse(retry.classify(PAPER_502.replace(previous, context.replace("registered by plugin", "unknown wrapper"))).retryable)

    def test_allowed_statuses_and_inline_head_message(self):
        for status in (429, 500, 502, 503, 504):
            with self.subTest(status=status):
                text = PAPER_502.replace("Could not GET", "Could not HEAD")
                text = text.replace(".module'.\n               > Received", ".module'. Received")
                text = text.replace("502 from server", f"{status} from server")
                self.assertTrue(retry.classify(text).retryable)

    def test_same_indent_split_status_and_ansi_are_supported(self):
        text = PAPER_502.replace("               > Received", "            > Received")
        self.assertTrue(retry.classify("\x1b[31m" + text + "\x1b[0m").retryable)

    def test_other_http_codes_and_network_unreachable_do_not_retry(self):
        for status in (400, 401, 403, 404, 408, 501):
            with self.subTest(status=status):
                self.assertFalse(retry.classify(PAPER_502.replace("502 from server", f"{status} from server")).retryable)
        text = PAPER_502.replace("Received status code 502 from server: Bad Gateway", "Network is unreachable")
        self.assertFalse(retry.classify(text).retryable)

    def test_post_and_status_without_a_request_do_not_retry(self):
        self.assertFalse(retry.classify(PAPER_502.replace("Could not GET", "Could not POST")).retryable)
        text = "\n".join(line for line in PAPER_502.splitlines() if "Could not GET" not in line)
        self.assertFalse(retry.classify(text).retryable)

    def test_no_resolve_ancestor_or_complete_gradle_report(self):
        self.assertFalse(retry.classify("HTTP GET received 503 from server\n").retryable)
        self.assertFalse(retry.classify(PAPER_502.replace("BUILD FAILED in 1m 37s", "")).retryable)
        text = PAPER_502.replace("Could not resolve", "Could not inspect")
        self.assertFalse(retry.classify(text).retryable)

    def test_compile_test_provenance_and_checksum_failures_are_not_retryable(self):
        for message in (
            "Compilation failed; see the compiler output.",
            "There were failing tests. See the report.",
            "Networks source staging rejected: source differs from the reviewed bytes",
            "MobDrops staged-source verification rejected: missing original license",
            "Dependency verification failed for configuration ':compileClasspath'",
            "SHA256 checksum mismatch: expected pinned bytes",
            "Provenance receipt changed after staging",
        ):
            with self.subTest(message=message):
                # A secondary dependency error must not conceal a failed gate.
                self.assertFalse(retry.classify(message + "\n" + PAPER_502).retryable)

    def test_independent_cache_serialization_failure_is_not_retryable(self):
        text = PAPER_502.replace(
            "* Try:",
            "> Cannot serialize Gradle script object references as these are not supported with the configuration cache.\n* Try:")
        self.assertFalse(retry.classify(text).retryable)

    def test_each_dependency_branch_requires_its_own_transient_terminal(self):
        text = PAPER_502.replace("* Try:", "   > Could not resolve another:artifact:1.0.\n* Try:")
        self.assertFalse(retry.classify(text).retryable)

    def test_mixed_gradle_failure_sections_are_not_retryable(self):
        first = PAPER_502.split("* What went wrong:\n", 1)[1].split("* Try:", 1)[0]
        second = "Execution failed for task ':test'.\n> AssertionError: expected 42 but got 503.\n"
        text = ("FAILURE: Build completed with 2 failures.\n* What went wrong:\n" + first
                + "* Try:\n=====\n* What went wrong:\n" + second + "* Try:\nBUILD FAILED in 3s\n")
        self.assertFalse(retry.classify(text).retryable)

    def test_unrelated_http_text_does_not_make_a_test_failure_retryable(self):
        text = COMPILE_FAILURE.replace("Compilation failed; see the compiler output below.",
            "Test assertion failed: Could not GET 'https://example.test/fixture'. Received status code 503 from server: fixture")
        self.assertFalse(retry.classify(text).retryable)


class ProcessTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.logs = self.root / "attempt logs"
        self.counter = self.root / "counter"
        self.output = io.BytesIO()
        self.messages = io.StringIO()
        self.delays = []

    def command(self, records):
        payload = self.root / "responses.json"
        payload.write_text(json.dumps(records))
        program = self.root / "child.py"
        program.write_text('''import json, pathlib, sys
counter, payload = map(pathlib.Path, sys.argv[1:3])
index = int(counter.read_text()) if counter.exists() else 0
counter.write_text(str(index + 1))
record = json.loads(payload.read_text())[index]
sys.stdout.write(record[0]); sys.stdout.flush()
sys.stderr.write("child-stderr\\n"); sys.stderr.flush()
raise SystemExit(record[1])
''')
        return [sys.executable, str(program), str(self.counter), str(payload)]

    def run_child(self, records, **options):
        return retry.run(self.command(records), self.logs, output=self.output, messages=self.messages,
                         sleep=self.delays.append, **options)

    def log_files(self):
        return sorted(self.logs.glob("gradle-*/attempt-*.log"))

    def test_transient_then_success_streams_and_preserves_both_attempt_logs(self):
        status = self.run_child([(CENTRAL_429, 17), ("BUILD SUCCESSFUL\n", 0)])
        self.assertEqual(status, 0)
        self.assertEqual(self.counter.read_text(), "2")
        self.assertEqual(self.delays, [5.0])
        logs = self.log_files()
        self.assertEqual(len(logs), 2)
        self.assertEqual(logs[0].read_text(), CENTRAL_429 + "child-stderr\n")
        self.assertEqual(logs[1].read_text(), "BUILD SUCCESSFUL\nchild-stderr\n")
        self.assertEqual(self.output.getvalue(), b"".join(path.read_bytes() for path in logs))

    def test_exhausted_attempts_preserve_last_child_status_and_bound_backoff(self):
        status = self.run_child([(PAPER_502, 17), (PAPER_502, 29), (PAPER_502, 47)], backoff=10)
        self.assertEqual(status, 47)
        self.assertEqual(self.counter.read_text(), "3")
        self.assertEqual(self.delays, [10, 10])
        self.assertEqual(len(self.log_files()), 3)

    def test_nonretryable_failure_after_retry_stops_immediately(self):
        status = self.run_child([(PAPER_502, 17), (COMPILE_FAILURE, 43)])
        self.assertEqual(status, 43)
        self.assertEqual(self.counter.read_text(), "2")
        self.assertEqual(self.delays, [5.0])

    def test_nonretryable_first_failure_preserves_status(self):
        self.assertEqual(self.run_child([(COMPILE_FAILURE, 71)]), 71)
        self.assertEqual(self.counter.read_text(), "1")
        self.assertEqual(self.delays, [])

    def test_success_does_not_retry_http_text(self):
        self.assertEqual(self.run_child([(PAPER_502, 0)]), 0)
        self.assertEqual(self.counter.read_text(), "1")
        self.assertEqual(self.delays, [])

    def test_single_attempt_limit_and_invalid_limits(self):
        self.assertEqual(self.run_child([(PAPER_502, 27)], attempts=1), 27)
        for options in ({"attempts": 0}, {"attempts": 4}, {"backoff": -1}, {"backoff": 11},
                        {"backoff": float("nan")}, {"backoff": float("inf")}):
            with self.subTest(options=options), self.assertRaises(ValueError):
                retry.run([sys.executable], self.logs, **options)
        self.assertEqual(self.counter.read_text(), "1")

    def test_log_directories_are_unique_and_old_attempts_are_not_overwritten(self):
        command = [sys.executable, "-c", "print('success')"]
        for _ in range(2):
            self.assertEqual(retry.run(command, self.logs, output=self.output, messages=self.messages), 0)
        self.assertEqual(len(self.log_files()), 2)
        self.assertEqual(len({path.parent for path in self.log_files()}), 2)

    def test_raw_output_is_streamed_before_child_exit(self):
        release = self.root / "release"
        class ReleasingOutput(io.BytesIO):
            def write(inner, data):
                count = super().write(data)
                if b"partial-output" in inner.getvalue():
                    release.write_text("continue")
                return count
        output = ReleasingOutput()
        child = '''import os,pathlib,sys,time
release=pathlib.Path(sys.argv[1])
os.write(1,b"partial-output")
deadline=time.monotonic()+2
while not release.exists() and time.monotonic()<deadline: time.sleep(0.01)
if not release.exists(): raise SystemExit(88)
os.write(2,b"\\xff stderr\\n")
'''
        log = self.root / "stream.log"
        status = retry.run_attempt([sys.executable, "-c", child, str(release)], log, output)
        self.assertEqual(status, 0)
        self.assertEqual(log.read_bytes(), b"partial-output\xff stderr\n")
        self.assertEqual(log.read_bytes(), output.getvalue())

    @unittest.skipUnless(os.name == "posix", "POSIX child signal status")
    def test_signalled_child_is_not_retried(self):
        status = retry.run([sys.executable, "-c", "import os,signal; os.kill(os.getpid(),signal.SIGTERM)"],
                           self.logs, output=self.output, messages=self.messages, sleep=self.delays.append)
        self.assertEqual(status, 143)
        self.assertEqual(len(self.log_files()), 1)
        self.assertEqual(self.delays, [])

    def test_cli_forwards_literal_arguments_without_a_shell(self):
        literal = "argument with spaces; $(must-stay-literal)"
        command = [sys.executable, str(ROOT / "scripts/gradle_http_retry.py"), "--log-dir", str(self.logs),
                   "--backoff-seconds", "0", "--", sys.executable, "-c", "import sys; print(sys.argv[1]); sys.exit(37)", literal]
        result = subprocess.run(command, capture_output=True)
        self.assertEqual(result.returncode, 37)
        self.assertEqual(result.stdout, (literal + "\n").encode())
        self.assertEqual(len(self.log_files()), 1)


if __name__ == "__main__":
    unittest.main()
