import hashlib
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from prepare_ie2_compile import (DORMANT_KOTLIN, IE2_PACKAGE, HOST_OWNER_CONSTRUCTORS, DOCTOR_BRIDGES,
                                 adapt_bootstrap, adapt_host_owner, adapt_runtime_identity, stage)


class MixedSourceTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.core = self.root / "core"
        # These fixtures exercise IE2 adaptation only. The scheduler's exact pinned
        # source and path boundaries have their own tests and actual JVM build gate.
        scheduler_plan = patch("prepare_ie2_compile.scheduler_cancellation.plan", return_value={})
        self.scheduler_plan = scheduler_plan.start()
        self.addCleanup(scheduler_plan.stop)
        scheduler_apply = patch("prepare_ie2_compile.scheduler_cancellation.apply_plan")
        scheduler_apply.start()
        self.addCleanup(scheduler_apply.stop)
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
    implementation(libs.guizhanlib.updater)
    implementation(libs.guizhanlib.minecraft)
}
tasks.named<ShadowJar>("shadowJar") {
    relocate("org.bstats", "io.github.thebusybiscuit.slimefun4.libraries.bstats")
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
        self.assertNotIn("setSrcDirs", self.gradle.read_text())
        self.assertNotIn("options.release.set(21)", self.gradle.read_text())
        self.scheduler_plan.assert_called_once()
        self.assertIn('apply(from = "unified/scheduling/scheduler-tests.gradle.kts")', self.gradle.read_text())

    def test_historical_key_is_not_derived_from_host_plugin(self):
        key = self.kt.parent / "utils/bukkitext/NamespacedKeyExt.kt"
        original = (
            "import net.guizhanss.infinityexpansion2.InfinityExpansion2\n"
            "NamespacedKey(InfinityExpansion2.instance, StringUtil.dehumanize(key).lowercase(Locale.ENGLISH))"
        )
        self.write(key, original)
        stage(self.core, self.addon)
        adapted = (self.core / key.relative_to(self.addon)).read_text()
        self.assertIn('NamespacedKey.fromString("infinityexpansion2:"', adapted)
        self.assertNotIn("InfinityExpansion2.instance", adapted)
        self.assertEqual(key.read_text(), original)

    def test_namespaced_tag_reader_uses_module_resource_and_closes_stream(self):
        original = (
            'import net.guizhanss.infinityexpansion2.InfinityExpansion2\n'
            'val path = "/tags/" + key.key + ".json"\n'
            '            val stream = InfinityExpansion2::class.java.getResourceAsStream(path)\n'
            '                ?: error("Tag file not found within jar: $path")\n'
            '            val reader = JsonReader(InputStreamReader(stream, StandardCharsets.UTF_8))\n'
            '            val root = JsonParser.parseReader(reader).asJsonObject'
        )
        adapted = adapt_runtime_identity(IE2_PACKAGE + "utils/tags/TagParser.kt", original)
        self.assertIn('val path = "tags/"', adapted)
        self.assertIn("UnifiedAssets.open(path).use", adapted)
        self.assertIn(".use { reader ->", adapted)
        self.assertNotIn("getResourceAsStream(path)", adapted)

    def test_matrix_checks_use_player_scheduler_and_concurrent_tracking(self):
        original = "package net.guizhanss.infinityexpansion2.implementation.tasks\n\nimport net.guizhanss.guizhanlib.kt.slimefun.extensions.isSlimefunItem\nimport net.guizhanss.infinityexpansion2.InfinityExpansion2\nimport net.guizhanss.infinityexpansion2.implementation.items.tools.InfinityMatrix\nimport org.bukkit.Bukkit\nimport org.bukkit.GameMode\nimport java.util.UUID\n\nclass InfinityMatrixTask : Runnable {\n\n    init {\n        InfinityExpansion2.scheduler().repeat(20 * 20, this)\n    }\n\n    override fun run() {\n        for (p in Bukkit.getOnlinePlayers()) {\n            val uuid = p.uniqueId\n\n            // only check for active players\n            if (!ACTIVE_PLAYERS.contains(uuid)) continue\n\n            // if active players are in creative or spectator mode, no need to track them\n            if (p.gameMode == GameMode.CREATIVE || p.gameMode == GameMode.SPECTATOR) {\n                ACTIVE_PLAYERS.remove(uuid)\n                continue\n            }\n\n            // check if player's inv still have matrix\n            var found = false\n            p.inventory.contents.firstOrNull { it.isSlimefunItem<InfinityMatrix>() }?.let { found = true }\n\n            // not found, disable flying\n            if (!found) {\n                ACTIVE_PLAYERS.remove(uuid)\n                InfinityExpansion2.localization.sendMessage(p, \"infinity-matrix.flight-disabled\")\n                p.allowFlight = false\n                p.isFlying = false\n            }\n        }\n    }\n\n    companion object {\n\n        val ACTIVE_PLAYERS = mutableSetOf<UUID>()\n    }\n}\n"
        adapted = adapt_runtime_identity(IE2_PACKAGE + "implementation/tasks/InfinityMatrixTask.kt", original)
        self.assertIn("import java.util.UUID\nimport java.util.concurrent.ConcurrentHashMap", adapted)
        self.assertNotIn(r"UUID\nimport", adapted)
        self.assertIn("Bukkit.getGlobalRegionScheduler().runAtFixedRate(plugin,", adapted)
        self.assertIn("private val plugin: org.bukkit.plugin.Plugin", adapted)
        self.assertIn("periodicTask.cancel()", adapted)
        self.assertIn("if (!closed) checkFlight(p)", adapted)
        self.assertIn("p.scheduler.run(plugin,", adapted)
        self.assertIn("if (task == null) PENDING_CHECKS.remove(uuid)", adapted)
        self.assertIn("finally {", adapted)
        self.assertIn("ConcurrentHashMap.newKeySet()", adapted)
        self.assertNotIn("mutableSetOf<UUID>()", adapted)
        self.assertNotIn("scheduler().repeat", adapted)
        self.assertIn("if (!ACTIVE_PLAYERS.contains(uuid)) return", adapted)
        self.assertLess(adapted.index("private fun checkFlight"), adapted.index("p.inventory.contents"))
        with self.assertRaises(ValueError):
            adapt_runtime_identity(IE2_PACKAGE + "implementation/tasks/InfinityMatrixTask.kt",
                                   original.replace("mutableSetOf<UUID>()", "changed()"))

    def test_standalone_bootstrap_is_removed_without_touching_module_enable(self):
        original = (
            "import net.byteflux.libby.Library\n"
            "import net.guizhanss.guizhanlib.libraries.BukkitLibraryManager\n"
            "import org.bstats.bukkit.Metrics\n"
            "import org.bstats.charts.SimplePie\n"
            "    override fun load() {\n"
            '        manager.loadLibrary("kotlin-reflect")\n'
            "    }\n\n"
            "    override fun enable() {\n"
            "        IEItems\n"
            "        // Metrics setup\n"
            "        setupMetrics()\n"
            "    }\n\n"
            "    private fun setupMetrics() {\n"
            "        val metrics = Metrics(this, 23025)\n\n"
            '        metrics.addCustomChart(SimplePie("autoUpdate") { configService.autoUpdate.value.toString() })\n'
            "    }\n\n"
            "    companion object {\n"
        )
        adapted = adapt_bootstrap(original)
        self.assertIn("IEItems", adapted)
        self.assertIn("override fun enable()", adapted)
        self.assertNotIn("loadLibrary", adapted)
        self.assertNotIn("Metrics", adapted)
        self.assertNotIn("centralRepository", adapted)
        with self.assertRaises(ValueError):
            adapt_bootstrap(original.replace("kotlin-reflect", "unknown-library"))

    def test_matrix_task_handle_is_closed_by_lifecycle(self):
        original = (
            "import java.util.logging.Level\n"
            "configService = ConfigService(this)\n"
            "localization = LocalizationService(this, file)\n"
            "    override fun disable() {\n        // no disable\n    }\n"
            "    private fun setupTasks() {\n        InfinityMatrixTask()\n    }"
        )
        adapted = adapt_runtime_identity(IE2_PACKAGE + "InfinityExpansion2.kt", original)
        self.assertIn("matrixTask?.close()", adapted)
        self.assertIn("matrixTask = null", adapted)
        self.assertIn("matrixTask = InfinityMatrixTask(this)", adapted)
        self.assertIn("check(matrixTask == null)", adapted)
        self.assertNotIn("cancelTasks", adapted)

    def test_host_owner_constructors_preserve_registration_calls(self):
        self.assertEqual(len(HOST_OWNER_CONSTRUCTORS), 11)
        for path, (old, new) in HOST_OWNER_CONSTRUCTORS.items():
            with self.subTest(path=path):
                registration = "plugin.server.pluginManager.registerEvents(this, plugin)"
                original = old + "\n" + registration
                if path in DOCTOR_BRIDGES:
                    original += ('\n        val slimefun = plugin.server.pluginManager.getPlugin("Slimefun") ?: return\n'
                                 '        val loader = slimefun.javaClass.classLoader')
                adapted = adapt_host_owner(IE2_PACKAGE + path, original)
                self.assertIn(new, adapted)
                self.assertNotIn(old, adapted)
                self.assertIn(registration, adapted)
                if path in DOCTOR_BRIDGES:
                    self.assertNotIn('getPlugin("Slimefun")', adapted)
                    self.assertIn("Slimefun::class.java.classLoader", adapted)
                with self.assertRaises(ValueError):
                    adapt_host_owner(IE2_PACKAGE + path, original.replace(old, "unexpected signature"))

    def test_doctor_loader_anchor_drift_fails_closed(self):
        path = sorted(DOCTOR_BRIDGES)[0]
        old, _ = HOST_OWNER_CONSTRUCTORS[path]
        with self.assertRaises(ValueError):
            adapt_host_owner(IE2_PACKAGE + path, old + "\n        val loader = unexpected")

    def test_identity_anchor_drift_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "anchor drift"):
            adapt_runtime_identity(IE2_PACKAGE + "utils/bukkitext/NamespacedKeyExt.kt", "changed")

    def test_module_asset_helper_is_staged_without_root_resource_fallback(self):
        stage(self.core, self.addon)
        helper = (self.core / IE2_PACKAGE / "utils/UnifiedAssets.kt").read_text()
        self.assertIn('const val ROOT = "unified/addons/infinityexpansion2"', helper)
        self.assertIn('getResourceAsStream("/$ROOT/$relative")', helper)
        self.assertIn("Files.move(temp, target)", helper)
        self.assertNotIn("Files.move(temp, target,", helper)
        self.assertIn("if (Files.isRegularFile(target)) return", helper)

    def test_auxiliary_config_uses_explicit_historical_directory(self):
        original = '''import io.github.bakedlibs.dough.config.Config
import net.guizhanss.infinityexpansion2.InfinityExpansion2
import net.guizhanss.guizhanlib.kt.slimefun.config.addonConfig
import net.guizhanss.guizhanlib.kt.slimefun.config.migration.configMigrations
class ConfigService(plugin: InfinityExpansion2) {
    private val configMigrations = configMigrations {
        add(1, 2) {
            move("balance.enable-researches", "enable-researches")
            move("balance.singularity-cost-multiplier", "singularity.cost-multiplier")
            move("balance.allow-sf-item-transform", "gear-transformer.allow-sf-items")
        }
        add(2, 3) {
            move("debug", "debug.enabled")
        }
    }

    private val config = addonConfig(plugin, "config.yml", configMigrations) {}
    internal val mobSimConfig = Config(plugin, "mob-simulation.yml")
    internal val modernMobSimConfig = Config(plugin, "mob-simulation-modern.yml")
    internal val machineSettingsConfig = Config(plugin, "machine-settings.yml")
    init {
        if (!mobSimConfig.file.exists()) {
            plugin.saveResource("mob-simulation.yml", false)
        }
        if (!modernMobSimConfig.file.exists()) {
            plugin.saveResource("mob-simulation-modern.yml", false)
        }
        if (!machineSettingsConfig.file.exists()) {
            plugin.saveResource("machine-settings.yml", false)
        }
        reload()
        mergeBundledModernMobSimulationCards(plugin)
    }
    private fun mergeBundledModernMobSimulationCards(plugin: InfinityExpansion2) {
        val defaults = plugin.getResource("mob-simulation-modern.yml")?.use { input ->
            YamlConfiguration.loadConfiguration(InputStreamReader(input, StandardCharsets.UTF_8))
        } ?: return

        var changed = false
        if (modernMobSimConfig.configuration.contains(id)) return@forEach
    }
}
'''
        adapted = adapt_runtime_identity(IE2_PACKAGE + "core/services/ConfigService.kt", original)
        self.assertIn("private val dataFolder: File", adapted)
        self.assertEqual(adapted.count("UnifiedAssets.auxiliaryConfig(dataFolder,"), 3)
        self.assertNotIn("plugin.saveResource", adapted)
        self.assertNotIn("plugin.getResource", adapted)
        self.assertIn('UnifiedPrimaryConfig(dataFolder)', adapted)
        self.assertNotIn('addonConfig(', adapted)
        self.assertNotIn('configMigrations', adapted)
        self.assertNotIn('plugin: InfinityExpansion2', adapted)
        self.assertIn("if (modernMobSimConfig.configuration.contains(id)) return@forEach", adapted)
        with self.assertRaises(ValueError):
            adapt_runtime_identity(IE2_PACKAGE + "core/services/ConfigService.kt",
                                   original.replace('Config(plugin, "machine-settings.yml")', "changed()"))

    def test_auxiliary_config_helper_loads_yaml_strictly(self):
        stage(self.core, self.addon)
        helper = (self.core / IE2_PACKAGE / "utils/UnifiedAssets.kt").read_text()
        self.assertIn('File(requireNotNull(host.dataFolder.parentFile), "InfinityExpansion2")', helper)
        self.assertIn("installDefault(dataFolder, relative)", helper)
        self.assertIn("YamlConfiguration().apply { load(file) }", helper)
        self.assertIn("fileConfig = readConfig(moduleFile)", helper)
        self.assertNotIn("YamlConfiguration.loadConfiguration", helper)

    def test_primary_config_preserves_explicit_migration_values_without_writes(self):
        stage(self.core, self.addon)
        helper = (self.core / IE2_PACKAGE / "utils/UnifiedAssets.kt").read_text()
        primary = helper.split('internal class UnifiedPrimaryConfig(', 1)[1]
        self.assertIn('load(File(dataFolder, "config.yml"))', primary)
        self.assertIn('move(loaded, "balance.enable-researches", "enable-researches")', primary)
        self.assertIn('loaded.set("debug.enabled", old)', primary)
        self.assertIn('require(!config.isSet(to) || config.get(to) == value)', primary)
        self.assertLess(primary.index('move(loaded,'), primary.index('loaded.setDefaults(defaults)'))
        self.assertIn('ConfigField { loader(config) }', primary)
        self.assertIn('coerceIn(min, max)', primary)
        self.assertNotIn('.save(', primary)
        self.assertNotIn('AbstractAddon', primary)

    def test_module_localization_is_not_plugin_bound_and_preserves_language_fallback(self):
        original = '''package net.guizhanss.infinityexpansion2.core.services

import net.guizhanss.guizhanlib.kt.slimefun.items.builder.MaterialType
import net.guizhanss.guizhanlib.kt.slimefun.items.toItem
import net.guizhanss.guizhanlib.minecraft.utils.ChatUtil
import net.guizhanss.guizhanlib.slimefun.addon.SlimefunLocalization
import net.guizhanss.infinityexpansion2.InfinityExpansion2
import net.guizhanss.infinityexpansion2.utils.listYmlFilesInJar
import net.guizhanss.infinityexpansion2.utils.toId
import net.guizhanss.infinityexpansion2.utils.items.ModernText
import org.bukkit.command.CommandSender
import org.bukkit.entity.Player
import org.bukkit.inventory.ItemStack
import java.io.File
import java.text.MessageFormat

class LocalizationService(
    private val plugin: InfinityExpansion2,
    private val jarFile: File
) : SlimefunLocalization(plugin) {

    init {
        extractTranslations()
    }

    private fun extractTranslations() {
        val translationsFolder = File(plugin.dataFolder, FOLDER_NAME)
        if (!translationsFolder.exists()) {
            translationsFolder.mkdirs()
        }
        val translationFiles = listYmlFilesInJar(jarFile, FOLDER_NAME)
        for (translationFile in translationFiles) {
            val filePath = FOLDER_NAME + File.separator + translationFile
            plugin.saveResource(filePath, true)
        }
    }

    fun getString(key: String, vararg args: Any?): String = MessageFormat.format(getString(key), *args)

    // items
    fun getItemName(itemId: String, vararg args: Any?) = getString("items.${itemId.toId()}.name", *args)
    fun getItemLore(itemId: String): List<String> = getStringList("items.${itemId.toId()}.lore")

    // item groups (special items with prefix _IG_)
    fun getItemGroupName(groupId: String) = getItemName("_IG_${groupId}")
    fun getItemGroupItem(item: MaterialType, groupId: String) = getItem("_IG_${groupId.toId()}", item.convert())

    // recipe types (special items with prefix _RECIPE_)
    fun getRecipeTypeItem(item: MaterialType, recipeId: String) = getItem("_RECIPE_${recipeId.toId()}", item.convert())

    // single line lore
    fun getLore(loreId: String, vararg args: Any?): String = getString("lores.${loreId.lowercase()}", *args)

    // research
    fun getResearchName(researchId: String): String = getString("researches.${researchId.lowercase()}")

    // gui items (special items with prefix _UI_)
    fun getGuiItem(item: MaterialType, id: String, vararg extraLore: String): ItemStack =
        getItem("_UI_${id.toId()}", item.convert(), *extraLore).toItem()

    fun sendMessage(sender: CommandSender, key: String, vararg args: Any) {
        ChatUtil.send(sender, MessageFormat.format(getString("messages.$key"), *args))
    }

    fun sendActionbarMessage(p: Player, key: String, vararg args: Any) {
        val message = MessageFormat.format(getString("messages.$key"), *args)

        p.sendActionBar(ModernText.actionBar(ChatUtil.color(message)))
    }

    companion object {

        const val FOLDER_NAME = "lang"
    }
}
'''
        adapted = adapt_runtime_identity(IE2_PACKAGE + "core/services/LocalizationService.kt", original)
        self.assertNotIn("SlimefunLocalization(plugin)", adapted)
        self.assertNotIn("plugin.dataFolder", adapted)
        self.assertNotIn("plugin.saveResource", adapted)
        self.assertIn("private val dataFolder: File", adapted)
        self.assertIn("linkedMapOf<String, YamlConfiguration>()", adapted)
        self.assertIn("loaded.setDefaults(defaults)", adapted)
        self.assertIn("firstNotNullOfOrNull", adapted)
        self.assertIn("ChatUtil.color", adapted)
        self.assertIn("(idPrefix + id).uppercase(Locale.ROOT)", adapted)
        self.assertIn('NamespacedKey.fromString("infinityexpansion2:$id")', adapted)
        self.assertNotIn(".save(", adapted)
        with self.assertRaises(ValueError):
            adapt_runtime_identity(IE2_PACKAGE + "core/services/LocalizationService.kt",
                                   original.replace("plugin.saveResource(filePath, true)", "changed()"))

    def test_optional_translation_reader_uses_historical_language_directory(self):
        original = ('File(plugin.dataFolder, "lang")\n'
                    'File(plugin.dataFolder, "lang" + File.separator + langFile)')
        adapted = adapt_runtime_identity(IE2_PACKAGE + "core/services/IntegrationService.kt", original)
        self.assertEqual(adapted.count("UnifiedAssets.historicalDataFolder(plugin)"), 2)
        self.assertNotIn("plugin.dataFolder", adapted)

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

    def test_dormant_core_kotlin_is_preserved_outside_default_roots(self):
        dormant = self.core / DORMANT_KOTLIN
        self.write(dormant, "package net.guizhanss.fastmachines\n")
        data = dormant.read_bytes()
        sha = hashlib.sha1(b"blob " + str(len(data)).encode("ascii") + b"\0" + data).hexdigest()
        with patch("prepare_ie2_compile.DORMANT_BLOB", sha):
            stage(self.core, self.addon)
        self.assertFalse(dormant.exists())
        self.assertEqual((self.core / ".unified-probe-dormant" / DORMANT_KOTLIN).read_bytes(), data)
        self.assertTrue((self.core / self.kt.relative_to(self.addon)).is_file())
        self.assertNotIn("setSrcDirs", self.gradle.read_text())

    def test_unreviewed_core_kotlin_fails_before_staging(self):
        self.write(self.core / "src/main/kotlin/Unexpected.kt", "package unexpected\n")
        with self.assertRaisesRegex(ValueError, "Unreviewed preexisting"):
            stage(self.core, self.addon)
        self.assertFalse((self.core / self.kt.relative_to(self.addon)).exists())

    def test_dormant_blob_drift_fails_before_staging(self):
        dormant = self.core / DORMANT_KOTLIN
        self.write(dormant, "changed upstream source\n")
        with self.assertRaisesRegex(ValueError, "blob changed"):
            stage(self.core, self.addon)
        self.assertTrue(dormant.exists())
        self.assertFalse((self.core / self.kt.relative_to(self.addon)).exists())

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
