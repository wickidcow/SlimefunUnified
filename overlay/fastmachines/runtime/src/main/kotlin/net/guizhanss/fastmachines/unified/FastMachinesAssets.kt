package net.guizhanss.fastmachines.unified

// Preserve module files and GuizhanLib-KT 0.2.0 ConfigField semantics (ybw0014).
import net.guizhanss.guizhanlib.kt.slimefun.config.ConfigField
import org.bukkit.configuration.file.YamlConfiguration
import java.io.File
import java.io.InputStream
import java.nio.file.FileAlreadyExistsException
import java.nio.file.Files
import java.nio.file.LinkOption.NOFOLLOW_LINKS
import java.nio.file.StandardCopyOption.REPLACE_EXISTING

internal object FastMachinesAssets {
    const val ROOT = "unified/addons/fastmachines"
    val languages = listOf("en-US", "hu", "ja", "vi", "zh-Hans", "zh-Hant")

    fun historicalDataFolder(hostFolder: File) = File(requireNotNull(hostFolder.parentFile), "FastMachines")

    fun open(relative: String): InputStream {
        require(relative.isNotEmpty() && relative.split('/').all {
            it.matches(Regex("[A-Za-z0-9_-]+(?:\\.[A-Za-z0-9_-]+)*"))
        }) { "Invalid FastMachines resource path" }
        return requireNotNull(FastMachinesAssets::class.java.getResourceAsStream("/$ROOT/$relative")) {
            "Missing FastMachines bundled resource: $relative"
        }
    }

    /** Install missing defaults only. Existing historical settings/translations keep their exact bytes. */
    fun installDefault(dataFolder: File, relative: String) {
        open(relative).use { input ->
            val base = dataFolder.toPath()
            val target = base.resolve(relative)
            var component = base
            check(!Files.isSymbolicLink(component)) { "FastMachines data folder is a symlink" }
            for (part in base.relativize(target)) {
                component = component.resolve(part)
                check(!Files.isSymbolicLink(component)) { "FastMachines resource is a symlink: $relative" }
            }
            if (Files.isRegularFile(target, NOFOLLOW_LINKS)) return
            check(!Files.exists(target, NOFOLLOW_LINKS)) { "FastMachines resource target is not a file: $relative" }
            Files.createDirectories(target.parent)
            val temporary = Files.createTempFile(target.parent, ".fastmachines-default-", ".tmp")
            try {
                Files.copy(input, temporary, REPLACE_EXISTING)
                try {
                    Files.move(temporary, target)
                } catch (existing: FileAlreadyExistsException) {
                    if (!Files.isRegularFile(target, NOFOLLOW_LINKS)) throw existing
                }
            } finally {
                Files.deleteIfExists(temporary)
            }
        }
    }
}

internal class FastMachinesPrimaryConfig(
    private val dataFolder: File,
    build: FastMachinesPrimaryConfig.() -> Unit,
) {
    private val fields = mutableListOf<ConfigField<*>>()
    private var current = read()

    init { build(this) }

    private fun read(): YamlConfiguration {
        FastMachinesAssets.installDefault(dataFolder, "config.yml")
        val loaded = YamlConfiguration().apply { load(File(dataFolder, "config.yml")) }
        val defaults = YamlConfiguration()
        FastMachinesAssets.open("config.yml").bufferedReader(Charsets.UTF_8).use { defaults.load(it) }
        loaded.setDefaults(defaults)
        return loaded
    }

    private fun <T> field(loader: (YamlConfiguration) -> T): ConfigField<T> =
        ConfigField { loader(current) }.also { fields.add(it) }

    fun boolean(path: String, default: Boolean) = field { it.getBoolean(path, default) }
    fun string(path: String, default: String) = field { it.getString(path) ?: default }
    fun int(path: String, default: Int, min: Int, max: Int) = field { it.getInt(path, default).coerceIn(min, max) }

    fun reload() {
        // A malformed replacement fails before publishing or invalidating cached fields.
        val replacement = read()
        current = replacement
        fields.forEach { it.reload() }
    }
}
