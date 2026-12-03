"""Supreme shared-host transformation of the pinned source; not product activation."""
import re
from prepare_ie2_compile import replace_once

PACKAGE = "com/github/relativobr/supreme/"
NOTICE = "// Modified for SlimefunUnified; original Supreme authors and GPLv3 retained.\n"


def adapt_entrypoint(code):
    code = replace_once(code, "import io.github.bakedlibs.dough.config.Config;\n", "")
    code = replace_once(code, "import org.bukkit.command.PluginCommand;\n", "")
    code = replace_once(code, "public class Supreme extends JavaPlugin implements SlimefunAddon {",
                        """public class Supreme implements SlimefunAddon, AutoCloseable {

  private final JavaPlugin host;
  private final SupremeHostFiles files;
  private final io.github.thebusybiscuit.slimefun4.implementation.scheduling.PaperScheduler scheduler;
  public io.github.thebusybiscuit.slimefun4.core.services.scheduling.SlimefunScheduler scheduler() {
    return scheduler;
  }
  private static boolean attempted;

  public Supreme(JavaPlugin host) {
    this.host = java.util.Objects.requireNonNull(host);
    this.files = new SupremeHostFiles(host);
    this.scheduler = new io.github.thebusybiscuit.slimefun4.implementation.scheduling.PaperScheduler(host);
  }

  @Override public String getName() { return "Supreme"; }
  @Override public String getPluginVersion() { return "1.0.20"; }
  public org.bukkit.Server getServer() { return host.getServer(); }
  public java.io.File getDataFolder() { return files.directory().toFile(); }
  public org.bukkit.configuration.file.FileConfiguration getConfig() { return files.config(); }
  public java.io.InputStream getResource(String path) { return files.resource(path); }
  public void saveResource(String path, boolean replace) { files.save(path, replace); }
""")
    code = replace_once(code, """  @Override
  public void onEnable() {

    instance = this;""", """  // Called only by a future reviewed module registrar, never by the compile probe.
  public synchronized void start() {
    synchronized (Supreme.class) {
      if (attempted || host.getServer().getPluginManager().getPlugin("Supreme") != null) {
        throw new IllegalStateException("Duplicate or previously attempted Supreme registration");
      }
      files.load();
      attempted = true;
      instance = this;
    }
    try {""")
    code = replace_once(code, "    Config cfg = new Config(this);\n", "")
    code = replace_once(code, """      inst().onDisable();
      return;""", """      throw new IllegalStateException("Supreme options unavailable");""")
    code = replace_once(code, "registerEvents(soulboundCompatibility, this);",
                        "registerEvents(soulboundCompatibility, host);")
    code = replace_once(code, """    registerSupremeCommand();
    logRecipeDoctor(SupremeRecipeDoctor.scan());
  }

  private void registerSupremeCommand() {
    PluginCommand command = getCommand("supreme");
    if (command == null) {
      log(Level.WARNING, "Supreme command is missing from plugin.yml; diagnostics are unavailable.");
      return;
    }
    SupremeCommand executor = new SupremeCommand(this);
    command.setExecutor(executor);
    command.setTabCompleter(executor);
  }""", """    logRecipeDoctor(SupremeRecipeDoctor.scan());
    } catch (RuntimeException | Error failure) {
      try {
        close();
      } catch (RuntimeException | Error cleanup) {
        failure.addSuppressed(cleanup);
      }
      // Registered item identities cannot be safely rolled back. Abort host bootstrap.
      throw failure;
    }
  }

  // Command binding belongs to the future shared-host registrar, not this facade.
  public SupremeCommand createCommand() {
    if (instance != this) throw new IllegalStateException("Supreme is not started");
    return new SupremeCommand(this);
  }""")
    code = replace_once(code, """  @Override
  public void onDisable() {
    SupremeLegacyMigrationProviderBridge.unregister(this);
    soulboundCompatibility = null;
    instance = null;
  }""", """  @Override
  public synchronized void close() {
    if (instance != this) return;
    try {
      scheduler.cancelAll();
    } finally {
      try {
        SupremeLegacyMigrationProviderBridge.unregister(this);
      } finally {
        if (soulboundCompatibility != null) {
          org.bukkit.event.HandlerList.unregisterAll(soulboundCompatibility);
        }
        soulboundCompatibility = null;
        instance = null;
      }
    }
  }""")
    code = replace_once(code, '    return "";\n', '    return "https://github.com/wickidcow/SF_Supreme/issues";\n')
    code = replace_once(code, "    return this;\n", "    return host;\n")
    return code


