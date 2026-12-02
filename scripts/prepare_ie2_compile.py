#!/usr/bin/env python3
"""Stage exact IE2 sources and shared-host adapters in a disposable core."""
import argparse
import hashlib
from pathlib import Path
import re
import shutil
from ie2_lifecycle import adapt_lifecycle
from ie2_policy import adapt_policy
import scheduler_cancellation


def checked_tree(root, relative):
    path = root
    for component in Path(relative).parts:
        path = path / component
        if path.is_symlink():
            raise ValueError(f"Symlink at source boundary: {path}")
    if not path.is_dir():
        raise ValueError(f"Missing source tree: {path}")
    files = []
    for entry in path.rglob("*"):
        if entry.is_symlink():
            raise ValueError(f"Symlink in source tree: {entry}")
        if entry.is_file():
            files.append(entry)
        elif not entry.is_dir():
            raise ValueError(f"Non-regular source entry: {entry}")
    return path, sorted(files)


def replace_once(text, old, new):
    if text.count(old) != 1:
        raise ValueError(f"Pinned Gradle anchor drift: {old!r}")
    return text.replace(old, new, 1)


# Pinned Legacy is Java-only but carries one dormant, incomplete Kotlin file.
# Preserve it outside the compiler source roots in the disposable checkout.
DORMANT_KOTLIN = "src/main/kotlin/net/guizhanss/fastmachines/implementation/items/machines/base/BaseFastMachine.kt"
DORMANT_BLOB = "bafc021d6318435766a15c0126f19d76485a869e"


def dormant_source(core):
    root = core / "src/main/kotlin"
    if not root.exists():
        return None
    _, files = checked_tree(core, "src/main/kotlin")
    if not files:
        return None
    if [f.relative_to(core).as_posix() for f in files] != [DORMANT_KOTLIN]:
        raise ValueError("Unreviewed preexisting core Kotlin source; review pin")
    source = files[0]
    data = source.read_bytes()
    blob = hashlib.sha1(b"blob " + str(len(data)).encode("ascii") + b"\0" + data).hexdigest()
    if blob != DORMANT_BLOB:
        raise ValueError("Pinned dormant FastMachines blob changed; review required")
    target = core / ".unified-probe-dormant" / DORMANT_KOTLIN
    if target.exists():
        raise ValueError(f"Refusing dormant source overwrite: {target}")
    return source, target



