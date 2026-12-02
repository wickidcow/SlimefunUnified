import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from prepare_ie2_compile import stage


class MixedSourceTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.core = self.root / "core"
        self.addon = self.root / "ie2"
        self.gradle = self.core / "build.gradle.kts"
        self.write(self.gradle, """plugins {
    java
    `maven-publish`
}
java {
    withSourcesJar()
}
tasks.compileJava {
    options.release.set(21)
}
tasks.compileTestJava {
    options.release.set(21)
}
repositories {
    mavenCentral()
}
dependencies {
    // Primary compatibility target:
}
""")
        package = "net/guizhanss/infinityexpansion2"
        self.kt = self.addon / "src/main/kotlin" / package / "Example.kt"
        self.java = self.addon / "src/main/java" / package / "ExampleJava.java"
        self.write(self.kt, "import io.github.thebusybiscuit.slimefun4.libraries.dough.config.Config\n")
        self.write(self.java, "import io.github.thebusybiscuit.slimefun4.libraries.dough.config.Config;\n")
        self.write(self.addon / "src/main/resources/config.yml", "example: true\n")
        self.write(self.addon / "LICENSE", "GNU GENERAL PUBLIC LICENSE\nVersion 3, 29 June 2007\n")

    def write(self, path, content):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")

    def test_mixed_sources_and_namespaced_resources(self):
        stage(self.core, self.addon)
        for source in (self.kt, self.java):
            target = self.core / source.relative_to(self.addon)
            self.assertIn("import io.github.bakedlibs.dough.config.Config", target.read_text())
            self.assertIn("slimefun4.libraries.dough", source.read_text())
        assets = self.core / "src/main/resources/unified/addons/infinityexpansion2"
        self.assertEqual((assets / "config.yml").read_text(), "example: true\n")
        self.assertTrue((assets / "COPYING-GPLv3").is_file())
        self.assertFalse((self.core / "src/main/resources/config.yml").exists())
        self.assertIn("JVM_25", self.gradle.read_text())
        self.assertIn('kotlin.setSrcDirs(listOf("src/main/kotlin/net/guizhanss/infinityexpansion2"))', self.gradle.read_text())
        self.assertNotIn("options.release.set(21)", self.gradle.read_text())

    def test_storage_position_uses_shared_dough_type(self):
        storage = self.kt.parent / "implementation/items/storage/StorageUnit.kt"
        self.write(storage,
            "import io.github.thebusybiscuit.slimefun4.libraries.dough.blocks.BlockPosition\n"
            "import net.guizhanss.guizhanlib.kt.slimefun.extensions.position\n"
            "import org.bukkit.block.Block\n"
            "import me.mrCookieSlime.Slimefun.api.inventory.BlockMenu\n"
        )
        stage(self.core, self.addon)
        text = (self.core / storage.relative_to(self.addon)).read_text()
        self.assertIn("import io.github.bakedlibs.dough.blocks.BlockPosition", text)
        self.assertNotIn("extensions.position", text)
        self.assertIn("Block.position: BlockPosition get() = BlockPosition(this)", text)
        self.assertIn("BlockMenu.position: BlockPosition get() = BlockPosition(location)", text)
        self.assertIn("extensions.position", storage.read_text())

    def test_drift_does_not_copy_sources(self):
        self.gradle.write_text("unexpected build")
        with self.assertRaises(ValueError):
            stage(self.core, self.addon)
        self.assertFalse((self.core / "src").exists())

    def test_symlink_rejected(self):
        (self.kt.parent / "Bad.kt").symlink_to(self.kt)
        with self.assertRaises(ValueError):
            stage(self.core, self.addon)
        self.assertFalse((self.core / "src").exists())


if __name__ == "__main__":
    unittest.main()
