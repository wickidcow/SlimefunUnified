/*
 * Derived from SimpleMaterialGenerators by waleks and maintained by wickidcow.
 * Modified for SlimefunUnified on 2026-12-02; GPL-3.0, see upstream LICENSE.
 * Compile-only adapter; no common-host bootstrap or command binding yet.
 */
package me.waleks.simplematerialgenerators;

import io.github.thebusybiscuit.slimefun4.api.SlimefunAddon;
import me.waleks.simplematerialgenerators.items.MaterialGenerator;
import org.bukkit.configuration.InvalidConfigurationException;
import org.bukkit.configuration.file.FileConfiguration;
import org.bukkit.configuration.file.YamlConfiguration;
import org.bukkit.event.EventHandler;
import org.bukkit.event.HandlerList;
import org.bukkit.event.Listener;
import org.bukkit.event.block.BlockBreakEvent;
import org.bukkit.event.world.ChunkUnloadEvent;
import org.bukkit.event.world.WorldUnloadEvent;
import org.bukkit.plugin.java.JavaPlugin;
import java.io.IOException;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.util.Objects;

public final class SimpleMaterialGenerators implements SlimefunAddon, Listener {
    private static SimpleMaterialGenerators instance;
    // SMGItems caches original item declarations in classloader-wide static fields.
    private static boolean attempted;
    private final JavaPlugin host;
    private volatile FileConfiguration config;

    public SimpleMaterialGenerators(JavaPlugin host) {
        this.host = Objects.requireNonNull(host);
    }

    @Override public JavaPlugin getJavaPlugin() { return host; }
    @Override public String getName() { return "SimpleMaterialGenerators"; }
    @Override public String getPluginVersion() { return "1.0.5"; }
    @Override public String getBugTrackerURL() {
        return "https://github.com/wickidcow/SF_SMG/issues";
    }

    private InputStream defaults() {
        return Objects.requireNonNull(getClass().getResourceAsStream(
            "/unified/addons/smg/config.yml"), "Missing pinned SMG defaults");
    }

    private FileConfiguration readConfig() throws IOException, InvalidConfigurationException {
        Path dir = host.getDataFolder().toPath().toAbsolutePath().resolveSibling("SimpleMaterialGenerators");
        Files.createDirectories(dir);
        if (!Files.isDirectory(dir, LinkOption.NOFOLLOW_LINKS)) {
            throw new IOException("Unsafe SMG directory: " + dir);
        }
        Path file = dir.resolve("config.yml");
        if (!Files.exists(file, LinkOption.NOFOLLOW_LINKS)) {
            Path tmp = Files.createTempFile(dir, ".smg-", ".tmp");
            try (InputStream in = defaults()) {
                Files.copy(in, tmp, java.nio.file.StandardCopyOption.REPLACE_EXISTING);
                try {
                    Files.move(tmp, file);
                } catch (java.nio.file.FileAlreadyExistsException concurrentWriter) {
                    // Never overwrite historical or concurrently supplied config.
                }
            } finally {
                Files.deleteIfExists(tmp);
            }
        }
        if (!Files.isRegularFile(file, LinkOption.NOFOLLOW_LINKS)) {
            throw new IOException("Unsafe SMG configuration: " + file);
        }
        YamlConfiguration loaded = new YamlConfiguration();
        loaded.load(file.toFile());
        YamlConfiguration fallback = new YamlConfiguration();
        try (InputStreamReader reader = new InputStreamReader(defaults(), StandardCharsets.UTF_8)) {
            fallback.load(reader);
        }
        loaded.setDefaults(fallback);
        return loaded;
    }

    public void start() throws IOException, InvalidConfigurationException {
        synchronized (SimpleMaterialGenerators.class) {
            if (attempted || host.getServer().getPluginManager().getPlugin(getName()) != null) {
                throw new IllegalStateException("Duplicate or previously attempted SMG registration");
            }
            config = readConfig();
            attempted = true;
            instance = this;
            try {
                SMGItemSetup.setup(this);
                host.getServer().getPluginManager().registerEvents(this, host);
            } catch (RuntimeException | Error failure) {
                // No safe rollback of partially registered Slimefun items. Abort bootstrap.
                try {
                    close();
                } catch (RuntimeException | Error cleanup) {
                    failure.addSuppressed(cleanup);
                }
                throw failure;
            }
        }
    }

    public FileConfiguration getConfig() {
        return Objects.requireNonNull(config, "SMG configuration not loaded");
    }

    public void safeReloadConfig() {
        try {
            FileConfiguration candidate = readConfig();
            config = candidate;
            MaterialGenerator.refreshAll();
        } catch (IOException | InvalidConfigurationException failure) {
            throw new IllegalStateException("SMG configuration reload failed", failure);
        }
    }

    public void close() {
        synchronized (SimpleMaterialGenerators.class) {
            if (instance != this) return;
            HandlerList.unregisterAll(this);
            MaterialGenerator.clearAllProgress();
            instance = null;
        }
    }

    @EventHandler(ignoreCancelled = true)
    public void onBlockBreak(BlockBreakEvent event) {
        MaterialGenerator.clearProgress(event.getBlock());
    }

    @EventHandler
    public void onChunkUnload(ChunkUnloadEvent event) {
        MaterialGenerator.clearProgress(event.getChunk());
    }

    @EventHandler
    public void onWorldUnload(WorldUnloadEvent event) {
        MaterialGenerator.clearProgress(event.getWorld());
    }

    public static SimpleMaterialGenerators getInstance() {
        return Objects.requireNonNull(instance, "SMG has not been started");
    }
}