IE2_PACKAGE = "src/main/kotlin/net/guizhanss/infinityexpansion2/"
ASSET_ROOT = "unified/addons/infinityexpansion2"
ASSET_HELPER = r'''package net.guizhanss.infinityexpansion2.utils

// Unified adapter; upstream IE2 sources and licenses remain unmodified.
import java.io.File
import java.io.InputStream
import io.github.bakedlibs.dough.config.Config
import org.bukkit.configuration.file.YamlConfiguration
import org.bukkit.plugin.Plugin
import java.nio.file.FileAlreadyExistsException
import java.nio.file.Files

/** Module-owned resources in a shared JAR must never fall back to core defaults. */
internal object UnifiedAssets {
    const val ROOT = "unified/addons/infinityexpansion2"

    /** Keep the existing standalone directory beside the shared plugin, not inside it. */
    fun historicalDataFolder(host: Plugin): File =
        File(requireNotNull(host.dataFolder.parentFile), "InfinityExpansion2")

    /** Preserve Dough's Config API, but never silently turn invalid YAML into an empty file. */
    fun auxiliaryConfig(dataFolder: File, relative: String): Config {
        require(relative in setOf("mob-simulation.yml", "mob-simulation-modern.yml", "machine-settings.yml"))
        installDefault(dataFolder, relative)
        return StrictModuleConfig(File(dataFolder, relative))
    }

    private fun readConfig(file: File): YamlConfiguration = YamlConfiguration().apply { load(file) }

    private class StrictModuleConfig(private val moduleFile: File) :
        Config(moduleFile, readConfig(moduleFile)) {
        override fun reload() {
            fileConfig = readConfig(moduleFile)
        }
    }

    fun open(relative: String): InputStream {
        require(relative.split('/').all { it.matches(Regex("[A-Za-z0-9_-]+(?:\\.[A-Za-z0-9_-]+)*")) }) {
            "Invalid IE2 resource path: $relative"
        }
        return requireNotNull(UnifiedAssets::class.java.getResourceAsStream("/$ROOT/$relative")) {
            "Missing IE2 bundled resource: $relative"
        }
    }

    /** Install a missing historical default without replacing operator-owned files. */
    fun installDefault(dataFolder: File, relative: String) {
        open(relative).use { input ->
            val target = dataFolder.toPath().resolve(relative)
            if (Files.isRegularFile(target)) return
            check(!Files.exists(target)) { "IE2 resource target is not a regular file: $target" }
            Files.createDirectories(target.parent)
            val temp = Files.createTempFile(target.parent, ".ie2-default-", ".tmp")
            try {
                Files.copy(input, temp, java.nio.file.StandardCopyOption.REPLACE_EXISTING)
                try {
                    // No REPLACE_EXISTING or ATOMIC_MOVE: never replace a concurrent owner's file.
                    Files.move(temp, target)
                } catch (e: FileAlreadyExistsException) {
                    if (!Files.isRegularFile(target)) throw e
                }
            } finally {
                Files.deleteIfExists(temp)
            }
        }
    }
}

// Module-owned primary configuration; retain GuizhanLib 0.2.0 ConfigField API (ybw0014).
internal class UnifiedPrimaryConfig(
    private val dataFolder: File,
    build: UnifiedPrimaryConfig.() -> Unit
) {
    private val fields = mutableListOf<net.guizhanss.guizhanlib.kt.slimefun.config.ConfigField<*>>()
    private var config = read()

    init { build(this) }

    private fun read(): YamlConfiguration {
        UnifiedAssets.installDefault(dataFolder, "config.yml")
        val loaded = YamlConfiguration().apply { load(File(dataFolder, "config.yml")) }

        // In-memory historical migration before shipped defaults are attached.
        // Do not rewrite administrator files or discard conflicting explicit settings.
        val version = loaded.getInt("version", 1)
        if (version < 2) {
            move(loaded, "balance.enable-researches", "enable-researches")
            move(loaded, "balance.singularity-cost-multiplier", "singularity.cost-multiplier")
            move(loaded, "balance.allow-sf-item-transform", "gear-transformer.allow-sf-items")
        }
        if (version < 3 && loaded.isSet("debug") && !loaded.isConfigurationSection("debug")) {
            val old = loaded.get("debug")
            require(old is Boolean) { "Invalid historical IE2 debug setting" }
            loaded.set("debug", null)
            loaded.set("debug.enabled", old)
        }
        if (version < 3) loaded.set("version", 3)
        val defaults = YamlConfiguration()
        UnifiedAssets.open("config.yml").bufferedReader(Charsets.UTF_8).use { defaults.load(it) }
        loaded.setDefaults(defaults)
        return loaded
    }

    private fun move(config: YamlConfiguration, from: String, to: String) {
        if (!config.isSet(from)) return
        val value = config.get(from)
        require(!config.isSet(to) || config.get(to) == value) {
            "Conflicting historical IE2 configuration: $from and $to"
        }
        config.set(to, value)
        config.set(from, null)
    }

    private fun <T> field(loader: (YamlConfiguration) -> T):
        net.guizhanss.guizhanlib.kt.slimefun.config.ConfigField<T> =
        net.guizhanss.guizhanlib.kt.slimefun.config.ConfigField { loader(config) }.also { fields.add(it) }

    fun boolean(path: String, default: Boolean) = field { it.getBoolean(path, default) }
    fun string(path: String, default: String) = field { it.getString(path) ?: default }
    fun int(path: String, default: Int, min: Int, max: Int) =
        field { it.getInt(path, default).coerceIn(min, max) }
    fun double(path: String, default: Double, min: Double, max: Double) =
        field { it.getDouble(path, default).coerceIn(min, max) }
    fun <T> custom(loader: (YamlConfiguration) -> T) = field(loader)

    fun reload() {
        config = read()
        fields.forEach { it.reload() }
    }
}
'''


def adapt_bootstrap(code):
    """Remove standalone-only bootstrap from the staged implementation.

    The shared artifact resolves libraries at build time. Do not download
    Kotlin on server startup or start independent bStats telemetry.
    Keep the lifecycle entrypoint unregistered until the host adapter is ready.
    """
    for imp in (
        "net.byteflux.libby.Library",
        "net.guizhanss.guizhanlib.libraries.BukkitLibraryManager",
        "org.bstats.bukkit.Metrics",
        "org.bstats.charts.SimplePie",
    ):
        code = replace_once(code, f"import {imp}\n", "")
    start = "    override fun load() {\n"
    end = "\n    override fun enable() {"
    if code.count(start) != 1 or code.count(end) != 1:
        raise ValueError("Pinned IE2 load lifecycle drift")
    old = code[code.index(start):code.index(end)]
    if "manager.loadLibrary(" not in old or '"kotlin-reflect"' not in old:
        raise ValueError("Pinned IE2 library bootstrap drift")
    code = replace_once(code, old, "    override fun load() {\n        // Unified supplies Kotlin and reviewed dependencies at build time.\n    }\n")
    code = replace_once(code, "\n        // Metrics setup\n        setupMetrics()\n", "\n")
    code = replace_once(code, """    private fun setupMetrics() {
        val metrics = Metrics(this, 23025)

        metrics.addCustomChart(SimplePie("autoUpdate") { configService.autoUpdate.value.toString() })
    }

""", "")
    return code


