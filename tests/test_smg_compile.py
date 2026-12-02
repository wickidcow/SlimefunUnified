import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import prepare_smg_compile as smg


class SMGSourceTest(unittest.TestCase):
    def test_exact_blob_and_symlink_rejection(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            data = b"original source"
            (root / "file").write_bytes(data)
            with patch.dict(smg.BLOBS, {"file": smg.git_blob(data)}):
                self.assertEqual(smg.checked_file(root, "file"), data)
                (root / "file").write_bytes(b"changed")
                with self.assertRaisesRegex(ValueError, "source drift"):
                    smg.checked_file(root, "file")
                (root / "file").unlink()
                (root / "real").write_bytes(data)
                (root / "file").symlink_to(root / "real")
                with self.assertRaisesRegex(ValueError, "Symlink"):
                    smg.checked_file(root, "file")

    def test_anchor_drift_and_duplicate_rejected(self):
        for source in ("not here", "anchor anchor"):
            with self.assertRaisesRegex(ValueError, "anchor drift"):
                smg.replace_once(source, "anchor", "new")

    def test_namespace_preserves_original_identity(self):
        source = ('new NamespacedKey(SimpleMaterialGenerators.getInstance(), "simple_material_generators")\n'
                  '// New modern-Minecraft generators. Newer materials are resolved by name so the\n'
                  '    // same Java 21 JAR can still load on the 1.21.11 compatibility floor.\n'
                  'SMG_GENERATOR_COBBLESTONE')
        result = smg.adapt_items(source)
        self.assertIn('new NamespacedKey("simplematerialgenerators", "simple_material_generators")', result)
        self.assertIn("SMG_GENERATOR_COBBLESTONE", result)
        self.assertNotIn("1.21.11", result)

    def test_reload_reports_failure(self):
        result = smg.adapt_command("            plugin.safeReloadConfig();")
        self.assertIn("catch (IllegalStateException failure)", result)
        self.assertIn("return true;", result)
        self.assertEqual(result.count("plugin.safeReloadConfig();"), 1)

    def test_facade_not_wired_to_product(self):
        facade = (smg.PROJECT / "overlay/smg/SimpleMaterialGenerators.java").read_text()
        self.assertIn("HandlerList.unregisterAll(this)", facade)
        self.assertIn('resolveSibling("SimpleMaterialGenerators")', facade)
        self.assertNotIn("extends JavaPlugin", facade)
        self.assertNotIn("getCommand(", facade)
        self.assertNotIn("cancelTasks(", facade)
        assembler = (smg.PROJECT / "scripts/assemble_unified.sh").read_text()
        self.assertNotIn("prepare_smg_compile", assembler)


if __name__ == "__main__":
    unittest.main()
