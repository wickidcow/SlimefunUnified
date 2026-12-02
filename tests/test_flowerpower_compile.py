import sys
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import prepare_flowerpower_compile as flower

class FlowerPowerStagingTests(unittest.TestCase):
    def test_historical_keys_and_package_isolation(self):
        path = flower.JAVA + flower.PACKAGE + "items/RecallCharm.java"
        target, code = flower.adapt_java(path,
            'import utils.Utils;\nnew NamespacedKey(FlowerPowerPlugin.getInstance(), "location");', "")
        self.assertEqual(target, path)
        self.assertIn('FlowerPowerPlugin.key( "location")', code)
        self.assertIn('import io.ncbpfluffybear.flowerpower.utils.Utils;', code)

    def test_generic_utility_relocated(self):
        target, code = flower.adapt_java(flower.JAVA + "utils/ItemTags.java", "package utils;", "")
        self.assertEqual(target, flower.JAVA + flower.PACKAGE + "utils/ItemTags.java")
        self.assertEqual(code, "package io.ncbpfluffybear.flowerpower.utils;")

    def test_key_anchor_fails_closed(self):
        with self.assertRaises(ValueError):
            flower.adapt_java(flower.JAVA + flower.PACKAGE + "FlowerPowerItems.java", "changed", "")

    def test_unreviewed_key_fails_closed(self):
        with self.assertRaises(ValueError):
            flower.adapt_java(flower.JAVA + flower.PACKAGE + "Other.java",
                "new NamespacedKey(FlowerPowerPlugin.getInstance(), value)", "")

    def test_relocated_dough_reference_is_source_api(self):
        _, code = flower.adapt_java(flower.JAVA + flower.PACKAGE + "Other.java",
            "import io.github.thebusybiscuit.slimefun4.libraries.dough.items.CustomItemStack;", "")
        self.assertIn("import io.github.bakedlibs.dough.items.CustomItemStack;", code)

if __name__ == "__main__":
    unittest.main()