# These pinned constructors use the plugin only as a Bukkit event, task,
# service or logging owner. Accept the actual shared host without fabricating
# a standalone JavaPlugin. The call sites will switch owners at lifecycle wiring.
HOST_OWNER_CONSTRUCTORS = {
    "implementation/listeners/ArmorItemListener.kt": (
        "class ArmorItemListener(plugin: InfinityExpansion2)",
        "class ArmorItemListener(plugin: org.bukkit.plugin.Plugin)",
    ),
    "implementation/listeners/BowItemListener.kt": (
        "class BowItemListener(plugin: InfinityExpansion2)",
        "class BowItemListener(plugin: org.bukkit.plugin.Plugin)",
    ),
    "implementation/listeners/InfinityMatrixListener.kt": (
        "class InfinityMatrixListener(plugin: InfinityExpansion2)",
        "class InfinityMatrixListener(plugin: org.bukkit.plugin.Plugin)",
    ),
    "implementation/listeners/SlimefunRegistryListener.kt": (
        "class SlimefunRegistryListener(plugin: InfinityExpansion2)",
        "class SlimefunRegistryListener(plugin: org.bukkit.plugin.Plugin)",
    ),
    "implementation/listeners/TranslationsLoadListener.kt": (
        "class TranslationsLoadListener(plugin: InfinityExpansion2)",
        "class TranslationsLoadListener(plugin: org.bukkit.plugin.Plugin)",
    ),
    "implementation/listeners/VeinMinerListener.kt": (
        "class VeinMinerListener(plugin: InfinityExpansion2)",
        "class VeinMinerListener(plugin: org.bukkit.plugin.Plugin)",
    ),
    "core/migration/LegacyMigrationService.kt": (
        "class LegacyMigrationService(private val plugin: InfinityExpansion2)",
        "class LegacyMigrationService(private val plugin: org.bukkit.plugin.Plugin)",
    ),
    "core/services/DebugService.kt": (
        "class DebugService(private val plugin: InfinityExpansion2)",
        "class DebugService(private val plugin: org.bukkit.plugin.Plugin)",
    ),
    "core/migration/LegacyAddonDoctorBridge.kt": (
        "fun register(plugin: InfinityExpansion2)",
        "fun register(plugin: org.bukkit.plugin.Plugin)",
    ),
    "core/migration/LegacyMigrationProviderBridge.kt": (
        "fun register(plugin: InfinityExpansion2)",
        "fun register(plugin: org.bukkit.plugin.Plugin)",
    ),
    "core/migration/LegacyBlockMigrationProviderBridge.kt": (
        "fun register(plugin: InfinityExpansion2)",
        "fun register(plugin: org.bukkit.plugin.Plugin)",
    ),
}
DOCTOR_BRIDGES = {
    "core/migration/LegacyAddonDoctorBridge.kt",
    "core/migration/LegacyMigrationProviderBridge.kt",
    "core/migration/LegacyBlockMigrationProviderBridge.kt",
}


def adapt_host_owner(relative, code):
    if not relative.startswith(IE2_PACKAGE):
        return code
    module_path = relative[len(IE2_PACKAGE):]
    if module_path in HOST_OWNER_CONSTRUCTORS:
        old, new = HOST_OWNER_CONSTRUCTORS[module_path]
        code = replace_once(code, old, new)
    if module_path in DOCTOR_BRIDGES:
        # Unified compiles with core itself: no dependency on the Bukkit
        # descriptor name, and no change to service names or provider logic.
        code = replace_once(
            code,
            '        val slimefun = plugin.server.pluginManager.getPlugin("Slimefun") ?: return\n'
            '        val loader = slimefun.javaClass.classLoader',
            '        val loader = io.github.thebusybiscuit.slimefun4.implementation.Slimefun::class.java.classLoader',
        )
    return code


