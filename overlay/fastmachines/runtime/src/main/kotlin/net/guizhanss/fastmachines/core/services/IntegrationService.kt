package net.guizhanss.fastmachines.core.services

// GPL-3.0: FastMachines 695ac4e, ybw0014 / AlbionMC; preserve provider/data identities.
import net.guizhanss.fastmachines.FastMachines
import net.guizhanss.fastmachines.implementation.listeners.TranslationListener
import net.guizhanss.fastmachines.unified.FastMachinesIntegrationListener
import net.guizhanss.fastmachines.unified.FastMachinesMessages
import net.guizhanss.slimefuntranslation.api.config.TranslationConfiguration
import net.guizhanss.slimefuntranslation.api.config.TranslationConfigurationDefaults
import net.guizhanss.slimefuntranslation.api.config.TranslationConfigurationFields
import net.guizhanss.slimefuntranslation.utils.FileUtils
import org.bukkit.command.CommandSender
import org.bukkit.configuration.file.YamlConfiguration
import org.bukkit.event.Listener
import java.io.File

class IntegrationService(private val plugin: FastMachines) {
    val infinityExpansionEnabled = plugin.isProviderEnabled("InfinityExpansion")
    val infinityExpansion2Enabled = plugin.isProviderEnabled("InfinityExpansion2")
    val slimeFrameEnabled = plugin.isProviderEnabled("SlimeFrame")
    var slimefunTranslationEnabled = false
        private set
    private var translationListener: Listener? = null
    private var generation = 0L

    init {
        plugin.registerListener(FastMachinesIntegrationListener(this))
        refreshTranslation(plugin.isProviderEnabled("SlimefunTranslation"))
    }

    /** Only optional Translation attaches late; item-producing providers need pre-registration ordering. */
    fun refreshTranslation(available: Boolean) {
        if (plugin.isClosed) return
        if (available == slimefunTranslationEnabled) return
        generation++
        translationListener?.let(plugin::unregisterListener)
        translationListener = null
        slimefunTranslationEnabled = false
        if (available) {
            translationListener = TranslationListener(plugin)
            slimefunTranslationEnabled = true
            val captured = generation
            FastMachines.scheduler().run {
                if (generation == captured) loadTranslations()
            }
        }
    }

    fun loadTranslations() {
        if (plugin.isClosed || !slimefunTranslationEnabled) return
        val fields = TranslationConfigurationFields.builder().items("items").build()
        val defaults = TranslationConfigurationDefaults.builder().name("FastMachines").prefix("FM_").build()
        val languages = FileUtils.listYamlFiles(File(plugin.dataFolder, "lang"))
        for (langFile in languages) {
            val file = File(plugin.dataFolder, "lang" + File.separator + langFile)
            val lang = langFile.replace(".yml", "")
            val fileConfig = YamlConfiguration.loadConfiguration(file)
            val cfg = TranslationConfiguration.fromFileConfiguration(lang, fileConfig, fields, defaults)
            cfg.ifPresent { it.register(plugin) }
        }
    }

    fun sendMessage(sender: CommandSender, key: String, vararg args: Any?) {
        sender.sendMessage(FastMachinesMessages.getMessage(sender, key, *args))
    }
}
