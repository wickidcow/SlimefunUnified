package dev.walshy.sfmobdrops;

import com.wickidcow.slimefununified.mobdrops.DropSnapshotStore;
import com.wickidcow.slimefununified.runtime.UnifiedRuntime;
import dev.walshy.sfmobdrops.drops.Drop;
import dev.walshy.sfmobdrops.drops.MobDrop;
import io.github.thebusybiscuit.slimefun4.api.SlimefunAddon;
import io.github.thebusybiscuit.slimefun4.api.items.SlimefunItem;
import io.github.thebusybiscuit.slimefun4.core.debug.Debug;
import io.github.thebusybiscuit.slimefun4.implementation.Slimefun;
import java.io.File;
import java.io.IOException;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.Collections;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.concurrent.ThreadLocalRandom;
import java.util.logging.Level;
import javax.annotation.Nonnull;
import org.bukkit.command.Command;
import org.bukkit.command.CommandMap;
import org.bukkit.command.CommandSender;
import org.bukkit.command.PluginIdentifiableCommand;
import org.bukkit.configuration.InvalidConfigurationException;
import org.bukkit.configuration.file.YamlConfiguration;
import org.bukkit.entity.LivingEntity;
import org.bukkit.event.EventHandler;
import org.bukkit.event.HandlerList;
import org.bukkit.event.Listener;
import org.bukkit.event.entity.EntityDeathEvent;
import org.bukkit.inventory.ItemStack;
import org.bukkit.permissions.Permission;
import org.bukkit.permissions.PermissionDefault;
import org.bukkit.plugin.Plugin;
import org.bukkit.plugin.java.JavaPlugin;

/**
 * Shared-host adaptation of MobDrops by Daniel Walsh (WalshyDev), MIT licensed.
 * Derived from SF_MobDrops 8943594f006a443ce8a77113f76709c871d03697.
 * Full upstream notice: unified/addons/mobdrops/COPYING-MIT.
 *
 * Original drop matching, deduplication, probability, item cloning and world
 * checks are retained. The host owns listeners, commands and shutdown; parsed
 * immutable rules are published as one snapshot. Standalone bStats startup is
 * omitted because the shared Slimefun host owns telemetry.
 */
public final class SfMobDrops implements SlimefunAddon, Listener, AutoCloseable {

    private static final String DEBUG = "sfmobdrops_debug";
    private static final String ADMIN_PERMISSION = "sfmobdrops.admin";
    private static final List<String> LABELS = List.of("mobdrops", "sfmobdrops", "mobdrop", "sfmd");
    private static volatile SfMobDrops instance;

    private final Slimefun host;
    private final Path configPath;
    private final DropSnapshotStore<MobDrop> snapshots = new DropSnapshotStore<>();
    private final Guis guis = new Guis();
    private final HostCommand command = new HostCommand();
    private Permission ownedPermission;
    private volatile boolean closed;
    private boolean cleanupComplete;

    private SfMobDrops(Slimefun host) {
        this.host = host;
        this.configPath = new File(host.getDataFolder().getParentFile(), "SFMobDrops/config.yml").toPath();
    }

    public static synchronized void start(Slimefun host) {
        if (instance != null) throw new IllegalStateException("Unified MobDrops is already started");
        if (host.getServer().getPluginManager().getPlugin("SFMobDrops") != null) {
            host.getLogger().warning("Standalone SFMobDrops detected; shared-host MobDrops was not registered.");
            return;
        }
        SfMobDrops addon = new SfMobDrops(host);
        instance = addon;
        try {
            addon.enable();
        } catch (IOException | InvalidConfigurationException | RuntimeException exception) {
            try {
                addon.close();
            } catch (RuntimeException | LinkageError cleanupFailure) {
                // Keep the original startup diagnosis and the retained stop
                // handle so the shared bootstrap can retry incomplete cleanup.
                if (cleanupFailure != exception) exception.addSuppressed(cleanupFailure);
            }
            host.getLogger().log(Level.SEVERE,
                "Unified MobDrops could not initialize; existing configuration was not overwritten", exception);
            throw new IllegalStateException("Unified MobDrops initialization failed", exception);
        }
    }

