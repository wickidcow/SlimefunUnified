package io.ncbpfluffybear.flowerpower;

import io.github.thebusybiscuit.slimefun4.api.SlimefunAddon;
import io.ncbpfluffybear.flowerpower.setup.FlowerPowerItemSetup;
import io.ncbpfluffybear.flowerpower.setup.ResearchSetup;
import io.ncbpfluffybear.flowerpower.listeners.Events;
import org.bukkit.Bukkit;
import org.bukkit.NamespacedKey;
import org.bukkit.event.HandlerList;
import org.bukkit.event.Listener;
import org.bukkit.plugin.java.JavaPlugin;
import org.bukkit.scheduler.BukkitTask;
import javax.annotation.Nonnull;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

/**
 * Original FlowerPower entry point by NCBPFluffyBear.
 * Unified shared-host adaptation, GPLv3. Compile-only, not activated.
 */
public final class FlowerPowerPlugin implements SlimefunAddon, AutoCloseable {
    private static FlowerPowerPlugin instance;
    private final JavaPlugin host;
    private final List<Listener> listeners = new ArrayList<>();
    private final List<BukkitTask> tasks = new ArrayList<>();
    private boolean closed;
    private boolean started;

    public FlowerPowerPlugin(JavaPlugin host) { this.host = Objects.requireNonNull(host); }

    public void start() {
        if (instance != null || started || closed || Bukkit.getPluginManager().getPlugin("FlowerPower") != null) {
            throw new IllegalStateException("FlowerPower already loaded or standalone plugin present");
        }
        instance = this;
        started = true;
        registerEvents(new Events());
        FlowerPowerItemSetup.setup(this);
        ResearchSetup.setup();
    }

    public static NamespacedKey key(String value) {
        return Objects.requireNonNull(NamespacedKey.fromString("flowerpower:" + value));
    }

    public void registerEvents(Listener listener) {
        if (closed || !started) throw new IllegalStateException("FlowerPower is not running");
        listeners.add(listener);
        host.getServer().getPluginManager().registerEvents(listener, host);
    }

    // Paper-only candidate. Region/entity ownership required before Folia activation.
    public BukkitTask runSync(Runnable runnable, long delay) {
        if (closed || !started || !host.isEnabled()) return null;
        tasks.removeIf(task -> task.isCancelled() ||
                (!Bukkit.getScheduler().isQueued(task.getTaskId()) &&
                 !Bukkit.getScheduler().isCurrentlyRunning(task.getTaskId())));
        BukkitTask task = Bukkit.getScheduler().runTaskLater(host, runnable, delay);
        tasks.add(task);
        return task;
    }

    @Override public void close() {
        if (closed) return;
        closed = true;
        for (BukkitTask task : tasks) task.cancel();
        for (Listener listener : listeners) HandlerList.unregisterAll(listener);
        tasks.clear();
        listeners.clear();
        if (instance == this) instance = null;
    }

    @Nonnull @Override public JavaPlugin getJavaPlugin() { return host; }
    @Nonnull @Override public String getName() { return "FlowerPower"; }
    @Nonnull @Override public String getPluginVersion() { return "1.0.3"; }
    @Override public String getBugTrackerURL() { return "https://github.com/wickidcow/SF_FlowerPower/issues"; }
    public static FlowerPowerPlugin getInstance() { return Objects.requireNonNull(instance); }
}