def adapt_localization(code):
    """Keep language priority, colored text and item identities without JavaPlugin.

    Based on GuizhanLib Localization/MinecraftLocalization/SlimefunLocalization
    by ybw0014 (2.5.0, edd5ecd84c822118279c06c3f12597d53d751264).
    The IE2 module owns its files and never writes back parsed translations.
    """
    code = replace_once(code, "import net.guizhanss.guizhanlib.slimefun.addon.SlimefunLocalization\n",
                        "import io.github.thebusybiscuit.slimefun4.api.items.SlimefunItemStack\n"
                        "import io.github.thebusybiscuit.slimefun4.api.recipes.RecipeType\n"
                        "import io.github.thebusybiscuit.slimefun4.utils.SlimefunUtils\n"
                        "import org.bukkit.Material\n"
                        "import org.bukkit.NamespacedKey\n"
                        "import org.bukkit.configuration.file.YamlConfiguration\n"
                        "import java.util.Locale\n"
                        "import net.guizhanss.infinityexpansion2.utils.UnifiedAssets\n")
    code = replace_once(code, "import net.guizhanss.infinityexpansion2.InfinityExpansion2\n", "")
    code = replace_once(code, '''    private val plugin: InfinityExpansion2,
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
    }''', '''    private val dataFolder: File,
    jarFile: File
) {
    // Preserve GuizhanLib's first-language-wins lookup and historical IE_ IDs.
    // Shipped defaults supplement, but never rewrite, administrator translations.
    private val bundled = listYmlFilesInJar(jarFile, UnifiedAssets.ROOT + "/" + FOLDER_NAME).toSet()
    private val languages = linkedMapOf<String, YamlConfiguration>()
    var idPrefix = ""
    var itemGroupKey = "categories"
    var itemsKey = "items"
    var recipesKey = "recipes"

    init {
        check("en.yml" in bundled) { "Missing IE2 default language in shared JAR" }
        bundled.sorted().forEach { UnifiedAssets.installDefault(dataFolder, "$FOLDER_NAME/$it") }
    }

    fun addLanguage(lang: String) {
        require(lang.matches(Regex("[A-Za-z0-9_-]+"))) { "Invalid IE2 language identifier" }
        val filename = "$lang.yml"
        val relative = "$FOLDER_NAME/$filename"
        val file = File(dataFolder, relative)
        if (filename in bundled) UnifiedAssets.installDefault(dataFolder, relative)
        if (!file.exists()) return // unsupported configured language: use English fallback
        val loaded = YamlConfiguration().apply { load(file) }
        if (filename in bundled) {
            val defaults = YamlConfiguration()
            UnifiedAssets.open(relative).bufferedReader(Charsets.UTF_8).use { defaults.load(it) }
            loaded.setDefaults(defaults)
        }
        languages[lang] = loaded
    }

    fun getString(path: String): String =
        ChatUtil.color(languages.values.firstNotNullOfOrNull { it.getString(path) } ?: "")

    fun getStringList(path: String): List<String> =
        ChatUtil.color(languages.values.firstNotNullOfOrNull {
            it.getStringList(path).takeIf { list -> list.isNotEmpty() }
        } ?: emptyList<String>())

    fun getStringArray(path: String): Array<String> = getStringList(path).toTypedArray()

    fun getItemBy(key: String, id: String, item: ItemStack, vararg extraLore: String): SlimefunItemStack =
        SlimefunItemStack(
            (idPrefix + id).uppercase(Locale.ROOT),
            item,
            getString("$key.$id.name"),
            *(getStringList("$key.$id.lore") + extraLore).toTypedArray()
        )

    fun getItemBy(key: String, id: String, material: Material, vararg extraLore: String) =
        getItemBy(key, id, ItemStack(material), *extraLore)

    fun getItemBy(key: String, id: String, texture: String, vararg extraLore: String) =
        getItemBy(key, id, SlimefunUtils.getCustomHead(texture), *extraLore)

    fun getItem(id: String, item: ItemStack, vararg extraLore: String) =
        getItemBy(itemsKey, id, item, *extraLore)

    fun getItem(id: String, material: Material, vararg extraLore: String) =
        getItemBy(itemsKey, id, material, *extraLore)

    fun getItem(id: String, texture: String, vararg extraLore: String) =
        getItemBy(itemsKey, id, texture, *extraLore)

    fun getItemGroupItem(id: String, item: ItemStack) = getItemBy(itemGroupKey, id, item)
    fun getItemGroupItem(id: String, material: Material) = getItemBy(itemGroupKey, id, material)
    fun getItemGroupItem(id: String, texture: String) = getItemBy(itemGroupKey, id, texture)

    private fun recipeKey(id: String) =
        requireNotNull(NamespacedKey.fromString("infinityexpansion2:$id"))

    fun getRecipeType(id: String, item: ItemStack, vararg extraLore: String) =
        RecipeType(recipeKey(id), getItemBy(recipesKey, id, item, *extraLore))

    fun getRecipeType(id: String, material: Material, vararg extraLore: String) =
        getRecipeType(id, ItemStack(material), *extraLore)

    fun getRecipeType(id: String, texture: String, vararg extraLore: String) =
        getRecipeType(id, SlimefunUtils.getCustomHead(texture), *extraLore)''')
    return code


