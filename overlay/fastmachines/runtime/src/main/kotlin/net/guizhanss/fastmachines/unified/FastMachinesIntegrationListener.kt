package net.guizhanss.fastmachines.unified

import net.guizhanss.fastmachines.core.services.IntegrationService
import org.bukkit.event.EventHandler
import org.bukkit.event.Listener
import org.bukkit.event.server.PluginDisableEvent
import org.bukkit.event.server.PluginEnableEvent

/** Bukkit can reflect this listener while optional provider event classes are absent. */
internal class FastMachinesIntegrationListener(private val service: IntegrationService) : Listener {
    @EventHandler fun enabled(event: PluginEnableEvent) {
        if (event.plugin.name == "SlimefunTranslation") service.refreshTranslation(true)
    }

    @EventHandler fun disabled(event: PluginDisableEvent) {
        if (event.plugin.name == "SlimefunTranslation") service.refreshTranslation(false)
    }
}
