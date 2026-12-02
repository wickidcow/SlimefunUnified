"""Adversarial observer-receipt tests; these are not native/gameplay evidence."""
import base64
import gzip
import hashlib
import hashlib
import json
from pathlib import Path
import sqlite3
import struct
import sys
import tempfile
import unittest
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import native_ie2_storage_smoke as probe


class IE2StorageReceiptTests(unittest.TestCase):
    TOKEN = "a" * 32
    NONCE = "b" * 32
    WORLD = "e1228d49-cecb-4e7b-ae20-c12b7c00889a"

    @staticmethod
    def nbt(label, amount=1, reversed_keys=False):
        def string(value):
            data = value.encode()
            return struct.pack(">H", len(data)) + data
        fields = [b"\x08" + string("identity") + string(label),
                  b"\x03" + string("count") + struct.pack(">i", amount)]
        if reversed_keys:
            fields.reverse()
        return base64.b64encode(gzip.compress(b"\x0a\x00\x00" + b"".join(fields) + b"\x00", mtime=0)).decode()

    def snapshot(self):
        inventory = [None] * 27
        for slot, amount in ((18, 7), (19, 19), (20, 23), (21, 1)):
            inventory[slot] = self.nbt("world-item-" + str(slot), amount)
        return {
            "world_uuid": self.WORLD, "world_name": "unified_ie2_storage_" + self.TOKEN,
            "slimefun_id": "IE_STORAGE_UNIT_1", "stored_item_id": "IE_MAGSTEEL", "block_material": "OAK_LOG",
            "machine_location": [self.WORLD, 8, 304, 8], "chest_location": [self.WORLD, 10, 304, 8],
            "capacity": 1024, "stored_amount": 37, "ledger_amount": "37", "ledger_void_excess": "false",
            "void_excess": False, "blocked_transfer": False, "total_machine_stock": 101,
            "input_slot": 10, "output_slot": 16, "cache_template_base64": self.nbt("stored"),
            "physical_input_base64": None, "physical_output_base64": self.nbt("stored", 64),
            "world_inventory": inventory,
        }

    def record(self, action="capture"):
        return {"schema": 1, "nonce": self.NONCE, "action": action, "fixture_token": self.TOKEN,
                "minecraft": "26.3", "ok": True, "status": "READY", "bound": True,
                "guide_visible": False, "player_crafting": False, "snapshot": self.snapshot(),
                "raw_display_template_base64": self.nbt("display"),
                "item_equality": {group: [{"entry": entry, "equals": True, "similar": True,
                                           "meta_equals": True, "bytes_equal": True} for entry in entries]
                                  for group, entries in (("world_inventory", [f"slot-{i}" for i in range(27)]),
                                                         ("machine_items", probe.ITEM_FIELDS))}}

    def parse(self, record, action="capture"):
        return probe.parse_response(probe.PREFIX + json.dumps(record), self.NONCE, action, self.TOKEN)

    def test_complete_receipt_and_roundtrip(self):
        before, after = self.record(), self.record("inspect")
        self.assertEqual(self.parse(before), before)
        self.assertEqual(self.parse(after, "inspect"), after)
        probe.compare_roundtrip(before, after)

    def test_all_quantities_ledgers_and_world_identity_are_required(self):
        mutations = [lambda r: r.update(stored_amount=38), lambda r: r.update(total_machine_stock=102),
                     lambda r: r.update(ledger_amount="36"), lambda r: r.update(ledger_void_excess="true"),
                     lambda r: r.update(capacity=6400), lambda r: r.update(stored_item_id="MAGSTEEL"),
                     lambda r: r.update(slimefun_id="IE_STORAGE_UNIT_2"), lambda r: r.update(blocked_transfer=True),
                     lambda r: r.update(world_uuid="b18db143-dc72-4b59-afad-9ce891109430"),
                     lambda r: r.update(physical_input_base64=self.nbt("unconsumed", 1)),
                     lambda r: r["world_inventory"].__setitem__(0, self.nbt("undebited", 37)),
                     lambda r: r["world_inventory"].__setitem__(20, None)]
        for change in mutations:
            with self.subTest(change=change), self.assertRaises(ValueError):
                row = self.record()
                change(row["snapshot"])
                self.parse(row)

    def test_complete_typed_nbt_detects_quantity_and_metadata_change(self):
        for field in ("cache_template_base64", "physical_output_base64", "world_inventory"):
            for value in (self.nbt("different-name-lore-pdc"), self.nbt("stored", 65)):
                before, after = self.record(), self.record("inspect")
                if field == "world_inventory":
                    after["snapshot"][field][18] = value
                else:
                    after["snapshot"][field] = value
                with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                    probe.compare_roundtrip(before, after)

    def test_compound_order_only_is_not_item_identity(self):
        before, after = self.record(), self.record("inspect")
        after["snapshot"]["cache_template_base64"] = self.nbt("stored", reversed_keys=True)
        self.assertNotEqual(before["snapshot"]["cache_template_base64"], after["snapshot"]["cache_template_base64"])
        probe.compare_roundtrip(before, after)

    def test_actual_equality_and_raw_evidence_cannot_be_omitted(self):
        for mutation in (lambda r: r.pop("raw_display_template_base64"),
                         lambda r: r["item_equality"]["machine_items"].pop(),
                         lambda r: r["item_equality"]["world_inventory"][18].update(meta_equals=False),
                         lambda r: r["item_equality"]["machine_items"][0].update(equals=False),
                         lambda r: r["item_equality"]["world_inventory"].append(r["item_equality"]["world_inventory"][0])):
            row = self.record()
            mutation(row)
            with self.assertRaises(ValueError):
                self.parse(row)

    def test_nonce_duplicate_fields_failure_and_policies_fail_closed(self):
        line = probe.PREFIX + json.dumps(self.record())
        for text in (line + "\n" + line, line.replace(self.NONCE, "c" * 32),
                     line.replace('"ok": true', '"ok": true, "ok": true'),
                     line.replace('"ok": true', '"ok": false'),
                     line.replace('"guide_visible": false', '"guide_visible": true'),
                     line.replace('"player_crafting": false', '"player_crafting": true')):
            with self.assertRaises(ValueError):
                probe.parse_response(text, self.NONCE, "capture", self.TOKEN)

    def test_only_ordered_fresh_phases_and_bounded_wait_states_are_accepted(self):
        for action, status in (("seed", "SEEDED"), ("advance", "ADVANCED")):
            row = self.record(action)
            row.update(status=status)
            self.assertEqual(self.parse(row, action), row)
        for action, status in (("inspect", "WAITING_FOR_RUNTIME_LOAD"), ("advance", "WAITING_FOR_TICK"),
                               ("capture", "WAITING_FOR_TICK")):
            row = self.record(action)
            row.update(status=status)
            self.assertIsNone(self.parse(row, action))
        for action, status in (("seed", "WAITING_FOR_RUNTIME_LOAD"), ("inspect", "WAITING_FOR_TICK"),
                               ("capture", "ADVANCED"), ("advance", "READY")):
            row = self.record(action)
            row.update(status=status)
            with self.assertRaises(ValueError):
                self.parse(row, action)
        with self.assertRaises(ValueError):
            probe.compare_roundtrip(self.record("inspect"), self.record())
        with self.assertRaises(ValueError):
            after = self.record("inspect")
            after["fixture_token"] = "c" * 32
            probe.compare_roundtrip(self.record(), after)

    def test_missing_or_corrupt_physical_persistence_is_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            region = root / ("unified_ie2_storage_" + self.TOKEN) / "region"
            region.mkdir(parents=True)
            (region / "r.0.0.mca").write_bytes(b"unit-test-file-presence-only")
            with self.assertRaises(ValueError):
                probe.persistence_files(root)
            storage = root / "data-storage/Slimefun"
            storage.mkdir(parents=True)
            (storage / ".clean-shutdown").write_text("fixture")
            (storage / "block-storage.db").write_bytes(b"corrupt")
            with self.assertRaises(sqlite3.DatabaseError):
                probe.persistence_files(root)
            (storage / "block-storage.db").unlink()
            with sqlite3.connect(storage / "block-storage.db") as database:
                database.execute("CREATE TABLE fixture (id INTEGER)")
            saved = probe.persistence_files(root)
            self.assertEqual(saved["data-storage/Slimefun/block-storage.db"]["quick_check"], "ok")
            (storage / ".clean-shutdown").unlink()
            with self.assertRaises(ValueError):
                probe.persistence_files(root)

    def test_optional_mojang_cache_is_bound_to_launcher_hash_and_identity(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            source = root / "official.jar"
            source.write_bytes(b"unit-test-cache-validation-only")
            digest = hashlib.sha256(source.read_bytes()).hexdigest()
            launcher = root / "launcher.jar"
            url = "https://piston-data.mojang.com/v1/objects/" + "a" * 40 + "/server.jar"
            with zipfile.ZipFile(launcher, "w") as archive:
                archive.writestr("META-INF/download-context", digest + "\t" + url + "\tmojang_26.3.jar")
            target = root / "new-server"
            target.mkdir()
            receipt = probe.seed_mojang_cache(launcher, source, target)
            self.assertEqual(receipt["sha256"], digest)
            self.assertEqual((target / "cache/mojang_26.3.jar").read_bytes(), source.read_bytes())
            source.write_bytes(b"changed")
            with self.assertRaises(ValueError):
                probe.seed_mojang_cache(launcher, source, root / "must-not-exist")
            self.assertFalse((root / "must-not-exist").exists())
            source.write_bytes(b"unit-test-cache-validation-only")
            with zipfile.ZipFile(launcher, "w") as archive:
                archive.writestr("META-INF/download-context", digest + "\t" + url + "\t../wrong.jar")
            with self.assertRaises(ValueError):
                probe.seed_mojang_cache(launcher, source, root / "must-not-exist")


class PreservedIE2StorageEvidenceTests(unittest.TestCase):
    def test_original_attempts_raw_bytes_and_exact_artifact_binding_stay_honest(self):
        root = ROOT / "test-probes/ie2-storage/evidence"
        index = json.loads((root / "evidence-index.json").read_bytes())
        self.assertEqual(len(index["files"]), 46)
        self.assertEqual({str(path.relative_to(root)) for path in root.rglob("*") if path.is_file()},
                         set(index["files"]) | {"evidence-index.json"})
        for relative, record in index["files"].items():
            path = root / relative
            self.assertFalse(path.is_symlink())
            raw = path.read_bytes()
            self.assertEqual(len(raw), record["bytes"], relative)
            self.assertEqual(hashlib.sha256(raw).hexdigest(), record["sha256"], relative)
            if "uncompressed_sha256" in record:
                unpacked = gzip.decompress(raw)
                self.assertEqual(len(unpacked), record["uncompressed_bytes"], relative)
                self.assertEqual(hashlib.sha256(unpacked).hexdigest(), record["uncompressed_sha256"], relative)
        binding = json.loads((root / "artifact-binding.json").read_bytes())
        artifact = json.loads((root / "artifact-provenance.json").read_bytes())
        self.assertEqual(binding["artifact_id"], artifact["id"])
        self.assertEqual(binding["workflow_run_id"], artifact["workflow_run"]["id"])
        self.assertEqual("sha256:" + binding["zip_sha256"], artifact["digest"])
        self.assertEqual(binding["actual_revision"], artifact["workflow_run"]["head_sha"])
        self.assertIs(binding["runtime_qualified"], False)
        folder = root / "paper-26.3-storage-world-roundtrip"
        raw = (folder / "receipt.json").read_bytes()
        self.assertEqual(hashlib.sha256(raw).hexdigest(),
                         "76fefe6d80e76994b868575091a91a72f740ce0ea910cbda72dc62b68a2ebdd2")
        passed = json.loads(raw)
        self.assertEqual(passed["state"], "PAPER_IE2_STORAGE_WORLD_ROUNDTRIP_PASSED")
        self.assertEqual(passed["revision"], binding["actual_revision"])
        self.assertEqual(passed["unified_sha256"], binding["unified_sha256"])
        self.assertIs(passed["runtime_qualified"], False)
        probe.compare_roundtrip(passed["boot"], passed["restart"])
        for phase, action in (("boot", "capture"), ("restart", "inspect")):
            text = gzip.decompress((folder / (phase + "-raw.txt.gz")).read_bytes()).decode()
            self.assertEqual(probe.parse_response(text, passed[phase]["nonce"], action, passed["fixture_token"]),
                             passed[phase])
            log = gzip.decompress((folder / (phase + ".log.gz")).read_bytes()).decode()
            self.assertIn("Stopping server", log)
            self.assertFalse(any(probe.BAD_LOG.search(line) or probe.BAD_SHUTDOWN.search(line)
                                 for line in log.splitlines()))
            self.assertEqual(passed[phase + "_persistence"]["data-storage/Slimefun/block-storage.db"]["quick_check"], "ok")
        for name in ("attempt-1-launcher-dns-failed", "attempt-2-version-query-dns-failed",
                     "attempt-3-startup-update-dns-failed"):
            failed = json.loads((root / name / "receipt.json").read_bytes())
            self.assertEqual(failed["state"], "FAILED")
            self.assertIs(failed["runtime_qualified"], False)


if __name__ == "__main__":
    unittest.main()
