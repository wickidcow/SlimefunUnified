package net.guizhanss.fastmachines.core.services

// GPL-3.0: FastMachines (ybw0014 / AlbionMC) shared-host resource adaptation.
// The used lookup surface follows GuizhanLib 2.5.0 Localization/SlimefunLocalization
// by ybw0014; module-owned YAML replaces its JavaPlugin-bound file loader.
import io.github.thebusybiscuit.slimefun4.api.items.SlimefunItemStack
import io.github.thebusybiscuit.slimefun4.utils.SlimefunUtils
import net.guizhanss.fastmachines.FastMachines
import net.guizhanss.fastmachines.unified.FastMachinesAssets
import net.guizhanss.fastmachines.utils.toId
import net.guizhanss.guizhanlib.minecraft.utils.ChatUtil
import org.bukkit.Material
import org.bukkit.command.CommandSender
import org.bukkit.configuration.file.YamlConfiguration
import org.bukkit.inventory.ItemStack
import java.io.File
import java.text.MessageFormat
import java.util.Locale

class LocalizationService(private val plugin: FastMachines) {
    private val languages = linkedMapOf<String, YamlConfiguration>()
    var idPrefix = ""

    init {
        FastMachinesAssets.languages.forEach {
            FastMachinesAssets.installDefault(plugin.dataFolder, "$FOLDER_NAME/$it.yml")
        }
    }

    fun addLanguage(lang: String) {
        require(lang.matches(Regex("[A-Za-z0-9_-]+"))) { "Invalid FastMachines language identifier" }
        val relative = "$FOLDER_NAME/$lang.yml"
        if (lang in FastMachinesAssets.languages) FastMachinesAssets.installDefault(plugin.dataFolder, relative)
        val file = File(plugin.dataFolder, relative)
        if (!file.exists()) return
        val loaded = YamlConfiguration().apply { load(file) }
        if (lang in FastMachinesAssets.languages) {
            val defaults = YamlConfiguration()
            FastMachinesAssets.open(relative).bufferedReader(Charsets.UTF_8).use { defaults.load(it) }
            loaded.setDefaults(defaults)
        }
        languages[lang] = loaded
    }

    fun getString(key: String): String =
        ChatUtil.color(languages.values.firstNotNullOfOrNull { it.getString(key) } ?: "")

    fun getString(key: String, vararg args: Any?): String = MessageFormat.format(getString(key), *args)

    fun getStringList(key: String): List<String> = ChatUtil.color(languages.values.firstNotNullOfOrNull {
        it.getStringList(key).takeIf { values -> values.isNotEmpty() }
    } ?: emptyList<String>())

    // getItemBy preserves the caller's YAML key case; only Slimefun IDs are uppercased.
    fun getItem(id: String, item: ItemStack, vararg extraLore: String) = SlimefunItemStack(
        (idPrefix + id).uppercase(Locale.ROOT), item, getString("items.$id.name"),
        *(getStringList("items.$id.lore") + extraLore).toTypedArray(),
    )

    fun getItem(id: String, material: Material, vararg extraLore: String) =
        getItem(id, ItemStack(material), *extraLore)

    fun getItem(id: String, texture: String, vararg extraLore: String) =
        getItem(id, SlimefunUtils.getCustomHead(texture), *extraLore)

    fun getItemName(itemId: String, vararg args: Any?) = getString("items.${itemId.toId()}.name", *args)
    fun getItemLore(itemId: String): List<String> = getStringList("items.${itemId.toId()}.lore")

    fun sendMessage(sender: CommandSender, key: String, vararg args: Any) {
        if (FastMachines.integrationService.slimefunTranslationEnabled) {
            FastMachines.integrationService.sendMessage(sender, key, *args)
        } else {
            ChatUtil.send(sender, MessageFormat.format(getString("messages.$key"), *args))
        }
    }

    companion object {
        const val FOLDER_NAME = "lang"
    }
}
