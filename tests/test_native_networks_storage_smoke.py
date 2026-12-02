import base64
import copy
import gzip
import json
from pathlib import Path
import sqlite3
import struct
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import native_networks_storage_smoke as probe


class NetworksStorageReceiptTests(unittest.TestCase):
    TOKEN = "a" * 32
    NONCE = "b" * 32
    WORLD = "e1228d49-cecb-4e7b-ae20-c12b7c00889a"
    OWNER = "d50c2097-9134-42ad-aacd-dd37b5b5ff49"

    @staticmethod
    def nbt_item(label):
        def string(value):
            data = value.encode()
            return struct.pack(">H", len(data)) + data
        return base64.b64encode(gzip.compress(b"\x0a\x00\x00\x08" + string("identity") + string(label) + b"\x00", mtime=0)).decode()

    def snapshot(self):
        inventory = [None] * 27
        for slot in (18, 19, 20, 21):
            inventory[slot] = self.nbt_item(f"world-item-{slot}")
        return {
            "world_uuid": self.WORLD, "world_name": "unified_networks_storage_" + self.TOKEN,
            "owner_uuid": self.OWNER, "container_id": 0, "placed": True, "size_type": "TINY",
            "locked": False, "void_excess": False, "block_material": "CHISELED_BOOKSHELF",
            "slimefun_id": probe.DRAWER_ID, "drawer_location": [self.WORLD, 8, 304, 8],
            "chest_location": [self.WORLD, 10, 304, 8], "last_location": [self.WORLD, 8, 304, 8],
            "items": [{"kind": kind, "item_id": index, "amount": amount,
                       "template_base64": self.nbt_item(kind)}
                      for index, (kind, amount) in enumerate(probe.EXPECTED_AMOUNTS.items())],
            "total_stored": 97, "world_inventory": inventory,
        }

    def record(self):
        return {"schema": 1, "nonce": self.NONCE, "action": "seed", "fixture_token": self.TOKEN,
                "minecraft": "26.3", "ok": True, "status": "READY", "bound": True,
                "guide_visible": True, "player_crafting": True, "snapshot": self.snapshot(),
                "item_equality": {group: [{"entry": entry, "equals": True, "similar": True,
                                           "meta_equals": True, "bytes_equal": True} for entry in entries]
                                  for group, entries in (("world_inventory", [f"slot-{i}" for i in range(27)]),
                                                         ("stored_templates", list(probe.EXPECTED_AMOUNTS)))},
                "checks": {"refused_source_unchanged": True, "reentrant_deposit_rejected": True,
                           "physical_source_debits": 4}}

    def parse(self, record):
        return probe.parse_response(probe.PREFIX + json.dumps(record), self.NONCE, "seed", self.TOKEN, True)

    def test_complete_receipt_and_waiting_are_distinct(self):
        record = self.record()
        self.assertEqual(self.parse(record), record)
        record.update(action="inspect", status="WAITING_FOR_RUNTIME_LOAD")
        record.pop("snapshot")
        self.assertIsNone(probe.parse_response(probe.PREFIX + json.dumps(record), self.NONCE, "inspect", self.TOKEN, False))
        with self.assertRaises(ValueError):
            self.parse(record)

    def test_rejects_stale_duplicate_nonce_and_duplicate_json_field(self):
        record = self.record()
        line = probe.PREFIX + json.dumps(record)
        for text in (line + "\n" + line, line.replace(self.NONCE, "c" * 32),
                     line.replace('"ok": true', '"ok": true, "ok": true')):
            with self.subTest(text=text[:40]), self.assertRaises(ValueError):
                probe.parse_response(text, self.NONCE, "seed", self.TOKEN, True)

    def test_rejects_missing_and_conflated_templates(self):
        for mutation in (lambda items: items.pop(),
                         lambda items: items[1].update(kind="alpha"),
                         lambda items: items[1].update(item_id=items[0]["item_id"]),
                         lambda items: items[1].update(template_base64=items[0]["template_base64"])):
            record = self.record()
            mutation(record["snapshot"]["items"])
            with self.assertRaises(ValueError):
                self.parse(record)

    def test_rejects_lost_duplicated_or_unconsumed_stock(self):
        for mutation in (lambda state: state["items"][0].update(amount=68),
                         lambda state: state.update(total_stored=96),
                         lambda state: state["world_inventory"].__setitem__(0, "c3RvY2s="),
                         lambda state: state["world_inventory"].__setitem__(18, None)):
            record = self.record()
            mutation(record["snapshot"])
            with self.assertRaises(ValueError):
                self.parse(record)

    def test_rejects_wrong_world_policy_or_missing_transaction_observation(self):
        for mutation in (lambda row: row.update(player_crafting=False),
                         lambda row: row["snapshot"].update(world_name="a-user-world"),
                         lambda row: row["checks"].update(reentrant_deposit_rejected=False),
                         lambda row: row["checks"].update(physical_source_debits=True)):
            row = self.record()
            mutation(row)
            with self.assertRaises(ValueError):
                self.parse(row)

    def make_database(self, directory):
        path = directory / "plugins/Networks/CargoStorageUnits.db"
        path.parent.mkdir(parents=True)
        snapshot = self.snapshot()
        with sqlite3.connect(path) as database:
            database.executescript("""
                CREATE TABLE Container (ContainerID, PlayerUUID, SizeType, IsPlaced, LastLocation);
                CREATE TABLE ItemStored (ContainerID, ItemID, Amount);
                CREATE TABLE ItemStack (ItemID, Item);
                CREATE TABLE Environment (VarName, VarValue);
            """)
            database.execute("INSERT INTO Container VALUES (?, ?, ?, ?, ?)",
                             (0, self.OWNER, 0, 1, ";".join(map(str, snapshot["drawer_location"]))))
            for item in snapshot["items"]:
                database.execute("INSERT INTO ItemStored VALUES (?, ?, ?)", (0, item["item_id"], item["amount"]))
                database.execute("INSERT INTO ItemStack VALUES (?, ?)", (item["item_id"], item["template_base64"]))
            database.execute("INSERT INTO Environment VALUES ('next_item_id', '3')")
        return path

    def test_sql_read_is_nonmutating_and_rejects_duplicate_amount_rows(self):
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            path = self.make_database(directory)
            before = path.read_bytes()
            receipt = probe.database_snapshot(directory, self.snapshot())
            self.assertEqual(path.read_bytes(), before)
            self.assertEqual(receipt["amounts"], [(0, 0, 67), (0, 1, 19), (0, 2, 11)])
            with sqlite3.connect(path) as database:
                database.execute("INSERT INTO ItemStored VALUES (0, 0, 67)")
            with self.assertRaisesRegex(ValueError, "duplicated"):
                probe.database_snapshot(directory, self.snapshot())

    def test_restart_rejects_changed_persistent_template_bytes_and_world_items(self):
        boot = {"observation": self.record(), "database": {
            "path": "fixture", "quick_check": "ok", "containers": [], "amounts": [],
            "template_payloads": [(0, "c2FtcGxl")], "environment": [], "file_sha256": "one"}}
        restarted = copy.deepcopy(boot)
        restarted["database"]["file_sha256"] = "two"  # SQLite page layout is not the semantic receipt.
        probe.compare_roundtrip(boot, restarted)
        restarted["database"]["template_payloads"] = [(0, "Y2hhbmdlZA==")]
        with self.assertRaises(ValueError):
            probe.compare_roundtrip(boot, restarted)
        restarted = copy.deepcopy(boot)
        restarted["observation"]["snapshot"]["world_inventory"][21] = self.nbt_item("changed")
        with self.assertRaises(ValueError):
            probe.compare_roundtrip(boot, restarted)

    def test_typed_nbt_ignores_only_compound_order(self):
        def encoded(body):
            return base64.b64encode(gzip.compress(b"\x0a\x00\x00" + body + b"\x00", mtime=0)).decode()
        one = b"\x03\x00\x01a\x00\x00\x00\x01"
        two = b"\x08\x00\x01b\x00\x01x"
        self.assertEqual(probe.item_nbt(encoded(one + two)), probe.item_nbt(encoded(two + one)))
        self.assertNotEqual(probe.item_nbt(encoded(one + two)), probe.item_nbt(encoded(one + two[:-1] + b"y")))
        self.assertNotEqual(probe.item_nbt(encoded(one)), probe.item_nbt(encoded(b"\x01\x00\x01a\x01")))
        list_prefix = b"\x09\x00\x01l\x01\x00\x00\x00\x02"
        self.assertNotEqual(probe.item_nbt(encoded(list_prefix + b"\x01\x02")),
                            probe.item_nbt(encoded(list_prefix + b"\x02\x01")))
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            probe.item_nbt(encoded(one + one))

    def test_live_meta_failure_cannot_pass_even_with_equal_quantity(self):
        row = self.record()
        row["item_equality"]["world_inventory"][18]["meta_equals"] = False
        with self.assertRaisesRegex(ValueError, "equality"):
            self.parse(row)


if __name__ == "__main__":
    unittest.main()
