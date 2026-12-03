// SlimefunUnified shared-host adaptation; original Supreme GPLv3 attribution retained.
package com.github.relativobr.supreme;

import java.io.InputStream;
import java.io.InputStreamReader;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.nio.file.FileAlreadyExistsException;
import java.util.Objects;
import java.util.Set;
import org.bukkit.configuration.file.FileConfiguration;
import org.bukkit.configuration.file.YamlConfiguration;
import org.bukkit.configuration.InvalidConfigurationException;
import org.bukkit.plugin.java.JavaPlugin;

/** Keeps Supreme's historical disk data separate from the core host resources. */
final class SupremeHostFiles {
  private static final Set<String> RESOURCES = Set.of(
      "config.yml", "lang/en-US.yml", "lang/pt-BR.yml", "lang/zh-CN.yml");
  private final Path directory;
  private final JavaPlugin host;
  private FileConfiguration config;

  SupremeHostFiles(JavaPlugin host) {
    this.host = Objects.requireNonNull(host);
    directory = host.getDataFolder().toPath().toAbsolutePath().resolveSibling("Supreme");
  }

  Path directory() { return directory; }

  InputStream resource(String path) {
    if (!RESOURCES.contains(path)) return null;
    return host.getResource("unified/addons/supreme/" + path);
  }

  private static void checkedDirectory(Path path) throws IOException {
    if (Files.notExists(path, LinkOption.NOFOLLOW_LINKS)) {
      try {
        Files.createDirectory(path);
      } catch (FileAlreadyExistsException concurrent) {
        // Validate the directory created by the other writer.
      }
    }
    if (!Files.isDirectory(path, LinkOption.NOFOLLOW_LINKS)) {
      throw new IOException("Unsafe Supreme directory: " + path);
    }
  }

  void save(String path, boolean replace) {
    if (replace || !RESOURCES.contains(path)) {
      throw new IllegalArgumentException("Supreme resources may only be seeded without replacement: " + path);
    }
    try {
      checkedDirectory(directory);
      Path target = directory.resolve(path);
      if (!target.getParent().equals(directory)) checkedDirectory(target.getParent());
      if (Files.exists(target, LinkOption.NOFOLLOW_LINKS)) {
        if (!Files.isRegularFile(target, LinkOption.NOFOLLOW_LINKS)) {
          throw new IOException("Unsafe Supreme resource: " + target);
        }
        return;
      }
      Path temp = Files.createTempFile(target.getParent(), ".supreme-", ".tmp");
      try (InputStream input = Objects.requireNonNull(resource(path), "Missing Supreme resource " + path)) {
        Files.copy(input, temp, java.nio.file.StandardCopyOption.REPLACE_EXISTING);
        try {
          Files.move(temp, target);
        } catch (FileAlreadyExistsException concurrent) {
          if (!Files.isRegularFile(target, LinkOption.NOFOLLOW_LINKS)) throw concurrent;
        }
      } finally {
        Files.deleteIfExists(temp);
      }
    } catch (IOException failure) {
      throw new IllegalStateException("Could not seed Supreme resource " + path, failure);
    }
  }

  void load() {
    save("config.yml", false);
    YamlConfiguration candidate = new YamlConfiguration();
    try (InputStreamReader input = new InputStreamReader(
        Objects.requireNonNull(resource("config.yml")), StandardCharsets.UTF_8)) {
      candidate.load(directory.resolve("config.yml").toFile());
      YamlConfiguration defaults = new YamlConfiguration();
      defaults.load(input);
      candidate.setDefaults(defaults);
    } catch (IOException | InvalidConfigurationException failure) {
      throw new IllegalStateException("Supreme configuration invalid; original file retained", failure);
    }
    config = candidate;
  }

  FileConfiguration config() {
    return Objects.requireNonNull(config, "Supreme configuration not loaded");
  }
}