def adapt_namespace(code):
    # Only explicit, known Supreme addon expressions. Do not rewrite arbitrary
    # Plugin variables or foreign keys; remaining ownership needs source review.
    return re.sub(
        r"(new\s+(?:org\.bukkit\.)?NamespacedKey\(\s*)"
        r"(?:Supreme\.inst\(\)(?:\.getJavaPlugin\(\))?|getAddon\(\)\.getJavaPlugin\(\))\s*,",
        r'\1"supreme",', code)



# These exact source files failed with nine Supreme-to-Plugin conversion errors
# in run 46993177657. Do not redirect arbitrary plugin calls or keys.
DROP_SITES = {
    PACKAGE + "util/SupremeInventoryUtils.java": "dropLocation",
    PACKAGE + "generic/machine/GenericMachine.java": "location",
}
FABRICATORS = {
    PACKAGE + "machine/multiblock/MultiBlock" + name + "Fabricator.java"
    for name in ("Magical", "Core", "Gear")
}
SOUND_BLOCK = """          Bukkit.getScheduler().runTaskLater(Supreme.inst(),
              () -> p.getWorld().playSound(dispenser.getLocation(), Sound.BLOCK_LAVA_EXTINGUISH, 1F, 1F), 55L);
          for (int i = 1; i < 7; i++) {
            Bukkit.getScheduler().runTaskLater(Supreme.inst(),
                () -> p.getWorld().playSound(dispenser.getLocation(), Sound.BLOCK_METAL_PLACE, 7F, 1F), i * 5L);
          }"""
REGION_SOUND_BLOCK = """          org.bukkit.Location soundLocation = dispenser.getLocation();
          Supreme.inst().scheduler().runAtLater(soundLocation,
              () -> soundLocation.getWorld().playSound(soundLocation, Sound.BLOCK_LAVA_EXTINGUISH, 1F, 1F), 55L);
          for (int i = 1; i < 7; i++) {
            Supreme.inst().scheduler().runAtLater(soundLocation,
                () -> soundLocation.getWorld().playSound(soundLocation, Sound.BLOCK_METAL_PLACE, 7F, 1F), i * 5L);
          }"""

def adapt_scheduler(relative, code):
    if relative in DROP_SITES:
        # Keep upstream recovery-drop dispatch semantics until the shutdown
        # conservation gate is implemented; never cancel all shared host tasks.
        location = DROP_SITES[relative]
        return replace_once(code, f"Bukkit.getRegionScheduler().execute(Supreme.inst(), {location},",
                            f"Bukkit.getRegionScheduler().execute(Supreme.inst().getJavaPlugin(), {location},")
    if relative in FABRICATORS:
        return replace_once(code, SOUND_BLOCK, REGION_SOUND_BLOCK)
    if relative == PACKAGE + "machine/CheckInventory.java":
        # Preserve Paper timing in the dormant compile candidate. Global
        # dispatch is NOT safe for its two-region inventory/lamp access.
        return replace_once(code,
                            "Bukkit.getScheduler().scheduleSyncDelayedTask(Supreme.inst(), (Runnable) () -> {",
                            "Supreme.inst().scheduler().runLater(() -> {")
    return code


def adapt_host(relative, code):
    original = code
    code = adapt_scheduler(relative, code)
    if relative == PACKAGE + "Supreme.java":
        code = adapt_entrypoint(code)
    elif relative == PACKAGE + "libs/guizhanlib/localization/Localization.java":
        code = replace_once(code, "import org.bukkit.plugin.java.JavaPlugin;",
                            "import com.github.relativobr.supreme.Supreme;")
        code = replace_once(code, "private final JavaPlugin plugin;", "private final Supreme plugin;")
        code = replace_once(code, "public Localization(JavaPlugin plugin)", "public Localization(Supreme plugin)")
        code = replace_once(code, "public Localization(JavaPlugin plugin, String folderName)",
                            "public Localization(Supreme plugin, String folderName)")
    elif relative == PACKAGE + "command/SupremeCommand.java":
        code = replace_once(code, "plugin.getDescription().getVersion()", "plugin.getPluginVersion()")
    elif relative in (PACKAGE + "diagnostics/SupremeLegacyMigrationProviderBridge.java",
                      PACKAGE + "diagnostics/SupremeLegacyBlockMigrationProviderBridge.java"):
        code = replace_once(code, ", plugin, ServicePriority.Normal);",
                            ", plugin.getJavaPlugin(), ServicePriority.Normal);")
    if relative.startswith(PACKAGE) and not relative.startswith(PACKAGE + "libs/"):
        code = adapt_namespace(code)
    return NOTICE + code if code != original else code
