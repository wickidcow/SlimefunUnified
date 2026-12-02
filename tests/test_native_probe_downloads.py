import hashlib
import io
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import urllib.error

from scripts.run_mobdrops_native_ci import obtain_input


class NativeProbeInputTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.data = b"provided compiler fixture, never native evidence"
        self.record = {"name": "api.jar", "url": "https://repo.maven.apache.org/maven2/api.jar",
                       "sha256": hashlib.sha256(self.data).hexdigest()}

    def tearDown(self):
        self.temp.cleanup()

    def test_retry_transient_download_but_still_verify_exact_bytes(self):
        failure = urllib.error.HTTPError(self.record["url"], 429, "retry", {}, None)
        with patch("scripts.run_mobdrops_native_ci.urllib.request.urlopen",
                   side_effect=[failure, io.BytesIO(self.data)]) as fetch, \
                patch("scripts.run_mobdrops_native_ci.time.sleep"):
            result = obtain_input(self.root, self.record)
        self.assertEqual(fetch.call_count, 2)
        self.assertEqual(result.read_bytes(), self.data)
        self.assertFalse((self.root / "api.jar.part").exists())

    def test_hash_mismatch_fails_without_publishing_or_retrying(self):
        (self.root / "api.jar").write_bytes(b"stale invalid cache")
        with patch("scripts.run_mobdrops_native_ci.urllib.request.urlopen",
                   return_value=io.BytesIO(b"unreviewed replacement")) as fetch:
            with self.assertRaisesRegex(ValueError, "SHA-256 mismatch"):
                obtain_input(self.root, self.record)
        self.assertEqual(fetch.call_count, 1)
        self.assertFalse((self.root / "api.jar").exists())
        self.assertFalse((self.root / "api.jar.part").exists())

    def test_nontransient_download_failure_is_not_retried(self):
        failure = urllib.error.HTTPError(self.record["url"], 404, "missing", {}, None)
        with patch("scripts.run_mobdrops_native_ci.urllib.request.urlopen", side_effect=failure) as fetch:
            with self.assertRaises(urllib.error.HTTPError):
                obtain_input(self.root, self.record)
        self.assertEqual(fetch.call_count, 1)

    def test_verified_cached_bytes_do_not_need_network(self):
        (self.root / "api.jar").write_bytes(self.data)
        with patch("scripts.run_mobdrops_native_ci.urllib.request.urlopen") as fetch:
            self.assertEqual(obtain_input(self.root, self.record).read_bytes(), self.data)
        fetch.assert_not_called()

    def test_target_symlink_is_never_followed(self):
        outside = self.root / "outside"
        outside.write_bytes(b"untouched")
        (self.root / "api.jar").symlink_to(outside)
        with self.assertRaisesRegex(ValueError, "symlink"):
            obtain_input(self.root, self.record)
        self.assertEqual(outside.read_bytes(), b"untouched")


if __name__ == "__main__":
    unittest.main()
