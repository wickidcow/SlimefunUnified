import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "scripts"))
from supreme_host_adapter import PACKAGE, adapt_host, adapt_namespace

class SupremeHostAdapterTest(unittest.TestCase):
    def test_explicit_namespace(self):
        for owner in ("Supreme.inst()", "Supreme.inst().getJavaPlugin()", "getAddon().getJavaPlugin()"):
            self.assertEqual(adapt_namespace('new NamespacedKey(' + owner + ', "armor")'),
                             'new NamespacedKey("supreme", "armor")')
        self.assertEqual(adapt_namespace('new NamespacedKey(otherPlugin, "x")'),
                         'new NamespacedKey(otherPlugin, "x")')

    def test_service_owner(self):
        for name in ("SupremeLegacyMigrationProviderBridge.java", "SupremeLegacyBlockMigrationProviderBridge.java"):
            result = adapt_host(PACKAGE + "diagnostics/" + name,
                                "register(type, provider, plugin, ServicePriority.Normal);")
            self.assertIn("plugin.getJavaPlugin(), ServicePriority.Normal", result)

    def test_missing_anchors_fail_closed(self):
        with self.assertRaises(ValueError):
            adapt_host(PACKAGE + "Supreme.java", "class changed {}")
        with self.assertRaises(ValueError):
            adapt_host(PACKAGE + "command/SupremeCommand.java", "class changed {}")

    def test_no_product_activation(self):
        root = pathlib.Path(__file__).resolve().parents[1]
        self.assertNotIn("prepare_supreme_compile", (root / "scripts/assemble_unified.sh").read_text())

if __name__ == "__main__":
    unittest.main()