def adapt_runtime_identity(relative, code):
    """Keep historical keys and route resources to IE2, not the shared core."""
    code = adapt_host_owner(relative, code)
    if relative == IE2_PACKAGE + "utils/bukkitext/NamespacedKeyExt.kt":
        code = replace_once(code, "import net.guizhanss.infinityexpansion2.InfinityExpansion2\n", "")
        code = replace_once(
            code,
            "NamespacedKey(InfinityExpansion2.instance, StringUtil.dehumanize(key).lowercase(Locale.ENGLISH))",
            'requireNotNull(NamespacedKey.fromString("infinityexpansion2:" + StringUtil.dehumanize(key).lowercase(Locale.ENGLISH)))',
        )
    elif relative == IE2_PACKAGE + "implementation/tasks/InfinityMatrixTask.kt":
        # Global scheduler enumerates online players; only their own entity
        # scheduler may inspect inventory or change flight state on Folia.
        code = replace_once(code, "import java.util.UUID", "import java.util.UUID\nimport java.util.concurrent.ConcurrentHashMap")
        code = replace_once(code, "class InfinityMatrixTask : Runnable {", """class InfinityMatrixTask(
    private val plugin: org.bukkit.plugin.Plugin
) : Runnable, AutoCloseable {""")
        code = replace_once(code, """    init {
        InfinityExpansion2.scheduler().repeat(20 * 20, this)
    }""", """    @Volatile private var closed = false
    private val periodicTask = Bukkit.getGlobalRegionScheduler().runAtFixedRate(plugin, { run() }, 400L, 400L)

    override fun close() {
        closed = true
        periodicTask.cancel()
    }""")
        code = replace_once(code, """        for (p in Bukkit.getOnlinePlayers()) {
            val uuid = p.uniqueId

            // only check for active players""", """        if (closed) return
        for (p in Bukkit.getOnlinePlayers()) {
            val uuid = p.uniqueId
            if (!ACTIVE_PLAYERS.contains(uuid) || !PENDING_CHECKS.add(uuid)) continue
            // The retired callback only releases the bookkeeping token;
            // it must never touch a retired entity or world.
            val task = p.scheduler.run(plugin, {
                try {
                    if (!closed) checkFlight(p)
                } finally {
                    PENDING_CHECKS.remove(uuid)
                }
            }, { PENDING_CHECKS.remove(uuid) })
            if (task == null) PENDING_CHECKS.remove(uuid)
        }
    }

    private fun checkFlight(p: org.bukkit.entity.Player) {
            val uuid = p.uniqueId

            // only check for active players""")
        code = replace_once(code, "if (!ACTIVE_PLAYERS.contains(uuid)) continue", "if (!ACTIVE_PLAYERS.contains(uuid)) return")
        code = replace_once(code, """                ACTIVE_PLAYERS.remove(uuid)
                continue""", """                ACTIVE_PLAYERS.remove(uuid)
                return""")
        code = replace_once(code, """        }
    }

    companion object {

        val ACTIVE_PLAYERS = mutableSetOf<UUID>()""", """    }

    companion object {

        val ACTIVE_PLAYERS: MutableSet<UUID> = ConcurrentHashMap.newKeySet()
        private val PENDING_CHECKS: MutableSet<UUID> = ConcurrentHashMap.newKeySet()""")
    elif relative == IE2_PACKAGE + "InfinityExpansion2.kt":
        # Route auxiliary configuration through the original addon data folder,
        # independent of the future host plugin name. Primary DSL remains standalone-bound.
        code = replace_once(code, "import java.util.logging.Level\n",
                            "import java.util.logging.Level\n"
                            "import net.guizhanss.infinityexpansion2.utils.UnifiedAssets\n")
        code = replace_once(code, "configService = ConfigService(this)",
                            "configService = ConfigService(UnifiedAssets.historicalDataFolder(this))")
        code = replace_once(code, "LocalizationService(this, file)",
                            "LocalizationService(UnifiedAssets.historicalDataFolder(this), file)")
        # Retain the scheduler handle until the shared-host lifecycle replaces
        # this standalone entry point. Never cancel other modules' tasks.
        code = replace_once(code, "    override fun disable() {\n        // no disable\n    }",
                            "    override fun disable() {\n        matrixTask?.close()\n        matrixTask = null\n    }")
        code = replace_once(code, "    private fun setupTasks() {\n        InfinityMatrixTask()\n    }",
                            "    private var matrixTask: InfinityMatrixTask? = null\n\n"
                            "    private fun setupTasks() {\n        check(matrixTask == null)\n"
                            "        matrixTask = InfinityMatrixTask(this)\n    }")
    elif relative == IE2_PACKAGE + "utils/tags/TagParser.kt":
        code = replace_once(code, "import net.guizhanss.infinityexpansion2.InfinityExpansion2",
                            "import net.guizhanss.infinityexpansion2.utils.UnifiedAssets")
        code = replace_once(code, 'val path = "/tags/"', 'val path = "tags/"')
        code = replace_once(code, '''            val stream = InfinityExpansion2::class.java.getResourceAsStream(path)
                ?: error("Tag file not found within jar: $path")
            val reader = JsonReader(InputStreamReader(stream, StandardCharsets.UTF_8))
            val root = JsonParser.parseReader(reader).asJsonObject''', '''            val root = UnifiedAssets.open(path).use { stream ->
                JsonReader(InputStreamReader(stream, StandardCharsets.UTF_8)).use { reader ->
                    JsonParser.parseReader(reader).asJsonObject
                }
            }''')
    elif relative == IE2_PACKAGE + "core/services/ConfigService.kt":
        code = replace_once(code, "import io.github.bakedlibs.dough.config.Config\n", "")
        code = replace_once(code, "import net.guizhanss.infinityexpansion2.InfinityExpansion2\n",
                            "import net.guizhanss.infinityexpansion2.InfinityExpansion2\n"
                            "import net.guizhanss.infinityexpansion2.utils.UnifiedAssets\n"
                            "import java.io.File\n")
        code = replace_once(code, "class ConfigService(plugin: InfinityExpansion2) {",
                            "class ConfigService(private val dataFolder: File) {")
        for imp in ("net.guizhanss.guizhanlib.kt.slimefun.config.addonConfig",
                    "net.guizhanss.guizhanlib.kt.slimefun.config.migration.configMigrations"):
            code = replace_once(code, f"import {imp}\n", "")
        code = replace_once(code, """    private val configMigrations = configMigrations {
        add(1, 2) {
            move("balance.enable-researches", "enable-researches")
            move("balance.singularity-cost-multiplier", "singularity.cost-multiplier")
            move("balance.allow-sf-item-transform", "gear-transformer.allow-sf-items")
        }
        add(2, 3) {
            move("debug", "debug.enabled")
        }
    }

""", "")
        code = replace_once(code, 'addonConfig(plugin, "config.yml", configMigrations) {',
                            'net.guizhanss.infinityexpansion2.utils.UnifiedPrimaryConfig(dataFolder) {')
        for asset in ("mob-simulation.yml", "mob-simulation-modern.yml", "machine-settings.yml"):
            code = replace_once(code, f'Config(plugin, "{asset}")',
                                f'UnifiedAssets.auxiliaryConfig(dataFolder, "{asset}")')
        code = replace_once(code, '''        if (!mobSimConfig.file.exists()) {
            plugin.saveResource("mob-simulation.yml", false)
        }
        if (!modernMobSimConfig.file.exists()) {
            plugin.saveResource("mob-simulation-modern.yml", false)
        }
        if (!machineSettingsConfig.file.exists()) {
            plugin.saveResource("machine-settings.yml", false)
        }
''', "")
        code = replace_once(code, "mergeBundledModernMobSimulationCards(plugin)", "mergeBundledModernMobSimulationCards()")
        code = replace_once(code, "private fun mergeBundledModernMobSimulationCards(plugin: InfinityExpansion2)",
                            "private fun mergeBundledModernMobSimulationCards()")
        code = replace_once(code, 'plugin.getResource("mob-simulation-modern.yml")?.use',
                            'UnifiedAssets.open("mob-simulation-modern.yml").use')
        code = replace_once(code, '        } ?: return\n\n        var changed', '        }\n\n        var changed')
    elif relative == IE2_PACKAGE + "core/services/LocalizationService.kt":
        code = adapt_localization(code)
    elif relative == IE2_PACKAGE + "core/services/IntegrationService.kt":
        code = replace_once(code, 'File(plugin.dataFolder, "lang")',
                            'File(net.guizhanss.infinityexpansion2.utils.UnifiedAssets.historicalDataFolder(plugin), "lang")')
        code = replace_once(code, 'File(plugin.dataFolder, "lang" + File.separator + langFile)',
                            'File(net.guizhanss.infinityexpansion2.utils.UnifiedAssets.historicalDataFolder(plugin), "lang" + File.separator + langFile)')
    return code


