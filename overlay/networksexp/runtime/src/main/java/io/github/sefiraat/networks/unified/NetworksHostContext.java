package io.github.sefiraat.networks.unified;

import io.github.sefiraat.networks.Networks;
import io.github.thebusybiscuit.slimefun4.api.SlimefunAddon;
import io.github.thebusybiscuit.slimefun4.api.items.SlimefunItem;
import io.github.thebusybiscuit.slimefun4.core.guide.options.SlimefunGuideOption;
import io.github.thebusybiscuit.slimefun4.core.guide.options.SlimefunGuideSettings;
import io.github.thebusybiscuit.slimefun4.implementation.Slimefun;
import java.io.File;
import java.io.IOException;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;
import java.util.logging.Logger;
import org.bukkit.Bukkit;
import org.bukkit.Server;
import org.bukkit.command.CommandExecutor;
import org.bukkit.command.PluginCommand;
import org.bukkit.command.TabCompleter;
import org.bukkit.configuration.file.FileConfiguration;
import org.bukkit.event.HandlerList;
import org.bukkit.event.Listener;
import org.bukkit.plugin.Plugin;
import org.bukkit.plugin.java.JavaPlugin;

/** Shared host capabilities with a distinct Networks addon, resource and lifecycle owner. */
public abstract class NetworksHostContext implements SlimefunAddon, AutoCloseable {
    protected final Slimefun host;
    private final SlimefunAddon embeddedIe2;
    private final NetworksAssets assets;
    private final NetworksScheduler scheduler;
    private final List<Listener> listeners = new ArrayList<>();
    private final List<SlimefunGuideOption<?>> guideOptions = new ArrayList<>();
    private NetworksChatInput chatInput;
    private final PluginCommand command;
    private final CommandExecutor previousExecutor;
    private final TabCompleter previousCompleter;
    private CommandExecutor ownExecutor;
    private TabCompleter ownCompleter;
    private volatile boolean closed;

    protected NetworksHostContext(Slimefun host, SlimefunAddon embeddedIe2) {
        this.host = Objects.requireNonNull(host);
        this.embeddedIe2 = Objects.requireNonNull(embeddedIe2);
        if (!Bukkit.isPrimaryThread()) throw new IllegalStateException("Networks must start on the Paper server thread");
        if (!"InfinityExpansion2".equals(embeddedIe2.getName()) || embeddedIe2.getJavaPlugin() != host) {
            throw new IllegalArgumentException("Networks requires the exact embedded IE2 facade");
        }
        for (Plugin plugin : Bukkit.getPluginManager().getPlugins()) {
            if (plugin != host && ("Networks".equalsIgnoreCase(plugin.getName())
                    || "io.github.sefiraat.networks.Networks".equals(plugin.getClass().getName()))) {
                throw new IllegalStateException("Remove the standalone Networks plugin before using bundled Networks");
            }
        }
        assets = new NetworksAssets(host.getDataFolder());
        command = Objects.requireNonNull(host.getCommand("networks"), "Missing shared networks command");
        previousExecutor = command.getExecutor();
        previousCompleter = command.getTabCompleter();
        scheduler = new NetworksScheduler((Networks) this);
        // Reject collisions before creating storage workers or registering any Networks items.
        try (InputStream input = Objects.requireNonNull(assets.open("item-ids-2.1.111.txt"), "Networks ID baseline")) {
            for (String id : new String(input.readAllBytes(), StandardCharsets.UTF_8).split("\\R")) {
                if (!id.isBlank() && !id.startsWith("#") && SlimefunItem.getById(id.trim()) != null) {
                    throw new IllegalStateException("Networks item ID already registered: " + id);
                }
            }
        } catch (IOException exception) { throw new IllegalStateException("Cannot read Networks ID baseline", exception); }
    }

    @Override public String getName() { return "Networks"; }
    @Override public String getPluginVersion() { return "1.0.68"; }
    @Override public JavaPlugin getJavaPlugin() { return host; }
    public Server getServer() { return host.getServer(); }
    public Logger getLogger() { return host.getLogger(); }
    public File getDataFolder() { return assets.folder(); }
    public InputStream getResource(String name) { return assets.open(name); }
    public void saveResource(String name, boolean replace) { assets.saveResource(name, replace); }
    public void saveDefaultConfig() { assets.saveResource("config.yml", false); }
    public FileConfiguration getConfig() { return assets.config(); }
    public void saveConfig() { assets.saveConfig(); }
    public void reloadConfig() { assets.reload(); }
    public boolean isClosed() { return closed; }
    public SlimefunAddon getEmbeddedIe2() { return embeddedIe2; }
    public NetworksScheduler getScheduler() { return scheduler; }
    public NetworksChatInput getChatInput() {
        if (chatInput == null) chatInput = new NetworksChatInput((Networks) this);
        return chatInput;
    }
    public PluginCommand getCommand(String name) { return "networks".equals(name) ? command : null; }

    public void registerListener(Listener listener) {
        if (closed) throw new IllegalStateException("Networks is closing");
        listeners.add(listener);
        Bukkit.getPluginManager().registerEvents(listener, host);
    }

    public void unregisterListener(Listener listener) {
        HandlerList.unregisterAll(listener);
        listeners.removeIf(existing -> existing == listener);
    }

    public <T> void addGuideOption(SlimefunGuideOption<T> option) {
        if (guideOptions.stream().noneMatch(existing -> existing == option)) {
            guideOptions.add(option);
            SlimefunGuideSettings.addOption(option);
        }
    }

    public void bindCommand(CommandExecutor executor, TabCompleter completer) {
        ownExecutor = executor;
        ownCompleter = completer;
        command.setExecutor(executor);
        command.setTabCompleter(completer);
    }

    /** Does not clear data, locks or module context needed by the SQL drain. */
    protected final void closeProducers() {
        closed = true;
        if (chatInput != null) chatInput.close();
        scheduler.close();
        listeners.forEach(HandlerList::unregisterAll);
        listeners.clear();
        guideOptions.forEach(SlimefunGuideSettings::removeUnifiedOption);
        guideOptions.clear();
        if (command.getExecutor() == ownExecutor) command.setExecutor(previousExecutor);
        if (command.getTabCompleter() == ownCompleter) command.setTabCompleter(previousCompleter);
        ownExecutor = null;
        ownCompleter = null;
    }
}
