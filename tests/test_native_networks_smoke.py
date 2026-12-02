"""Receipt and real SQLite boundary tests; fixtures are not native runtime proof."""
import copy
from pathlib import Path
import sqlite3
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import native_networks_smoke as probe


class NetworksNativeReceiptTest(unittest.TestCase):
    def line(self, **changes):
        values = {"registered": "300", "enabled": "300", "duplicate-ids": "0", "identity-mismatches": "0",
                  "sentinels": "4/4", "closed": "false", "bound": "true", "guide-visible": "false",
                  "player-crafting": "false", "ids-sha256": "1" * 64, "world-count": "3",
                  "world-ids-sha256": "2" * 64}
        values.update(changes)
        return "[13:00:00 INFO]: Unified Networks registry: " + "; ".join(f"{k}={v}" for k, v in values.items())

    def phase(self):
        return {"modules": {"networksexp": probe.census(self.line()),
                            "infinityexpansion2": {"registered": 248, "enabled": 248, "mob-card-recipes": 88,
                                                   "ids-sha256": "3" * 64, "guide-visible": "false",
                                                   "player-crafting": "false"}},
                "database": {"path": "plugins/Networks/CargoStorageUnits.db", "quick_check": "ok",
                             "schema_sha256": "4" * 64, "table_rows": {"drawer": 0},
                             "config_path": "plugins/Networks/config.yml"}}

    def test_hidden_module_registration_is_accepted(self):
        fields = probe.census(self.line())
        self.assertEqual(300, fields["registered"])
        self.assertEqual(3, fields["world-count"])
        self.assertIsNone(probe.census("Readiness: READY\nRegistry: Finalized"))

    def test_incomplete_or_conflicting_registry_fails(self):
        for key, value in (("registered", "0"), ("enabled", "0"), ("enabled", "301"),
                           ("duplicate-ids", "1"), ("identity-mismatches", "-1"), ("sentinels", "3/4"),
                           ("bound", "false"), ("closed", "true"), ("ids-sha256", "bad"),
                           ("world-count", "0"), ("world-ids-sha256", "missing"), ("player-crafting", "unset")):
            with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                probe.census(self.line(**{key: value}))
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            probe.census(self.line() + "; registered=300")

    def test_restart_rejects_lost_items_changed_worlds_or_policy_unloading(self):
        before = self.phase()
        for module, key, value in (("networksexp", "registered", 299),
                                   ("networksexp", "world-ids-sha256", "5" * 64),
                                   ("networksexp", "world-count", 2),
                                   ("networksexp", "guide-visible", "true"),
                                   ("infinityexpansion2", "mob-card-recipes", 87)):
            after = copy.deepcopy(before)
            after["modules"][module][key] = value
            with self.subTest(module=module, key=key), self.assertRaises(RuntimeError):
                probe.compare_restart(before, after)

    def test_successful_toggle_changes_access_flags_only(self):
        before, after = self.phase(), self.phase()
        for fields in before["modules"].values():
            fields.update({"guide-visible": "true", "player-crafting": "true"})
        probe.compare_restart(before, after)
        after["database"]["table_rows"]["drawer"] = 1
        with self.assertRaisesRegex(RuntimeError, "table_rows"):
            probe.compare_restart(before, after)

    def test_missing_companion_ie2_census_cannot_pass(self):
        with self.assertRaisesRegex(ValueError, "infinityexpansion2"):
            probe.registration_pair(self.line(), False)

    def test_warning_level_failed_drain_is_not_accepted_as_clean_stop(self):
        self.assertTrue(probe.BAD_SHUTDOWN.search(
            "[13:00:00 WARN]: Networks database shutdown exceeded its drain deadline."))
        self.assertTrue(probe.ie2.BAD_LOG.search("[13:00:00 ERROR]: Failed to register events for class Runtime"))
        self.assertFalse(probe.BAD_SHUTDOWN.search("Waiting for 1 Networks database task(s) to finish."))

    def test_sqlite_receipt_uses_historical_path_and_does_not_change_rows(self):
        with tempfile.TemporaryDirectory() as scratch:
            root = Path(scratch)
            folder = root / "plugins/Networks"
            folder.mkdir(parents=True)
            (folder / "config.yml").write_text("database:\n  recovery-journal: true\n")
            database = folder / "CargoStorageUnits.db"
            with sqlite3.connect(database) as connection:
                connection.execute("CREATE TABLE drawer (id INTEGER PRIMARY KEY, amount INTEGER)")
                connection.execute("INSERT INTO drawer VALUES (1, 3000000000)")
            before = database.read_bytes()
            receipt = probe.database_receipt(root)
            self.assertEqual(receipt["table_rows"], {"drawer": 1})
            self.assertEqual(receipt["quick_check"], "ok")
            self.assertEqual(database.read_bytes(), before)
            with sqlite3.connect(database) as connection:
                self.assertEqual(connection.execute("SELECT amount FROM drawer").fetchone()[0], 3000000000)
            database.write_bytes(b"corrupted database fixture")
            with self.assertRaises(sqlite3.DatabaseError):
                probe.database_receipt(root)

    def test_missing_or_empty_database_is_not_a_pass(self):
        with tempfile.TemporaryDirectory() as scratch:
            root = Path(scratch)
            with self.assertRaisesRegex(RuntimeError, "historical database path"):
                probe.database_receipt(root)
            folder = root / "plugins/Networks"
            folder.mkdir(parents=True)
            with sqlite3.connect(folder / "CargoStorageUnits.db"):
                pass
            with self.assertRaisesRegex(RuntimeError, "schema was not created"):
                probe.database_receipt(root)


if __name__ == "__main__":
    unittest.main()
