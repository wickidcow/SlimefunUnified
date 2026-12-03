import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "scripts"))
from supreme_host_adapter import (PACKAGE, adapt_host, adapt_namespace, adapt_scheduler,
                                  DROP_SITES, FABRICATORS, SOUND_BLOCK)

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

    def test_scheduler_exact_sites(self):
        for relative, loc in DROP_SITES.items():
            original = f"Bukkit.getRegionScheduler().execute(Supreme.inst(), {loc},"
            result = adapt_scheduler(relative, original)
            self.assertEqual(result, f"Bukkit.getRegionScheduler().execute(Supreme.inst().getJavaPlugin(), {loc},")
            with self.assertRaises(ValueError):
                adapt_scheduler(relative, original + original)
        for relative in FABRICATORS:
            result = adapt_scheduler(relative, SOUND_BLOCK)
            self.assertEqual(result.count("scheduler().runAtLater(soundLocation,"), 2)
            self.assertIn("55L", result)
            self.assertIn("i * 5L", result)
            self.assertNotIn("p.getWorld()", result)
            with self.assertRaises(ValueError):
                adapt_scheduler(relative, SOUND_BLOCK.replace("55L", "56L"))
        relative = PACKAGE + "machine/CheckInventory.java"
        original = "Bukkit.getScheduler().scheduleSyncDelayedTask(Supreme.inst(), (Runnable) () -> {"
        self.assertEqual(adapt_scheduler(relative, original),
                         "Supreme.inst().scheduler().runLater(() -> {")
        self.assertEqual(adapt_scheduler(PACKAGE + "Other.java", original), original)

    def test_no_product_activation(self):
        root = pathlib.Path(__file__).resolve().parents[1]
        self.assertNotIn("prepare_supreme_compile", (root / "scripts/assemble_unified.sh").read_text())

if __name__ == "__main__":
    unittest.main()