    private synchronized void enable() throws IOException, InvalidConfigurationException {
        if (closed) throw new IllegalStateException("Unified MobDrops was stopped before enable completed");
        CommandMap commands = host.getServer().getCommandMap();
        for (String label : LABELS) {
            if (commands.getCommand(label) != null || commands.getCommand("sfmobdrops:" + label) != null) {
                throw new IllegalStateException("MobDrops command label is already owned: " + label);
            }
        }
        Permission existing = host.getServer().getPluginManager().getPermission(ADMIN_PERMISSION);
        if (existing != null && existing.getDefault() != PermissionDefault.OP) {
            throw new IllegalStateException("Existing sfmobdrops.admin permission does not default to OP");
        }

        // Read historical standalone data in place. Copy the pinned default only
        // when absent, using a create-new operation that cannot overwrite it.
        if (!Files.exists(configPath)) {
            Files.createDirectories(configPath.getParent());
            try (InputStream source = host.getResource("unified/addons/mobdrops/config.yml")) {
                if (source == null) throw new IOException("Missing pinned MobDrops default configuration");
                Files.copy(source, configPath);
            }
        }
        reloadDrops();
        if (existing == null) {
            ownedPermission = new Permission(ADMIN_PERMISSION,
                "Allows access to SFMobDrops administrative commands", PermissionDefault.OP);
            host.getServer().getPluginManager().addPermission(ownedPermission);
        }
        host.getServer().getPluginManager().registerEvents(this, host);
        host.getServer().getPluginManager().registerEvents(guis, host);
        if (!commands.register("sfmobdrops", command)) {
            throw new IllegalStateException("MobDrops command registration was rejected");
        }
        for (String label : LABELS) {
            if (commands.getCommand(label) != command || commands.getCommand("sfmobdrops:" + label) != command) {
                throw new IllegalStateException("MobDrops command alias was not registered: " + label);
            }
        }
        UnifiedRuntime.registerBundledAddon("mobdrops", this);
        getLogger().info(diagnostics());
    }

    /** A failed parse keeps the previous complete immutable snapshot. */
    protected synchronized void reloadDrops() throws IOException, InvalidConfigurationException {
        if (closed) throw new IllegalStateException("Unified MobDrops is stopped");
        final YamlConfiguration candidate;
        try (InputStream defaults = host.getResource("unified/addons/mobdrops/config.yml")) {
            candidate = readConfiguration(configPath, defaults);
        }
        Set<MobDrop> parsed = new Config(candidate, getLogger()).loadConfig();
        snapshots.publish(List.copyOf(parsed));
        getLogger().info("Loaded " + parsed.size() + " mob drop definitions.");
    }

    /** Preserve JavaPlugin's pinned defaults without rewriting historical files. */
    static YamlConfiguration readConfiguration(Path path, InputStream defaults)
        throws IOException, InvalidConfigurationException {
        if (defaults == null) throw new IOException("Missing pinned MobDrops default configuration");
        YamlConfiguration candidate = new YamlConfiguration();
        candidate.load(path.toFile());
        if (candidate.contains("drops", true) && !candidate.isList("drops")) {
            throw new IllegalArgumentException("MobDrops 'drops' must be a list");
        }
        YamlConfiguration pinnedDefaults = new YamlConfiguration();
        try (InputStreamReader reader = new InputStreamReader(defaults, StandardCharsets.UTF_8)) {
            pinnedDefaults.load(reader);
        }
        candidate.setDefaults(pinnedDefaults);
        return candidate;
    }

    @EventHandler
    public void onMobDeath(@Nonnull EntityDeathEvent event) {
        if (closed) return;
        final List<MobDrop> rules = snapshots.snapshot();
        final Set<Drop> drops = findDropsFromEntity(event.getEntity(), rules);
        if (drops.isEmpty()) {
            return;
        }

        Debug.log(DEBUG, "Found mob drop, has {} drops", drops.size());

        for (Drop drop : drops) {
            final double chance = ThreadLocalRandom.current().nextDouble(100.0D);

            Debug.log(DEBUG, "Evaluating {} - {} <= {}", drop.getSlimefunItem(), chance, drop.getChance());

            if (chance > drop.getChance()) {
                continue;
            }

            final SlimefunItem item = SlimefunItem.getById(drop.getSlimefunItem());
            if (item == null || item.isDisabledIn(event.getEntity().getWorld())) {
                continue;
            }

            final ItemStack dropping = item.getItem().clone();
            dropping.setAmount(drop.getAmount());

            Debug.log(DEBUG, "Dropping {}x {}", drop.getAmount(), drop.getSlimefunItem());
            event.getDrops().add(dropping);
        }
    }

