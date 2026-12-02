package net.guizhanss.infinityexpansion2.utils

// GPL-3.0. Adapted from SlimefunTranslation's MessageFactory by ybw0014,
// e03b01a7b7fc62ccb36fa2e7ef7d6193d7f28ee8. Preserve its lookup/fallback behavior,
// using the IE2 addon identity instead of the shared Bukkit plugin's name.
import net.guizhanss.guizhanlib.minecraft.utils.ChatUtil
import net.guizhanss.infinityexpansion2.InfinityExpansion2
import net.guizhanss.slimefuntranslation.SlimefunTranslation
import net.guizhanss.slimefuntranslation.utils.TranslationUtils
import org.bukkit.command.CommandSender
import org.bukkit.entity.Player
import java.text.MessageFormat

internal object UnifiedMessages {
    fun getMessage(sender: CommandSender, key: String, vararg args: Any): String {
        val user = if (sender is Player) SlimefunTranslation.getUserService().getUser(sender) else null
        val translations = SlimefunTranslation.getRegistry().messageTranslations[InfinityExpansion2.instance.name]
            ?: return key
        val translation = TranslationUtils.findTranslation(translations, user, key)
        if (translation.isEmpty) return key
        var message = MessageFormat.format(translation.get(), *args)
        if (user != null) message = SlimefunTranslation.getIntegrationService().applyPlaceholders(user, message)
        return ChatUtil.color(message)
    }
}