def stage(core, addon):
    # Preflight every source and resource before copying. Source packages remain intact.
    dormant = dormant_source(core)
    planned = []
    seen = set()
    for language in ("java", "kotlin"):
        relative = f"src/main/{language}"
        for source_root, files in [checked_tree(addon, relative)]:
            for source in files:
                if source.suffix != (".java" if language == "java" else ".kt"):
                    raise ValueError(f"Unexpected source file: {source}")
                rel = source.relative_to(source_root)
                if rel.parts[:3] != ("net", "guizhanss", "infinityexpansion2"):
                    raise ValueError(f"Unreviewed IE2 source package: {rel}")
                target = core / relative / rel
                key = target.relative_to(core).as_posix().casefold()
                if key in seen or target.exists():
                    raise ValueError(f"Source collision: {target}")
                seen.add(key)
                planned.append((source, target))
    resources, files = checked_tree(addon, "src/main/resources")
    for source in files:
        rel = source.relative_to(resources)
        if source.suffix not in (".yml", ".json"):
            raise ValueError(f"Unreviewed IE2 resource: {rel}")
        target = core / "src/main/resources/unified/addons/infinityexpansion2" / rel
        key = target.relative_to(core).as_posix().casefold()
        if key in seen or target.exists():
            raise ValueError(f"Resource collision: {target}")
        seen.add(key)
        planned.append((source, target))
    license_file = addon / "LICENSE"
    if license_file.is_symlink() or not license_file.is_file():
        raise ValueError("Missing original IE2 license")
    if "Version 3, 29 June 2007" not in license_file.read_text(encoding="utf-8"):
        raise ValueError("IE2 license changed; review required")
    planned.append((license_file, core / "src/main/resources/unified/addons/infinityexpansion2/COPYING-GPLv3"))

    helper = core / IE2_PACKAGE / "utils/UnifiedAssets.kt"
    if helper.exists() or helper.relative_to(core).as_posix().casefold() in seen:
        raise ValueError(f"IE2 asset helper collision: {helper}")

    overlay = Path(__file__).resolve().parents[1] / "overlay/ie2"
    overlay_root, overlay_files = checked_tree(overlay, "src/main/kotlin")
    entrypoint = overlay_root / "net/guizhanss/infinityexpansion2/InfinityExpansion2.kt"
    for source in overlay_files:
        if source == entrypoint:
            continue
        target = core / "src/main/kotlin" / source.relative_to(overlay_root)
        if source.suffix != ".kt" or target.exists() or target.relative_to(core).as_posix().casefold() in seen:
            raise ValueError(f"IE2 lifecycle source collision: {target}")
        seen.add(target.relative_to(core).as_posix().casefold())
        planned.append((source, target))

    # Compile the same real access-policy sources used by the full assembler.
    project = Path(__file__).resolve().parents[1]
    scheduler_plan = scheduler_cancellation.plan(core, project)
    policy_root = project / "src/main/java"
    policy_files = sorted((policy_root / "com/wickidcow/slimefununified/policy").glob("*.java"))
    runtime = "com/wickidcow/slimefununified/runtime/UnifiedRuntime.java"
    for source, target in [(f, core / "src/main/java" / f.relative_to(policy_root)) for f in policy_files] + [
        (project / "overlay/src/main/java" / runtime, core / "src/main/java" / runtime)
    ]:
        if target.exists() or target.relative_to(core).as_posix().casefold() in seen:
            raise ValueError(f"IE2 policy source collision: {target}")
        seen.add(target.relative_to(core).as_posix().casefold())
        planned.append((source, target))
    receipt_source = overlay / "runtime-receipt.gradle.kts"
    receipt_target = core / "unified/ie2-runtime-receipt.gradle.kts"
    if receipt_target.exists():
        raise ValueError("IE2 runtime receipt build script collision")
    planned.append((receipt_source, receipt_target))

    build = core / "build.gradle.kts"
    text = build.read_text(encoding="utf-8")
    text = replace_once(text, '    java\n    `maven-publish`', '    java\n    kotlin("jvm") version "2.3.21"\n    `maven-publish`')
    text = replace_once(text, "    withSourcesJar()", """    sourceCompatibility = JavaVersion.VERSION_25
    targetCompatibility = JavaVersion.VERSION_25
    withSourcesJar()""")
    # Core's upstream Java 21 bytecode floor is not needed for this 26.3-only probe.
    if text.count("options.release.set(21)") != 2:
        raise ValueError("Pinned Java release anchors changed")
    text = text.replace("options.release.set(21)", "options.release.set(25)")
    text = replace_once(text, "repositories {\n    mavenCentral()", """kotlin {
    jvmToolchain(25)
    // Keep the default mixed Java/Kotlin roots: Kotlin must see the core Java
    // sources before javac runs. The pinned dormant Kotlin file is staged aside.
    compilerOptions {
        javaParameters = true
        jvmTarget = org.jetbrains.kotlin.gradle.dsl.JvmTarget.JVM_25
    }
}

repositories {
    mavenCentral()
    maven("https://central.sonatype.com/repository/maven-snapshots/")
    maven("https://repo.alessiodp.com/releases/")""")
    text = replace_once(text, "dependencies {\n    // Primary compatibility target:", """dependencies {
    implementation(kotlin("stdlib"))
    implementation(kotlin("reflect"))
    implementation("net.guizhanss:guizhanlib-all:2.5.0")
    implementation("net.guizhanss:guizhanlib-kt-all:0.2.0")
    implementation("com.jeff-media:MorePersistentDataTypes:2.4.0")
    compileOnly("net.guizhanss:SlimefunTranslation:e03b01a7b7") { isTransitive = false }
    compileOnly("com.github.schntgaispock:SlimeHUD:1.3.0") { isTransitive = false }
    // Primary compatibility target:""")

    # The aggregate embeds both pinned core GuizhanLib modules byte-for-byte.
    for dependency in ("updater", "minecraft"):
        text = replace_once(text, f"    implementation(libs.guizhanlib.{dependency})\n", "")
    text = replace_once(text, '    relocate("org.bstats", "io.github.thebusybiscuit.slimefun4.libraries.bstats")', '''    relocate("org.bstats", "io.github.thebusybiscuit.slimefun4.libraries.bstats")
    relocate("net.byteflux.libby", "io.github.thebusybiscuit.slimefun4.libraries.libby")
    relocate("com.jeff_media.morepersistentdatatypes", "io.github.thebusybiscuit.slimefun4.libraries.morepersistentdatatypes")
    // Reflection discovers IE2 item constructors. Keep Kotlin unrelocated and
    // unminimized, with metadata and service providers intact.
    mergeServiceFiles()
    filesMatching("META-INF/services/**") {
        duplicatesStrategy = DuplicatesStrategy.INCLUDE
    }
    failOnDuplicateEntries = true''')
    text += '\n// Actual dependency bytes; optional providers are not packaged.\napply(from = "unified/ie2-runtime-receipt.gradle.kts")\n'
    text += '\n// Shared scheduler cleanup regressions use the current production classes and API.\napply(from = "unified/scheduling/scheduler-tests.gradle.kts")\n'

    # The standalone sources compile against relocated packages in a released core JAR.
    # In a shared source set these libraries have their original pre-Shadow names.
    prefix = "io.github.thebusybiscuit.slimefun4.libraries."
    mappings = {
        "dough": "io.github.bakedlibs.dough",
        "paperlib": "io.papermc.lib",
        "guizhanlib": "net.guizhanss.guizhanlib",
        "commons.lang": "org.apache.commons.lang",
        "bstats": "org.bstats",
        "unirest": "kong.unirest",
    }
    if dormant:
        source, target = dormant
        target.parent.mkdir(parents=True, exist_ok=True)
        source.rename(target)
    for source, target in planned:
        if target.exists():
            raise ValueError(f"Refusing overwrite: {target}")
        target.parent.mkdir(parents=True, exist_ok=True)
        if source.suffix in (".kt", ".java"):
            code = source.read_text(encoding="utf-8")
            for old, new in mappings.items():
                code = re.sub(r"(?m)^(import\s+)" + re.escape(prefix + old) + r"(?=\.)", lambda m: m.group(1) + new, code)
            if target.relative_to(core).as_posix() == (
                "src/main/kotlin/net/guizhanss/infinityexpansion2/"
                "implementation/items/storage/StorageUnit.kt"
            ):
                # The external Kotlin extension returns the standalone core's
                # relocated Dough class. Use the shared source-set type instead.
                # BlockPosition's constructors are used by the pinned core itself.
                code = replace_once(
                    code,
                    "import net.guizhanss.guizhanlib.kt.slimefun.extensions.position\n",
                    "",
                )
                code += (
                    "\n// Unified mixed-source adapter: identical block-coordinate identity.\n"
                    "private val Block.position: BlockPosition get() = BlockPosition(this)\n"
                    "private val BlockMenu.position: BlockPosition get() = BlockPosition(location)\n"
                )
            relative = target.relative_to(core).as_posix()
            if relative == IE2_PACKAGE + "InfinityExpansion2.kt":
                data = source.read_bytes()
                blob = hashlib.sha1(b"blob " + str(len(data)).encode("ascii") + b"\0" + data).hexdigest()
                if blob != "4dde3093802be5e8a8054d95ed2e6655545858c6":
                    raise ValueError("Pinned IE2 entrypoint changed; review shared lifecycle before staging")
                code = entrypoint.read_text(encoding="utf-8")
            else:
                code = adapt_runtime_identity(relative, code)
                code = adapt_lifecycle(relative, code)
                code = adapt_policy(relative, code)
            target.write_text(code, encoding="utf-8")
        else:
            shutil.copyfile(source, target)
    helper.parent.mkdir(parents=True, exist_ok=True)
    helper.write_text(ASSET_HELPER, encoding="utf-8")
    scheduler_cancellation.apply_plan(core, scheduler_plan)
    build.write_text(text, encoding="utf-8")
    print(f"Staged {len(planned)} pinned IE2 source/resource/license files with shared-host lifecycle.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("core", type=Path)
    parser.add_argument("addon", type=Path)
    args = parser.parse_args()
    stage(args.core.resolve(), args.addon.resolve())
