package io.github.sefiraat.networks.unified;

import io.github.sefiraat.networks.Networks;
import java.util.Map;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;
import java.util.function.Consumer;
import org.bukkit.entity.Player;
import org.bukkit.event.Cancellable;
import org.bukkit.event.EventHandler;
import org.bukkit.event.EventPriority;
import org.bukkit.event.Listener;
import org.bukkit.event.player.AsyncPlayerChatEvent;
import org.bukkit.event.player.PlayerCommandPreprocessEvent;
import org.bukkit.event.player.PlayerKickEvent;
import org.bukkit.event.player.PlayerQuitEvent;

/** The one Networks prompt owns its requests and dispatch tasks, unlike Dough's global queue. */
public final class NetworksChatInput implements Listener, AutoCloseable {
    private final Networks addon;
    private final Map<UUID, Consumer<String>> pending = new ConcurrentHashMap<>();
    private volatile boolean closed;

    public NetworksChatInput(Networks addon) {
        this.addon = addon;
        addon.registerListener(this);
    }

    public synchronized void waitForPlayer(Player player, Consumer<String> response) {
        if (!closed) pending.put(player.getUniqueId(), response);
    }

    @SuppressWarnings("deprecation")
    @EventHandler(priority = EventPriority.LOWEST)
    public void onChat(AsyncPlayerChatEvent event) { accept(event, event.getPlayer(), event.getMessage()); }

    @EventHandler(priority = EventPriority.NORMAL)
    public void onCommand(PlayerCommandPreprocessEvent event) { accept(event, event.getPlayer(), event.getMessage()); }

    @EventHandler public void onQuit(PlayerQuitEvent event) { pending.remove(event.getPlayer().getUniqueId()); }
    @EventHandler public void onKick(PlayerKickEvent event) { pending.remove(event.getPlayer().getUniqueId()); }

    private void accept(Cancellable event, Player player, String message) {
        Consumer<String> response = pending.remove(player.getUniqueId());
        if (response == null || closed) return;
        event.setCancelled(true);
        addon.getScheduler().runIfOpen(() -> {
            if (!closed && player.isOnline()) response.accept(message);
        });
    }

    @Override public synchronized void close() {
        closed = true;
        pending.clear();
    }
}