    @Nonnull
    private Set<Drop> findDropsFromEntity(@Nonnull LivingEntity entity, List<MobDrop> rules) {
        final Set<Drop> matchingDrops = new LinkedHashSet<>();

        for (MobDrop mobDrop : rules) {
            if (!mobDrop.isAllMobs() && entity.getType() != mobDrop.getDropsFrom()) {
                continue;
            }

            if (mobDrop.getEntityName() != null) {
                final String customName = entity.getCustomName();
                if (customName == null || !mobDrop.getEntityName().equals(customName)) {
                    continue;
                }
            }

            if (mobDrop.getEntityNbtTag() != null
                && !entity.getPersistentDataContainer().getKeys().contains(mobDrop.getEntityNbtTag())) {
                continue;
            }

            matchingDrops.addAll(mobDrop.getDrops());
        }

        return matchingDrops;
    }

    @Nonnull
    public Set<MobDrop> getMobDrops() {
        return Collections.unmodifiableSet(new LinkedHashSet<>(snapshots.snapshot()));
    }

    /** A registry census for native validation, not an item or gameplay count. */
    public String diagnostics() {
        int listeners = 0;
        for (var registered : HandlerList.getRegisteredListeners(host)) {
            if (registered.getListener() == this || registered.getListener() == guis) listeners++;
        }
        int labels = 0;
        for (String label : LABELS) {
            if (host.getServer().getCommandMap().getCommand(label) == command) labels++;
        }
        return "Unified MobDrops registry: listeners=" + listeners + "/2; command-labels=" + labels
            + "/4; rules=" + snapshots.snapshot().size() + "; closed=" + closed
            + "; bound=" + UnifiedRuntime.isBundled("mobdrops")
            + "; guide-visible=" + UnifiedRuntime.guideVisibleFlag("mobdrops")
            + "; player-crafting=" + UnifiedRuntime.craftingFlag("mobdrops");
    }

    public static void stop() {
        SfMobDrops current = instance;
        if (current != null) current.close();
    }

    @Override
    public synchronized void close() {
        if (cleanupComplete) return;
        closed = true;
        // Remove only this facade's registrations. Never unregister the host's
        // other listeners, tasks, commands or permissions.
        HandlerList.unregisterAll((Listener) this);
        HandlerList.unregisterAll(guis);
        CommandMap commands = host.getServer().getCommandMap();
        removeOwnedCommandLabels(commands.getKnownCommands(), command);
        command.unregister(commands);
        if (ownedPermission != null
            && host.getServer().getPluginManager().getPermission(ADMIN_PERMISSION) == ownedPermission) {
            host.getServer().getPluginManager().removePermission(ownedPermission);
        }
        // Listeners are removed before clearing; in-flight events retain their
        // already captured immutable list rather than observing partial rules.
        snapshots.clear();
        if (instance == this) instance = null;
        cleanupComplete = true;
    }

    static void removeOwnedCommandLabels(Map<String, Command> knownCommands, Command owned) {
        // Paper 26.3 forwards this map to Brigadier. Its view iterators do not
        // support removal; use a snapshot and the supported map operation.
        for (String label : new ArrayList<>(knownCommands.keySet())) {
            if (knownCommands.get(label) == owned) {
                knownCommands.remove(label, owned);
            }
        }
    }

    @Nonnull
    public static SfMobDrops getInstance() {
        SfMobDrops current = instance;
        if (current == null || current.closed) throw new IllegalStateException("Unified MobDrops is not running");
        return current;
    }

    @Override
    @Nonnull
    public JavaPlugin getJavaPlugin() { return host; }

    @Override
    @Nonnull
    public String getName() { return "SFMobDrops"; }

    @Override
    @Nonnull
    public String getPluginVersion() { return "1.0.4"; }

    @Override
    @Nonnull
    public String getBugTrackerURL() { return "https://github.com/wickidcow/SF_MobDrops/issues"; }

    private final class HostCommand extends Command implements PluginIdentifiableCommand {
        private final MobDropsCommand delegate = new MobDropsCommand();

        private HostCommand() {
            super("mobdrops", "Manage and view Slimefun mob drops", "/mobdrops", LABELS.subList(1, LABELS.size()));
            setPermission(ADMIN_PERMISSION);
        }

        @Override
        public boolean execute(@Nonnull CommandSender sender, @Nonnull String label, @Nonnull String[] args) {
            if (closed || !testPermission(sender)) return true;
            if (args.length == 1 && args[0].equalsIgnoreCase("diagnostics")) {
                sender.sendMessage(diagnostics());
                return true;
            }
            return delegate.onCommand(sender, this, label, args);
        }

        @Override
        @Nonnull
        public List<String> tabComplete(@Nonnull CommandSender sender, @Nonnull String alias, @Nonnull String[] args) {
            return closed || !testPermissionSilent(sender) ? List.of() : delegate.onTabComplete(sender, this, alias, args);
        }

        @Override
        @Nonnull
        public Plugin getPlugin() { return host; }
    }
}
