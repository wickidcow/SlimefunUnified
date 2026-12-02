import pathlib
import sys
import tempfile
import unittest

PROJECT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT / "scripts"))
import prepare_electricspawners_compile as stage


class ElectricSpawnersCompileTest(unittest.TestCase):
    def test_facade_owns_identity_and_config(self):
        text = (PROJECT / "overlay/electricspawners/ElectricSpawners.java").read_text()
        self.assertIn('return "ElectricSpawners";', text)
        self.assertIn("return host;", text)
        self.assertEqual(text.count('new NamespacedKey("electricspawners", "electric_spawners")'), 2)
        self.assertIn('resolveSibling("ElectricSpawners")', text)
        self.assertIn('Files.move(temp, target);', text)
        self.assertIn('config.load(target.toFile());', text)
        self.assertIn('getPlugin("ElectricSpawners") != null', text)
        self.assertNotIn("extends JavaPlugin", text)
        self.assertNotIn("new Metrics(", text)
        self.assertNotIn("saveDefaultConfig()", text)
        self.assertIn('research.register();', text)
        self.assertIn('4820, "Powered Spawners", 30', text)
        self.assertIn('"MUSHROOM_COW", "MOOSHROOM"', text)

    def test_checked_file_rejects_drift_and_symlink(self):
        relative = "src/main/resources/config.yml"
        with tempfile.TemporaryDirectory() as temp:
            root = pathlib.Path(temp)
            target = root / relative
            target.parent.mkdir(parents=True)
            target.write_bytes(b"tampered")
            with self.assertRaisesRegex(ValueError, "source drift"):
                stage.checked_file(root, relative)
            target.unlink()
            other = root / "outside.yml"
            other.write_bytes(b"tampered")
            target.symlink_to(other)
            with self.assertRaisesRegex(ValueError, "Symlink"):
                stage.checked_file(root, relative)

    def test_pin_and_inventory(self):
        self.assertEqual((PROJECT / "upstream/electricspawners.sha").read_text().strip(), stage.PIN)
        self.assertEqual(sum(p.endswith(".java") for p in stage.BLOBS), 2)
        self.assertIn("LICENSE", stage.BLOBS)
        self.assertIn("src/main/resources/plugin.yml", stage.BLOBS)


if __name__ == "__main__":
    unittest.main()
