package net.guizhanss.infinityexpansion2.utils

import net.guizhanss.infinityexpansion2.core.services.IntegrationService
import org.bukkit.event.EventHandler
import org.bukkit.event.EventPriority
import org.bukkit.event.Listener
import org.bukkit.event.server.PluginDisableEvent
import org.bukkit.event.server.PluginEnableEvent

/** Bukkit may reflect this class while optional provider APIs are absent. */
internal class UnifiedIntegrationListener(private val integrations: IntegrationService) : Listener {
    @EventHandler(priority = EventPriority.MONITOR)
    fun onPluginEnable(event: PluginEnableEvent) {
        integrations.onPluginEnable(event)
    }

    @EventHandler(priority = EventPriority.MONITOR)
    fun onPluginDisable(event: PluginDisableEvent) {
        integrations.onPluginDisable(event)
    }
}
