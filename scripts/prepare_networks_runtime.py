#!/usr/bin/env python3
"""Adapt exact-pinned Networks to the actual shared host in a disposable build.

This extends the independently verified source compile stage. All source edits
are anchored to the reviewed pin; optional API views remain javac-only. Original
resources, provenance, IDs and data namespaces are retained. Native registration
and persistence qualification are separate gates, never inferred from staging.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re

from prepare_networks_compile import CHILD_DIR, PROJECT, plain_path, stage as compile_stage
from verify_networks_stage import verify_stage
from networks_runtime_policy import adapt_networks_policy

JAVA = "src/main/java/"
NETWORKS = "io/github/sefiraat/networks/"
NETEX = "com/balugaq/netex/"
EXPANSION = "com/ytdd9527/networksexpansion/"
ASSETS = "src/main/resources/unified/addons/networksexp/"


def digest(data):
    return hashlib.sha256(data).hexdigest()


class Plan:
    def __init__(self, files):
        self.files = dict(files)
        self.changes = []

    def patch(self, path, old, new, count=1):
        path = JAVA + path if path.endswith(".java") and not path.startswith(JAVA) else path
        source = self.files[path].decode("utf-8")
        actual = source.count(old)
        if actual != count:
            raise ValueError(f"Networks runtime anchor drift in {path}: {actual}, expected {count}: {old[:100]!r}")
        result = source.replace(old, new)
        self.files[path] = result.encode("utf-8")
        self.changes.append({"path": path, "anchor_sha256": digest(old.encode()), "count": count,
                             "before_sha256": digest(source.encode()), "after_sha256": digest(result.encode())})

    def add(self, path, data):
        if path in self.files:
            raise ValueError(f"Networks runtime overlay collision: {path}")
        self.files[path] = data


def adapt_facade(plan):
    patch = plan.patch
    path = NETWORKS + "Networks.java"
    patch(path, "public class Networks extends JavaPlugin implements SlimefunAddon {", """public class Networks extends io.github.sefiraat.networks.unified.NetworksHostContext {

    private static boolean attempted;

    private Networks(Slimefun host, SlimefunAddon ie2) { super(host, ie2); }

    public static synchronized Networks createModule(Slimefun host, SlimefunAddon ie2) {
        if (attempted) throw new IllegalStateException("Networks startup already attempted in this classloader");
        attempted = true;
        Networks addon = new Networks(host, ie2);
        instance = addon;
        return addon;
    }""")
    patch(path, "    @Override\n    public void onEnable() {", "    public void enableModule() {")
    patch(path, "                getServer().getPluginManager().disablePlugin(this);\n                return;",
          '                throw new IllegalStateException("Networks runtime compatibility check failed");')
    patch(path, "            command.setExecutor(executor);\n            command.setTabCompleter(executor);",
          "            bindCommand(executor, executor);")
    patch(path, "    public void onDisable() {\n        LegacyDoctorBridge.unregister(this);", """    public void close() {
        if (instance != this) return;
        boolean persistenceFailure = false;
        closeProducers();
        LegacyDoctorBridge.unregister(this);
        io.github.sefiraat.networks.utils.QuantumStorageDisplayManager.shutdown();""")
    patch(path, "                configManager.saveAll();", "                configManager.saveAll();\n                saveConfig();")
    patch(path, "        } catch (Throwable throwable) {\n            Debug.trace(throwable);\n        }",
          "        } catch (Throwable throwable) {\n            persistenceFailure = true;\n            Debug.trace(throwable);\n        }")
    patch(path, "            } catch (RuntimeException exception) {\n                Debug.trace(exception);\n            }",
          "            } catch (RuntimeException exception) {\n                persistenceFailure = true;\n                Debug.trace(exception);\n            }")
    patch(path, '                getLogger().severe("Networks could not write the final drawer recovery checkpoint.");',
          '                persistenceFailure = true;\n                getLogger().severe("Networks could not write the final drawer recovery checkpoint.");')
    patch(path, "        if (dataSource != null && databaseWorkerStopped) {", """        if (!databaseWorkerStopped) {
            // Keep the instance, SQL connection, config, lock caches and receipts.
            // Unified also retains core/IE2 storage context when close throws.
            throw new IllegalStateException("Networks database worker is still running; storage context retained");
        }
        if (queryQueue != null && queryQueue.snapshot().failed() != 0) {
            persistenceFailure = true;
            getLogger().severe("Networks database queue reported failed tasks during this session.");
        }
        if (DataStorage.getLastSaveStatus().contains("failed")) persistenceFailure = true;

        if (dataSource != null && databaseWorkerStopped) {""")
    patch(path, "            dataSource.close();\n            dataSource = null;", """            if (DataStorage.getLastSaveStatus().contains("failed")) persistenceFailure = true;
            if (persistenceFailure) {
                throw new IllegalStateException("Networks persistence shutdown failed; data/context retained for recovery");
            }
            dataSource.close();
            dataSource = null;""")
    patch(path, "        SupportedPluginManager.shutdown();", """        if (persistenceFailure) throw new IllegalStateException("Networks config save failed; context retained");
        SupportedPluginManager.shutdown();""")
    patch(path, '            "Networks failed during " + startupStage + ". The plugin is disabling and will preserve existing world/data formats.",',
          '            "Networks failed during " + startupStage + ". Closing only the Networks module and preserving its data formats.",')
    patch(path, "        getServer().getPluginManager().disablePlugin(this);", """        try {
            close();
        } catch (RuntimeException | LinkageError cleanupFailure) {
            throwable.addSuppressed(cleanupFailure);
        }
        throw new IllegalStateException("Networks module startup failed", throwable);""")
    patch(path, "        autoSaveThread.runTaskTimer(this, 2L * period, period);",
          "        getScheduler().runTaskTimer(this, autoSaveThread, 2L * period, period);")
    source = plan.files[JAVA + path].decode()
    metrics = source[source.index("    public void setupMetrics() {"):source.index("    @NotNull\n    @Override\n    public JavaPlugin getJavaPlugin()")]
    patch(path, metrics, """    public void setupMetrics() {
        // The shared host owns one bStats instance; retain this source-facing method.
    }

""")
    patch(path, "    public JavaPlugin getJavaPlugin() {\n        return this;\n    }",
          "    public JavaPlugin getJavaPlugin() {\n        return host;\n    }")


def adapt_owned_work(plan):
    patch = plan.patch
    # Complete pinned receiver inventory: 25 direct + 2 instance + 4 particle calls.
    counts = {
        NETEX + "api/groups/CraftItemGroup.java": 1,
        NETEX + "api/groups/SubFlexItemGroup.java": 1,
        NETEX + "api/groups/TypeItemGroup.java": 1,
        NETEX + "utils/InventoryUtil.java": 1,
        EXPANSION + "core/items/machines/AbstractGridNewStyle.java": 1,
        EXPANSION + "utils/ParticleUtil.java": 1,
        EXPANSION + "utils/databases/DataStorage.java": 1,
        NETWORKS + "Networks.java": 4,
        NETWORKS + "managers/SupportedPluginManager.java": 1,
        NETWORKS + "slimefun/network/AdminDebuggable.java": 1,
        NETWORKS + "slimefun/network/NetworkControlX.java": 1,
        NETWORKS + "slimefun/network/NetworkMonitor.java": 1,
        NETWORKS + "slimefun/network/NetworkObject.java": 1,
        NETWORKS + "slimefun/network/NetworkQuantumStorage.java": 1,
        NETWORKS + "slimefun/network/grid/AbstractGrid.java": 1,
        NETWORKS + "utils/ChunkWarmupQueue.java": 1,
        NETWORKS + "utils/QuantumStorageDisplayManager.java": 5,
        NETWORKS + "utils/TopologyDirtyQueue.java": 1,
    }
    for path, count in counts.items():
        patch(path, "Bukkit.getScheduler()", "Networks.getInstance().getScheduler()", count)
    patch(NETWORKS + "listeners/NetworkIntegrityListener.java",
          "Networks.getInstance().getServer().getScheduler()", "Networks.getInstance().getScheduler()", 2)
    particle = EXPANSION + "utils/ParticleUtil.java"
    source = plan.files[JAVA + particle].decode()
    matches = re.findall(r"plugin\.getServer\(\)\s*\.getScheduler\(\)", source)
    if len(matches) != 4:
        raise ValueError("Networks ParticleUtil scheduler inventory drift")
    for anchor in sorted(set(matches)):
        patch(particle, anchor, "plugin.getScheduler()", matches.count(anchor))
    patch(particle, "Plugin plugin", "Networks plugin", 7)
    for name in ("CraftItemGroup", "SubFlexItemGroup", "TypeItemGroup"):
        patch(NETEX + f"api/groups/{name}.java", "private static final JavaPlugin JAVA_PLUGIN = Networks.getInstance();",
              "private static final Networks JAVA_PLUGIN = Networks.getInstance();")
    patch(NETEX + "utils/Debug.java", "private static JavaPlugin plugin;", "private static Networks plugin;")
    patch(NETWORKS + "network/NetworkNode.java", "runnable.runTask(Networks.getInstance());",
          "Networks.getInstance().getScheduler().runTask(Networks.getInstance(), runnable);")
    monitor = NETWORKS + "slimefun/network/NetworkMonitor.java"
    patch(monitor, "        new BukkitRunnable() {", "        Networks.getInstance().getScheduler().runTaskTimer(Networks.getInstance(), new BukkitRunnable() {")
    patch(monitor, "        }.runTaskTimer(Networks.getInstance(), 0L, 10L);", "        }, 0L, 10L);")
    patch(EXPANSION + "utils/databases/DataStorage.java",
          "                Networks.getInstance().getScheduler().runTask(Networks.getInstance(), () -> usage.accept(result));",
          """                Networks module = Networks.getInstance();
                if (module != null && !module.isClosed()) {
                    module.getScheduler().runIfOpen(() -> usage.accept(result));
                }""")
    patch(NETWORKS + "managers/ListenerManager.java",
          "Networks.getPluginManager().registerEvents(listener, Networks.getInstance());",
          "Networks.getInstance().registerListener(listener);")
    display = NETWORKS + "utils/QuantumStorageDisplayManager.java"
    patch(display, 'new NamespacedKey(plugin, "quantum_storage_item_display")',
          'new NamespacedKey("networks", "quantum_storage_item_display")')
    patch(display, "Networks.getPluginManager().registerEvents(new CleanupListener(), plugin);",
          "plugin.registerListener(new CleanupListener());")
    patch(display, "    public static void initialize() {", """    /** Called only during actual module shutdown, after owned producers stop. */
    public static void shutdown() {
        if (!initialized) return;
        for (Map.Entry<BlockKey, DisplayState> entry : STATES.entrySet()) {
            BlockKey key = entry.getKey();
            World world = Bukkit.getWorld(key.worldId());
            if (world != null && world.isChunkLoaded(key.chunkX(), key.chunkZ())) {
                removeEntity(world.getBlockAt(key.x(), key.y(), key.z()), key.ownerKey(), entry.getValue());
            }
        }
        STATES.clear();
        CLEANUP_QUEUE.clear();
        CLEANUP_QUEUED.clear();
        displayKey = null;
        initialized = false;
        lastDisplayEnabled = false;
    }

    public static void initialize() {""")
    doctor = NETWORKS + "diagnostics/LegacyDoctorBridge.java"
    patch(doctor, "    private LegacyDoctorBridge() {", """    private static final java.util.List<Object> providers = new java.util.ArrayList<>();

    private LegacyDoctorBridge() {""")
    patch(doctor, "        Bukkit.getServicesManager().unregisterAll(plugin);", """        for (Object provider : providers) Bukkit.getServicesManager().unregister(provider);
        providers.clear();""")
    patch(doctor, "        services.register(service, provider, plugin, ServicePriority.Normal);", """        services.register(service, provider, plugin.getJavaPlugin(), ServicePriority.Normal);
        providers.add(provider);""")


def adapt_resources(plan):
    patch = plan.patch
    localization = EXPANSION + "core/services/LocalizationService.java"
    patch(localization, "    public LocalizationService(@NotNull Networks plugin) {\n        this(plugin.getJavaPlugin());\n    }",
          "    public LocalizationService(@NotNull Networks plugin) {\n        this(plugin, \"lang\");\n    }")
    patch(localization, '    @ParametersAreNonnullByDefault\n    public LocalizationService(JavaPlugin plugin) {\n        this(plugin, "lang");\n    }\n\n', "")
    # The only caller is Networks; preserve module resource/data identity in every overload.
    patch(localization, "JavaPlugin plugin", "Networks plugin", 3)
    patch(localization, "protected @NotNull JavaPlugin getPlugin()", "protected @NotNull Networks getPlugin()")
    keys = NETWORKS + "utils/Keys.java"
    patch(keys, "return new NamespacedKey(Networks.getInstance(), key);",
          'return new NamespacedKey("networks", key.toLowerCase(java.util.Locale.ROOT));')
    patch(keys, "    public static NamespacedKey customNewKey(Plugin plugin, String key) {", """    public static NamespacedKey customNewKey(Networks plugin, String key) {
        return new NamespacedKey("networks", key.toLowerCase(java.util.Locale.ROOT));
    }

    public static NamespacedKey customNewKey(Plugin plugin, String key) {""")
    option = NETEX + "core/guide/GridNewStyleCustomAmountGuideOption.java"
    patch(option, 'new NamespacedKey(Networks.getInstance(), "grid_new_style_custom_amount")',
          'new NamespacedKey("networks", "grid_new_style_custom_amount")')
    patch(option, "ChatInput.waitForPlayer(Networks.getInstance(), p, s -> {",
          "Networks.getInstance().getChatInput().waitForPlayer(p, s -> {")
    patch(option, "                } catch (Exception ignored) {", "                } catch (Exception | LinkageError ignored) {")
    for option_path, signature in (
        (option, "    public void onClick(@NotNull Player p, @NotNull ItemStack guide) {"),
        (NETEX + "core/guide/QuantumSlimeHUDDisplayOption.java", "    public void onClick(Player p, ItemStack guide) {"),
    ):
        patch(option_path, signature, signature + "\n        if (Networks.getInstance() == null || Networks.getInstance().isClosed()) return;")
    patch(EXPANSION + "setup/SetupUtil.java", "WikiUtils.setupJson(Networks.getInstance());",
          "io.github.sefiraat.networks.unified.NetworksAssets.setupWiki(Networks.getInstance());")
    patch(NETEX + "utils/ImageUtil.java", """        InputStream is = ImageUtil.class.getResourceAsStream(resourcePath);
        if (is == null) {
            throw new IOException("Image not found: " + resourcePath);
        }
        return ImageIO.read(is);""", """        String modulePath = resourcePath.startsWith("/") ? resourcePath.substring(1) : resourcePath;
        try (InputStream is = io.github.sefiraat.networks.Networks.getInstance().getResource(modulePath)) {
            if (is == null) throw new IOException("Image not found: " + resourcePath);
            return ImageIO.read(is);
        }""")


def adapt_ie1_and_ie2(plan):
    patch = plan.patch
    for path, count in (
        (NETWORKS + "network/NetworkRoot.java", 2),
        (EXPANSION + "implementation/tools/ItemMover.java", 2),
        (NETWORKS + "network/barrel/InfinityBarrel.java", 1),
    ):
        patch(path, "import io.github.mooy1.infinityexpansion.items.storage.",
              "import io.github.sefiraat.networks.internal.ie1link.", count)
    # These are the pinned upstream's own dead-link types, not handwritten stubs.
    # The original standalone Shadow relocation already makes this branch obsolete.
    patch(NETWORKS + "network/NetworkRoot.java", """        } else if (Networks.getSupportedPluginManager().isInfinityExpansion() && item instanceof StorageUnit storageUnit) {
            return getInfinityBarrel(menu, storageUnit, includeEmpty);
""", "")
    ie2 = NETWORKS + "integrations/infinityexpansion2/InfinityExpansion2Integration.java"
    patch(ie2, "    private final Plugin ie2Plugin;", """    private final Plugin ie2Plugin;
    private final io.github.thebusybiscuit.slimefun4.api.SlimefunAddon embeddedOwner;""")
    patch(ie2, "        this.ie2Plugin = ie2Plugin;", "        this.embeddedOwner = null;\n        this.ie2Plugin = ie2Plugin;")
    patch(ie2, "    @Override\n    public @NotNull String integrationName() {", """    public InfinityExpansion2Integration(io.github.thebusybiscuit.slimefun4.api.SlimefunAddon addon) {
        this.embeddedOwner = java.util.Objects.requireNonNull(addon);
        this.ie2Plugin = addon.getJavaPlugin();
        this.pluginClassLoader = addon.getClass().getClassLoader();
    }

    @Override
    public @NotNull String integrationName() {""")
    patch(ie2, "    private boolean belongsToPlugin(@NotNull SlimefunItem item) {", """    private boolean belongsToPlugin(@NotNull SlimefunItem item) {
        // A shared host classloader is not ownership. Embedded IE2 must match exactly.
        if (embeddedOwner != null) return item.getAddon() == embeddedOwner;""")
    manager = NETWORKS + "managers/SupportedPluginManager.java"
    patch(manager, "    private boolean isEnabled(@NotNull String pluginName) {", """    private boolean isEnabled(@NotNull String pluginName) {
        if ("InfinityExpansion2".equals(pluginName) && plugin.getEmbeddedIe2() != null && !plugin.isClosed()) return true;""")
    patch(manager, """                final Plugin ie2 = Bukkit.getPluginManager().getPlugin(InfinityExpansion2Integration.PLUGIN_NAME);
                if (ie2 == null || !ie2.isEnabled()) {
                    infinityExpansion2 = false;
                } else {
                    infinityExpansion2Integration = new InfinityExpansion2Integration(ie2);""", """                final var ie2 = plugin.getEmbeddedIe2();
                if (ie2 == null || plugin.isClosed()) {
                    infinityExpansion2 = false;
                } else {
                    infinityExpansion2Integration = new InfinityExpansion2Integration(ie2);""")
    # The embedded constructor no longer throws; retain the same fail-soft boundary.
    patch(manager, "            } catch (ReflectiveOperationException | RuntimeException | LinkageError exception) {",
          "            } catch (RuntimeException | LinkageError exception) {")
    patch(manager, "        Plugin detected = null;", """        if ("InfinityExpansion2".equals(displayName) && plugin.getEmbeddedIe2() != null) {
            summary.add(displayName + (active ? "=active" : "=unavailable") + "[embedded-"
                + plugin.getEmbeddedIe2().getPluginVersion() + "]");
            return;
        }
        Plugin detected = null;""")


def adapt_optional_lifecycle(plan):
    patch = plan.patch
    main = NETWORKS + "Networks.java"
    patch(main, '    private String startupStage = "not started";',
          '    private String startupStage = "not started";\n    private boolean hudRegistered;\n    private boolean netheoRegistered;')
    patch(main, "        LegacyDoctorBridge.unregister(this);", """        LegacyDoctorBridge.unregister(this);
        if (hudRegistered) {
            HudCallbacks.shutdown();
            hudRegistered = false;
        }""")
    patch(main, "SlimefunGuideSettings.addOption(GridNewStyleCustomAmountGuideOption.instance());",
          "addGuideOption(GridNewStyleCustomAmountGuideOption.instance());")
    patch(main, "    public void setupIntegrations() {", """    public void setupIntegrations() {
        if (isClosed()) return;
        if (!supportedPluginManager.isSlimeHud() && hudRegistered) {
            HudCallbacks.shutdown();
            hudRegistered = false;
        }""")
    patch(main, "                HudCallbacks.setup();", "                HudCallbacks.setup();\n                hudRegistered = true;")
    patch(main, "        if (supportedPluginManager.isNetheopoiesis()) {",
          "        if (supportedPluginManager.isNetheopoiesis() && !netheoRegistered) {")
    patch(main, "                NetheoPlants.setup();", "                NetheoPlants.setup();\n                netheoRegistered = true;")
    hud = NETWORKS + "integrations/HudCallbacks.java"
    patch(hud, "    public static void setup() {\n        HudController controller = SlimeHUD.getHudController();", """    private static HudController registeredController;

    public static void setup() {
        HudController controller = SlimeHUD.getHudController();
        if (controller == registeredController) return;
        shutdown();
        try {
            install(controller);
            registeredController = controller;
        } catch (RuntimeException | LinkageError failure) {
            shutdown();
            throw failure;
        }
    }

    public static void shutdown() {
        io.github.sefiraat.networks.unified.NetworksHudHandlers.close();
        registeredController = null;
    }

    private static void install(HudController controller) {""")
    patch(hud, "controller.registerCustomHandler(", "io.github.sefiraat.networks.unified.NetworksHudHandlers.register(controller, ", 4)
    patch(hud, "SlimefunGuideSettings.addOption(QuantumSlimeHUDDisplayOption.instance());",
          "io.github.sefiraat.networks.Networks.getInstance().addGuideOption(QuantumSlimeHUDDisplayOption.instance());")
    manager = NETWORKS + "managers/SupportedPluginManager.java"
    for name in ("infinityExpansion", "fluffyMachines", "guguSlimefunLib", "finalTECH", "mcMMO", "wildChests"):
        patch(manager, "private final boolean " + name + ";", "private volatile boolean " + name + ";")
    source = plan.files[JAVA + manager].decode()
    begin = source.index('            this.infinityExpansion = isEnabled("InfinityExpansion");')
    end = source.index('            this.logitech = isEnabled("LogiTech");', begin) + len('            this.logitech = isEnabled("LogiTech");')
    detection = source[begin:end]
    patch(manager, detection, "            detectAvailablePlugins();\n"
          "            plugin.registerListener(new io.github.sefiraat.networks.unified.NetworksOptionalPlugins(plugin, this));")
    patch(manager, "    public static @NotNull SupportedPluginManager getInstance() {", """    private void detectAvailablePlugins() {
""" + detection + """
        if (!roseStacker) roseStackerAPI = null;
        if (!logitech) logitechIntegration = null;
    }

    public void refreshOptionalPlugins() {
        if (plugin.isClosed()) return;
        initializeDeferredApis();
        if (Networks.getListenerManager() != null) Networks.getListenerManager().refreshOptionalListeners();
        plugin.setupIntegrations();
    }

    public static @NotNull SupportedPluginManager getInstance() {""")
    patch(manager, "this::initializeDeferredApis", "this::refreshOptionalPlugins")
    patch(manager, "    private void initializeDeferredApis() {\n        deferredRegistrationTask = null;",
          "    private void initializeDeferredApis() {\n        deferredRegistrationTask = null;\n"
          "        detectAvailablePlugins();\n        storageAdapters.refreshLegacyInfinityExpansion();")
    registry = NETWORKS + "integrations/storage/StorageAdapterRegistry.java"
    patch(registry, "registerLegacyInfinityExpansion()", "refreshLegacyInfinityExpansion()", 2)
    patch(registry, "    private void refreshLegacyInfinityExpansion() {",
          "    public void refreshLegacyInfinityExpansion() {\n        unregister(InfinityExpansionIntegration.PLUGIN_NAME);")
    listener = NETWORKS + "managers/ListenerManager.java"
    source = plan.files[JAVA + listener].decode()
    start = source.index("            if (Networks.getSupportedPluginManager().isJustEnoughGuide()) {")
    finish = source.index("            addListener(new HangingBlockInteractListener());", start)
    old = source[start:finish]
    patch(listener, old, "            refreshOptionalListeners();\n")
    patch(listener, "public class ListenerManager {", "public class ListenerManager {\n\n    private Listener jegListener;")
    patch(listener, "    private void addListener(@NotNull Listener listener) {", """    public void refreshOptionalListeners() {
        boolean enabled = Networks.getConfigManager().isNetworksExpansionEnabled()
            && Networks.getSupportedPluginManager().isJustEnoughGuide();
        if (!enabled && jegListener != null) {
            Networks.getInstance().unregisterListener(jegListener);
            jegListener = null;
        } else if (enabled && jegListener == null) {
            try {
                jegListener = new JEGCompatibleListener();
                addListener(jegListener);
            } catch (RuntimeException | LinkageError failure) {
                jegListener = null;
                Networks.getSupportedPluginManager().setJustEnoughGuide(false);
            }
        }
    }

    private void addListener(@NotNull Listener listener) {""")


def stage_runtime(core, addon, project=PROJECT):
    if any(Path(path).is_symlink() for path in (core, addon, project)):
        raise ValueError("Networks runtime inputs must not be symlink roots")
    core, addon, project = Path(core).resolve(), Path(addon).resolve(), Path(project).resolve()
    compile_stage(core, addon, project)
    child = core / CHILD_DIR
    verify_stage(child)
    receipt = json.loads((child / "source-receipt.json").read_bytes())
    plan = Plan({entry["path"]: plain_path(child, entry["path"], file=True).read_bytes()
                 for entry in receipt["staged_files"]})
    adapt_facade(plan)
    adapt_owned_work(plan)
    adapt_resources(plan)
    adapt_ie1_and_ie2(plan)
    adapt_optional_lifecycle(plan)
    adapt_networks_policy(plan.patch)
    plan.patch(NETWORKS + "commands/NetworksMain.java",
               '            sender.sendMessage(ChatColor.GOLD + "Networks Doctor");',
               '            sender.sendMessage(ChatColor.GOLD + "Networks Doctor");\n'
               '            sender.sendMessage(io.github.sefiraat.networks.unified.NetworksDiagnostics.status());')
    # Resources preserve bytes, but only the shared host may have a plugin descriptor.
    plan.add(ASSETS + "upstream-plugin.yml", plan.files.pop(ASSETS + "plugin.yml"))
    for entry in receipt["files"]:
        if entry["staged_path"] == ASSETS + "plugin.yml":
            entry["staged_path"] = ASSETS + "upstream-plugin.yml"
    plan.add(ASSETS + "item-ids-2.1.111.txt", plan.files["provenance/upstream/compatibility/item-ids-2.1.111.txt"])
    plan.add(ASSETS + "source.sha", (receipt["commit"] + "\n").encode())
    for file in sorted((project / "overlay/networksexp/runtime/src/main/java").rglob("*.java")):
        if file.is_symlink():
            raise ValueError("Symlink in Networks runtime overlay")
        plan.add(JAVA + file.relative_to(project / "overlay/networksexp/runtime/src/main/java").as_posix(), file.read_bytes())
    # Runtime SefiLib is excluded from the child's opaque shared classpath because
    # the child already uses its checksum-pinned javac API view.
    plan.patch("build.gradle.kts",
               'id !is ModuleComponentIdentifier || id.group != "org.jetbrains" || id.module != "annotations"',
               'id !is ModuleComponentIdentifier || !((id.group == "org.jetbrains" && id.module == "annotations")\n'
               '            || (id.group == "dev.sefiraat" && id.module == "SefiLib"))')
    plan.patch("build.gradle.kts", 'description = "Pinned Networks source compilation only; never a server artifact"',
               'description = "Pinned Networks source child; shared host packages compiled output only"')
    plan.patch("build.gradle.kts", "    abstract val compiledEntrypoint: RegularFileProperty",
               "    abstract val compiledEntrypoint: RegularFileProperty\n"
               "    @get:InputDirectory\n    @get:PathSensitive(PathSensitivity.RELATIVE)\n"
               "    abstract val compiledClassDirectory: DirectoryProperty")
    plan.patch("build.gradle.kts", '            "entrypoint_sha256" to digest(compiled),',
               '            "entrypoint_sha256" to digest(compiled),\n'
               '            "compiled_class_entries" to compiledClassDirectory.get().asFile.walkTopDown()\n'
               '                .filter { it.isFile && it.extension == "class" }\n'
               '                .map { it.relativeTo(compiledClassDirectory.get().asFile).invariantSeparatorsPath }\n'
               '                .sorted().toList(),')
    plan.patch("build.gradle.kts",
               '    compiledEntrypoint.set(layout.buildDirectory.file("classes/java/main/io/github/sefiraat/networks/Networks.class"))',
               '    compiledEntrypoint.set(layout.buildDirectory.file("classes/java/main/io/github/sefiraat/networks/Networks.class"))\n'
               '    compiledClassDirectory.set(layout.buildDirectory.dir("classes/java/main"))')
    root_plan = Plan({
        "build.gradle.kts": (core / "build.gradle.kts").read_bytes(),
        JAVA + "io/github/thebusybiscuit/slimefun4/implementation/Slimefun.java":
            (core / (JAVA + "io/github/thebusybiscuit/slimefun4/implementation/Slimefun.java")).read_bytes(),
        "src/main/resources/plugin.yml": (core / "src/main/resources/plugin.yml").read_bytes(),
        JAVA + "io/github/thebusybiscuit/slimefun4/core/guide/options/SlimefunGuideSettings.java":
            (core / (JAVA + "io/github/thebusybiscuit/slimefun4/core/guide/options/SlimefunGuideSettings.java")).read_bytes(),
    })
    core_main = "io/github/thebusybiscuit/slimefun4/implementation/Slimefun.java"
    root_plan.patch(core_main,
        '                "infinityexpansion2", net.guizhanss.infinityexpansion2.InfinityExpansion2.start(this, getFile()));',
        '                "infinityexpansion2", net.guizhanss.infinityexpansion2.InfinityExpansion2.start(this, getFile()));\n'
        '        com.wickidcow.slimefununified.runtime.UnifiedNetworks.start(this,\n'
        '                net.guizhanss.infinityexpansion2.InfinityExpansion2.Companion.getInstance());')
    root_plan.patch(core_main, "    public void onDisable() {", "    public void onDisable() {\n"
        "        if (!com.wickidcow.slimefununified.runtime.UnifiedNetworks.stop()) return;")
    root_plan.patch("io/github/thebusybiscuit/slimefun4/core/guide/options/SlimefunGuideSettings.java",
        "    public static <T> void addOption(@Nonnull SlimefunGuideOption<T> option) {",
        "    /** Remove only the exact module-owned option; never reset another addon's settings. */\n"
        "    public static void removeUnifiedOption(SlimefunGuideOption<?> option) {\n"
        "        options.removeIf(existing -> existing == option);\n"
        "    }\n\n"
        "    public static <T> void addOption(@Nonnull SlimefunGuideOption<T> option) {")
    upstream_descriptor = plan.files[ASSETS + "upstream-plugin.yml"].decode()
    commands, permissions = upstream_descriptor.split("commands:\n", 1)[1].split("permissions:\n", 1)
    root_plan.patch("src/main/resources/plugin.yml", "commands:\n", "commands:\n" + commands)
    root_plan.patch("src/main/resources/plugin.yml", "permissions:\n", "permissions:\n" + permissions)
    root_plan.files["build.gradle.kts"] += b'\n// Package only actual Networks child output and its one reviewed runtime library.\napply(from = "unified-networks-runtime.gradle.kts")\n'
    root_plan.add("unified-networks-runtime.gradle.kts", (project / "overlay/networksexp/runtime.gradle.kts").read_bytes())
    for name in ("COPYING-GPLv3.txt", "NOTICE.md", "sources.json", "RUNTIME-NOTICE.md"):
        plan.add("src/main/resources/unified/licenses/networksexp/" + name,
                 (project / "licenses/networksexp" / name).read_bytes())
    for entry in receipt["files"]:
        entry["staged_sha256"] = digest(plan.files[entry["staged_path"]])
    receipt.update({"runtime_overlay": True, "runtime_registered": False, "artifact_built": False,
                    "compile_status": "not-run", "runtime_adaptations": plan.changes,
                    "shared_root_build_sha256": digest(root_plan.files["build.gradle.kts"]),
                    "runtime_root_staged_inputs": [{"path": path, "sha256": digest(data)}
                                            for path, data in sorted(root_plan.files.items())],
                    "runtime_root_guarded_inputs": [{"path": path, "sha256": digest(data)}
                                            for path, data in sorted(root_plan.files.items()) if not path.endswith(".java")],
                    "staged_files": [{"path": path, "sha256": digest(data)}
                                     for path, data in sorted(plan.files.items())]})
    # Finish all checks and transformations before replacing any staged input.
    (child / (ASSETS + "plugin.yml")).unlink()
    for root, files in ((child, plan.files), (core, root_plan.files)):
        for path, data in files.items():
            target = plain_path(root, path)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
    (child / "source-receipt.json").write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n")
    verify_stage(child)
    print("Staged Networks shared-host runtime candidate; actual registration still requires native evidence.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("core", type=Path)
    parser.add_argument("addon", type=Path)
    args = parser.parse_args()
    try:
        stage_runtime(args.core, args.addon)
    except (ValueError, KeyError, OSError) as error:
        parser.exit(1, f"Networks runtime staging rejected: {error}\n")
