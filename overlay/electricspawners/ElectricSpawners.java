package io.github.thebusybiscuit.electricspawners;

import java.util.Locale;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;
import org.bukkit.configuration.InvalidConfigurationException;
import org.bukkit.configuration.file.YamlConfiguration;
import java.util.Map;
import java.util.logging.Level;

import org.bukkit.NamespacedKey;
import org.bukkit.configuration.file.FileConfiguration;
import org.bukkit.entity.EntityType;
import org.bukkit.plugin.java.JavaPlugin;

import io.github.thebusybiscuit.slimefun4.api.SlimefunAddon;
import io.github.thebusybiscuit.slimefun4.api.items.ItemGroup;
import io.github.thebusybiscuit.slimefun4.api.researches.Research;
import io.github.thebusybiscuit.slimefun4.libraries.dough.items.CustomItemStack;
import io.github.thebusybiscuit.slimefun4.libraries.dough.skins.PlayerHead;
import io.github.thebusybiscuit.slimefun4.libraries.dough.skins.PlayerSkin;

public final class ElectricSpawners implements SlimefunAddon {

    private static final String SPAWNER_TEXTURE =
            "db6bd9727abb55d5415265789d4f2984781a343c68dcaf57f554a5e9aa1cd";

    /**
     * Bukkit renamed a handful of long-standing EntityType enum constants.
     * Keep accepting the names shipped in historical ElectricSpawners configs so
     * existing servers do not need to rewrite their configuration or Slimefun IDs.
     */
    private static final Map<String, String> LEGACY_ENTITY_ALIASES = Map.of(
            "MUSHROOM_COW", "MOOSHROOM",
            "PIG_ZOMBIE", "ZOMBIFIED_PIGLIN",
            "SNOWMAN", "SNOW_GOLEM");

    // Unified module facade: no additional JavaPlugin, updater or telemetry.
    private final JavaPlugin host;
    private boolean started;

    public ElectricSpawners(JavaPlugin host) {
        this.host = java.util.Objects.requireNonNull(host);
    }

    @Override
    public String getName() {
        return "ElectricSpawners";
    }

    @Override
    public String getPluginVersion() {
        return "1.0.2";
    }

    private static InputStream bundledConfig() {
        return java.util.Objects.requireNonNull(
                ElectricSpawners.class.getResourceAsStream("/unified/addons/electricspawners/config.yml"),
                "Missing pinned ElectricSpawners configuration");
    }

    private FileConfiguration loadModuleConfig() throws IOException, InvalidConfigurationException {
        Path folder = host.getDataFolder().toPath().toAbsolutePath().resolveSibling("ElectricSpawners");
        Files.createDirectories(folder);
        if (!Files.isDirectory(folder, LinkOption.NOFOLLOW_LINKS)) {
            throw new IOException("Unsafe ElectricSpawners data directory: " + folder);
        }
        Path target = folder.resolve("config.yml");
        if (!Files.exists(target, LinkOption.NOFOLLOW_LINKS)) {
            Path temp = Files.createTempFile(folder, ".electricspawners-", ".tmp");
            try (InputStream input = bundledConfig()) {
                Files.copy(input, temp, java.nio.file.StandardCopyOption.REPLACE_EXISTING);
                try {
                    Files.move(temp, target);
                } catch (java.nio.file.FileAlreadyExistsException concurrentOwner) {
                    // Another writer supplied a configuration. Never overwrite it.
                }
            } finally {
                Files.deleteIfExists(temp);
            }
        }
        if (!Files.isRegularFile(target, LinkOption.NOFOLLOW_LINKS)) {
            throw new IOException("Unsafe ElectricSpawners configuration: " + target);
        }
        YamlConfiguration config = new YamlConfiguration();
        config.load(target.toFile());
        YamlConfiguration defaults = new YamlConfiguration();
        try (InputStreamReader reader = new InputStreamReader(bundledConfig(), StandardCharsets.UTF_8)) {
            defaults.load(reader);
        }
        config.setDefaults(defaults);
        return config;
    }

    // Compile-only candidate. The host does not invoke this until native registration is qualified.
    public synchronized void registerItems() throws IOException, InvalidConfigurationException {
        if (started || host.getServer().getPluginManager().getPlugin("ElectricSpawners") != null) {
            throw new IllegalStateException("ElectricSpawners already present; refuse duplicate registration");
        }
        FileConfiguration config = loadModuleConfig();
        started = true;

        boolean forceDisableAI = config.getBoolean("mob-ai.force-disable", false);
        boolean defaultDisabledAI = config.getBoolean("mob-ai.default-disabled", false);

        ItemGroup itemGroup = new ItemGroup(
                new NamespacedKey("electricspawners", "electric_spawners"),
                new CustomItemStack(
                        PlayerHead.getItemStack(PlayerSkin.fromHashCode(SPAWNER_TEXTURE)),
                        "&9Electric Spawners"));
        Research research = new Research(
                new NamespacedKey("electricspawners", "electric_spawners"), 4820, "Powered Spawners", 30);

        int registered = 0;
        for (String configuredMob : config.getStringList("mobs")) {
            String legacyMobId = normalizeEntityName(configuredMob);
            EntityType type = resolveEntityType(legacyMobId);

            if (type == null) {
                getLogger().log(
                        Level.WARNING,
                        "Skipping Electric Spawner for unknown EntityType \"{0}\".",
                        configuredMob);
                continue;
            }

            if (!type.isAlive() || !type.isSpawnable()) {
                getLogger().log(
                        Level.WARNING,
                        "Skipping Electric Spawner for EntityType \"{0}\" because it is not a spawnable living entity.",
                        configuredMob);
                continue;
            }

            try {
                new ElectricSpawner(
                                itemGroup,
                                legacyMobId,
                                type,
                                research,
                                forceDisableAI,
                                defaultDisabledAI)
                        .register(this);
                registered++;
            } catch (RuntimeException exception) {
                getLogger().log(
                        Level.SEVERE,
                        "Failed to register an Electric Spawner for EntityType \"" + configuredMob + "\".",
                        exception);
            }
        }

        research.register();
        getLogger().info("Registered " + registered + " Electric Spawner type(s) for Slimefun.");
    }

    private String normalizeEntityName(String configuredMob) {
        if (configuredMob == null) {
            return "";
        }

        return configuredMob
                .trim()
                .toUpperCase(Locale.ROOT)
                .replace(' ', '_')
                .replace('-', '_');
    }

    private EntityType resolveEntityType(String configuredMob) {
        if (configuredMob.isEmpty()) {
            return null;
        }

        String modernName = LEGACY_ENTITY_ALIASES.getOrDefault(configuredMob, configuredMob);
        try {
            return EntityType.valueOf(modernName);
        } catch (IllegalArgumentException exception) {
            return null;
        }
    }

    @Override
    public JavaPlugin getJavaPlugin() {
        return host;
    }

    @Override
    public String getBugTrackerURL() {
        return "https://github.com/wickidcow/SF_ElectricSpawners/issues";
    }
}
