import pathlib
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "scripts"))
import prepare_supreme_compile as probe

PROVIDER = """private static volatile boolean registered;
public static void register(Supreme plugin) {
    if (registered || invalid) return;
    registered = true;
}
public static void unregister(Supreme plugin) {
    if (registered) {
      plugin.getServer().getServicesManager().unregisterAll(plugin);
      registered = false;
    }
}
"""


class SupremeCompileProbeTest(unittest.TestCase):
    def test_provider_owns_exact_proxy(self):
        for block in (True, False):
            with self.subTest(block=block):
                result = probe.adapt_provider(PROVIDER, block=block)
                self.assertIn("registeredProvider = " + ("proxy" if block else "provider"), result)
                self.assertIn("unregister(registeredProvider)", result)
                self.assertNotIn("unregisterAll", result)
                self.assertIn("synchronized void unregister", result)

    def test_provider_anchor_drift_rejected(self):
        with self.assertRaises(ValueError):
            probe.adapt_provider(PROVIDER.replace("registered = true;", ""), block=True)

    def test_pre_shadow_imports(self):
        code = ("import " + probe.PREFIX + "dough.config.Config;\n"
                "import static " + probe.PREFIX + "commons.lang.Validate.notNull;\n"
                'String key = "' + probe.PREFIX + 'dough";\n')
        result = probe.adapt_java("Other.java", code)
        self.assertIn("import io.github.bakedlibs.dough.config.Config;", result)
        self.assertIn("import static org.apache.commons.lang.Validate.notNull;", result)
        self.assertIn('String key = "' + probe.PREFIX + 'dough";', result)

    def test_staging_isolated_and_fail_closed(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            core, addon = root / "core", root / "addon"
            (core / "src/main/java").mkdir(parents=True)
            (core / "src/main/resources").mkdir(parents=True)
            descriptor = core / "src/main/resources/plugin.yml"
            descriptor.write_text("name: Slimefun")
            source = addon / "src/main/java" / probe.PACKAGE / "Test.java"
            source.parent.mkdir(parents=True)
            source.write_text("class Test {}")
            assets = addon / "src/main/resources"
            assets.mkdir(parents=True)
            (assets / "config.yml").write_bytes(b"original")
            (assets / "plugin.yml").write_bytes(b"name: Supreme")
            (addon / "LICENSE").write_bytes(b"test license")
            hashes = {name: probe.git_blob((assets / name).read_bytes())
                      for name in ("config.yml", "plugin.yml")}
            with patch.multiple(probe, SOURCE_COUNT=1, ASSETS=hashes,
                                LICENSE=probe.git_blob(b"test license")):
                (assets / "config.yml").write_bytes(b"drift")
                with self.assertRaises(ValueError):
                    probe.stage(core, addon)
                target = core / "src/main/java" / probe.PACKAGE / "Test.java"
                self.assertFalse(target.exists())
                (assets / "config.yml").write_bytes(b"original")
                probe.stage(core, addon)
                self.assertEqual(target.read_bytes(), b"class Test {}")
                self.assertEqual(descriptor.read_text(), "name: Slimefun")
                isolated = core / "src/main/resources/unified/addons/supreme"
                self.assertEqual((isolated / "config.yml").read_bytes(), b"original")
                self.assertFalse((isolated / "plugin.yml").exists())
                with self.assertRaises(ValueError):
                    probe.stage(core, addon)


if __name__ == "__main__":
    unittest.main()
