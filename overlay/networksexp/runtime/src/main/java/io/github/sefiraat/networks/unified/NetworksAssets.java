package io.github.sefiraat.networks.unified;

import com.google.gson.JsonElement;
import io.github.sefiraat.networks.Networks;
import io.github.thebusybiscuit.slimefun4.api.items.SlimefunItem;
import io.github.thebusybiscuit.slimefun4.utils.JsonUtils;
import java.io.File;
import java.io.IOException;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.nio.file.AtomicMoveNotSupportedException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.util.Map;
import java.util.Objects;
import org.bukkit.configuration.InvalidConfigurationException;
import org.bukkit.configuration.file.FileConfiguration;
import org.bukkit.configuration.file.YamlConfiguration;

/** Module resources and historical data paths, independent of the host's config. */
public final class NetworksAssets {
    private static final String PREFIX = "/unified/addons/networksexp/";
    private final Path folder;
    private FileConfiguration config;

    public NetworksAssets(File hostDataFolder) {
        folder = hostDataFolder.toPath().toAbsolutePath().getParent().resolve("Networks");
        if (Files.isSymbolicLink(folder)) throw new IllegalStateException("Networks data directory is a symlink");
        // ConfigManager adds missing defaults. Reject malformed existing YAML before it can write.
        Path existing = path("config.yml");
        if (Files.exists(existing)) load(existing);
    }

    public File folder() { return folder.toFile(); }

    private Path path(String name) {
        Path relative = Path.of(Objects.requireNonNull(name, "resource name"));
        if (relative.isAbsolute() || name.isBlank() || name.indexOf('\\') >= 0
                || relative.normalize().startsWith("..") || !relative.equals(relative.normalize())) {
            throw new IllegalArgumentException("Invalid Networks resource path: " + name);
        }
        Path target = folder;
        for (Path part : relative) {
            target = target.resolve(part);
            if (Files.isSymbolicLink(target)) throw new IllegalStateException("Networks data path is a symlink: " + name);
        }
        return target;
    }

    public InputStream open(String name) {
        path(name);
        return NetworksAssets.class.getResourceAsStream(PREFIX + name);
    }

    public void saveResource(String name, boolean replace) {
        Path destination = path(name);
        if (!replace && Files.exists(destination)) return;
        try (InputStream input = Objects.requireNonNull(open(name), "Missing Networks resource: " + name)) {
            atomicWrite(destination, input.readAllBytes(), replace);
        } catch (IOException exception) {
            throw new IllegalStateException("Cannot install Networks resource " + name, exception);
        }
    }

    public synchronized FileConfiguration config() {
        if (config == null) config = load(path("config.yml"));
        return config;
    }

    public synchronized void reload() { config = load(path("config.yml")); }

    public synchronized void saveConfig() {
        try {
            atomicWrite(path("config.yml"), config().saveToString().getBytes(StandardCharsets.UTF_8), true);
        } catch (IOException exception) {
            throw new IllegalStateException("Cannot save Networks/config.yml", exception);
        }
    }

    private static YamlConfiguration load(Path path) {
        YamlConfiguration yaml = new YamlConfiguration();
        if (Files.exists(path)) {
            try {
                yaml.load(path.toFile());
            } catch (IOException | InvalidConfigurationException exception) {
                throw new IllegalStateException("Invalid Networks YAML; preserving " + path, exception);
            }
        }
        return yaml;
    }

    private static void atomicWrite(Path destination, byte[] data, boolean replace) throws IOException {
        Files.createDirectories(destination.getParent());
        Path temp = Files.createTempFile(destination.getParent(), ".networks-", ".tmp");
        try {
            Files.write(temp, data);
            if (!replace && Files.exists(destination)) return;
            try {
                if (replace) Files.move(temp, destination, StandardCopyOption.ATOMIC_MOVE, StandardCopyOption.REPLACE_EXISTING);
                else Files.move(temp, destination, StandardCopyOption.ATOMIC_MOVE);
            } catch (AtomicMoveNotSupportedException ignored) {
                if (replace) Files.move(temp, destination, StandardCopyOption.REPLACE_EXISTING);
                else Files.move(temp, destination);
            }
        } finally {
            Files.deleteIfExists(temp);
        }
    }

    /** Same pinned WikiUtils format, read from this module and restricted to its real addon identity. */
    public static void setupWiki(Networks addon) {
        try (InputStream input = Objects.requireNonNull(addon.getResource("wiki.json"), "Networks wiki.json")) {
            var json = JsonUtils.parseString(new String(input.readAllBytes(), StandardCharsets.UTF_8)).getAsJsonObject();
            int count = 0;
            for (Map.Entry<String, JsonElement> entry : json.entrySet()) {
                SlimefunItem item = SlimefunItem.getById(entry.getKey());
                if (item != null && item.getAddon() == addon) {
                    item.addWikiPage(entry.getValue().getAsString());
                    count++;
                }
            }
            addon.getLogger().info("Loaded Wiki pages for " + count + " items in Networks");
        } catch (IOException | RuntimeException exception) {
            throw new IllegalStateException("Cannot read Networks wiki.json", exception);
        }
    }
}
