"""Reject incomplete registration receipts; fixtures are not native runtime evidence."""
import importlib.util
from pathlib import Path
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts/native_ie2_smoke.py"
spec = importlib.util.spec_from_file_location("native_ie2_smoke", SCRIPT)
probe = importlib.util.module_from_spec(spec)
spec.loader.exec_module(probe)


class NativeReceiptTest(unittest.TestCase):
    def sample(self, **changes):
        values = {"registered": "200", "enabled": "200", "duplicate-ids": "0", "identity-mismatches": "0",
                  "sentinels": "4/4", "closed": "false", "bound": "true", "guide-visible": "false",
                  "player-crafting": "false", "mob-card-recipes": "40", "mob-card-duplicates": "0",
                  "mob-card-missing": "0", "mob-card-disabled": "0", "mob-card-invalid": "0",
                  "ids-sha256": "0" * 64}
        values.update(changes)
        return "[Server thread/INFO]: Unified IE2 registry: " + "; ".join(f"{key}={value}" for key, value in values.items())

    def test_hidden_policy_does_not_invalidate_registration_receipt(self):
        self.assertEqual(200, probe.census(self.sample())["registered"])

    def test_duplicate_missing_disabled_or_malformed_cards_fail(self):
        for field in ("mob-card-duplicates", "mob-card-missing", "mob-card-disabled", "mob-card-invalid"):
            with self.subTest(field=field), self.assertRaises(ValueError):
                probe.census(self.sample(**{field: "1"}))

    def test_incomplete_or_conflicting_registration_fails(self):
        for field, value in (("registered", "0"), ("enabled", "0"), ("duplicate-ids", "1"),
                             ("identity-mismatches", "1"), ("sentinels", "3/4"), ("bound", "false"),
                             ("closed", "true"), ("mob-card-recipes", "0"), ("ids-sha256", "bad")):
            with self.subTest(field=field), self.assertRaises(ValueError):
                probe.census(self.sample(**{field: value}))

    def test_health_errors_are_not_hidden_by_ready_text(self):
        self.assertTrue(probe.BAD_LOG.search('[Server thread/ERROR]: Item "test" has caused an Error!'))
        self.assertTrue(probe.BAD_LOG.search('[17:32:32 ERROR]: Failed to register events for class IntegrationService'))
        self.assertFalse(probe.BAD_LOG.search('[17:32:32 WARN]: Optional plugin was not found'))
        self.assertIsNone(probe.census("Readiness: READY\nRegistry: Finalized"))

    def test_native_version_requires_matching_server_and_api(self):
        line = ('This server is running Paper version 26.3-273-main@f9a9898 '
                '(2026-12-01T09:41:35Z) (Implementing API version 26.3.build.273-stable)')
        self.assertTrue(probe.PAPER_VERSION.search(line))
        for invalid in (line.replace('Paper', 'Purpur'), line.replace('26.3-273', '26.2-273'),
                        line.replace('26.3.build', '26.2.build'), 'Paper (MC: 26.3)'):
            with self.subTest(invalid=invalid):
                self.assertFalse(probe.PAPER_VERSION.search(invalid))


if __name__ == "__main__":
    unittest.main()
