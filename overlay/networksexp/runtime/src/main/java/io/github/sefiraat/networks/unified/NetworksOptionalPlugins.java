package io.github.sefiraat.networks.unified;

import io.github.sefiraat.networks.Networks;
import io.github.sefiraat.networks.managers.SupportedPluginManager;
import java.util.Set;
import org.bukkit.event.EventHandler;
import org.bukkit.event.Listener;
import org.bukkit.event.server.PluginDisableEvent;
import org.bukkit.event.server.PluginEnableEvent;

/** The shared host enables before dependent addons, so discover providers again after enable. */
public final class NetworksOptionalPlugins implements Listener {
    private static final Set<String> PROVIDERS = Set.of("InfinityExpansion", "FluffyMachines", "Netheopoiesis",
        "SlimeHUD", "SlimeHUDPlus", "JustEnoughGuide", "LogiTech", "WildChests", "RoseStacker", "WildStacker",
        "mcMMO", "GuguSlimefunLib", "FinalTECH", "FinalTECH-Changed");
    private final Networks addon;
    private final SupportedPluginManager manager;
    public NetworksOptionalPlugins(Networks addon, SupportedPluginManager manager) {
        this.addon = addon;
        this.manager = manager;
    }
    @EventHandler public void enabled(PluginEnableEvent event) { refresh(event.getPlugin().getName()); }
    @EventHandler public void disabled(PluginDisableEvent event) { refresh(event.getPlugin().getName()); }
    private void refresh(String name) {
        if (!addon.isClosed() && PROVIDERS.contains(name)) {
            addon.getScheduler().runTaskLater(addon, () -> { if (!addon.isClosed()) manager.refreshOptionalPlugins(); }, 1L);
        }
    }
}
