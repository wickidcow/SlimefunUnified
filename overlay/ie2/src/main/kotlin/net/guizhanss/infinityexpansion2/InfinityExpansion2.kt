package net.guizhanss.infinityexpansion2

// GPL-3.0: shared-host adaptation of InfinityExpansion2 2.0.23, source 5ef7e82.
// Original addon authors: ybw0014, Mooy1, wickidcow and contributors.
// Unified changes lifecycle ownership; item implementations and identities remain upstream.
import io.github.thebusybiscuit.slimefun4.api.SlimefunAddon
import io.github.thebusybiscuit.slimefun4.implementation.Slimefun
import net.guizhanss.infinityexpansion2.core.commands.MainCommand
import net.guizhanss.infinityexpansion2.core.migration.LegacyAddonDoctorBridge
import net.guizhanss.infinityexpansion2.core.migration.LegacyBlockMigrationProviderBridge
import net.guizhanss.infinityexpansion2.core.migration.LegacyMigrationProviderBridge
import net.guizhanss.infinityexpansion2.core.migration.LegacyMigrationService
import net.guizhanss.infinityexpansion2.core.services.ConfigService
import net.guizhanss.infinityexpansion2.core.services.DebugService
import net.guizhanss.infinityexpansion2.core.services.IntegrationService
import net.guizhanss.infinityexpansion2.core.services.LocalizationService
import net.guizhanss.infinityexpansion2.implementation.IEItems
import net.guizhanss.infinityexpansion2.implementation.guide.IEItemGroups
import net.guizhanss.infinityexpansion2.implementation.listeners.ArmorItemListener
import net.guizhanss.infinityexpansion2.implementation.listeners.BowItemListener
import net.guizhanss.infinityexpansion2.implementation.listeners.InfinityMatrixListener
import net.guizhanss.infinityexpansion2.implementation.listeners.MobDataCardRefreshListener
import net.guizhanss.infinityexpansion2.implementation.listeners.SlimefunRegistryListener
import net.guizhanss.infinityexpansion2.implementation.listeners.VeinMinerListener
import net.guizhanss.infinityexpansion2.implementation.setup.DynamicItemSetup
import net.guizhanss.infinityexpansion2.implementation.setup.ResearchSetup
import net.guizhanss.infinityexpansion2.implementation.tasks.InfinityMatrixTask
import net.guizhanss.infinityexpansion2.utils.UnifiedAssets
import net.guizhanss.infinityexpansion2.utils.UnifiedScheduler
import net.guizhanss.infinityexpansion2.utils.tags.IETag
import org.bukkit.event.HandlerList
import org.bukkit.event.Listener
import java.io.File
import java.io.InputStream
import java.util.concurrent.CopyOnWriteArrayList
import java.util.logging.Level

/** An addon identity inside SlimefunUnified, never a second JavaPlugin. */
class InfinityExpansion2 private constructor(private val host: Slimefun, private val jarFile: File) :
    SlimefunAddon, AutoCloseable {

    override fun getJavaPlugin() = host
    override fun getName() = "InfinityExpansion2"
    override fun getPluginVersion() = "2.0.23"
    override fun getBugTrackerURL() = "https://github.com/wickidcow/SF_InfinityExpansion2/issues"
    val server get() = host.server
    val dataFolder get() = UnifiedAssets.historicalDataFolder(host)
    fun getResource(relative: String): InputStream? = UnifiedAssets.open(relative)

    @Volatile var isClosed = false
        private set
    private val moduleScheduler = UnifiedScheduler(host)
    private val listeners = CopyOnWriteArrayList<Listener>()
    private var matrixTask: InfinityMatrixTask? = null
    private var integration: IntegrationService? = null
    private val command = requireNotNull(host.getCommand("infinityexpansion2")) {
        "Missing InfinityExpansion2 command in the shared descriptor"
    }
    private val previousExecutor = command.executor
    private val previousCompleter = command.tabCompleter
    private var commandHandler: MainCommand? = null

    internal fun registerListener(listener: Listener) {
        check(!isClosed) { "InfinityExpansion2 is shutting down" }
        listeners.add(listener)
        server.pluginManager.registerEvents(listener, host)
    }

    private fun enable() {
        host.logger.info("Loading bundled InfinityExpansion2 2.0.23 (ybw0014, Mooy1, wickidcow and contributors)")
        configService = ConfigService(dataFolder)
        debugService = DebugService(host)
        if (configService.autoUpdate.value) {
            log(Level.WARNING, "Runtime auto-update is disabled in SlimefunUnified; install reviewed experimental builds manually.")
        }
        IETag.reloadAll()
        val lang = configService.lang.value
        localization = LocalizationService(dataFolder, jarFile)
        localization.idPrefix = "IE_"
        localization.addLanguage(lang)
        if (lang != DEFAULT_LANG) localization.addLanguage(DEFAULT_LANG)
        IEItemGroups
        IEItems
        DynamicItemSetup.loadAvailable()
        migrationService = LegacyMigrationService(host)
        if (configService.migrationEnabled.value) migrationService.installStartupAliases()
        LegacyAddonDoctorBridge.register(host)
        LegacyMigrationProviderBridge.register(host)
        if (configService.enableResearches.value) ResearchSetup
        // Optional providers depend on core and may enable after this early registration.
        integrationService = IntegrationService(this).also { integration = it }
        integrationService.activateAvailable()
        commandHandler = MainCommand(command).also { it.register() }
        ArmorItemListener(host)
        BowItemListener(host)
        InfinityMatrixListener(host)
        MobDataCardRefreshListener(host)
        SlimefunRegistryListener(host)
        VeinMinerListener(host)
        matrixTask = InfinityMatrixTask(host)
    }

    override fun close() {
        if (isClosed) return
        isClosed = true
        // Never cancel/unregister by host: it also owns core and other modules.
        cleanup { moduleScheduler.close() }
        cleanup { matrixTask?.close() }
        matrixTask = null
        cleanup { integration?.close() }
        integration = null
        listeners.forEach { cleanup { HandlerList.unregisterAll(it) } }
        listeners.clear()
        cleanup { LegacyAddonDoctorBridge.unregister(host) }
        cleanup { LegacyMigrationProviderBridge.unregister(host) }
        cleanup { LegacyBlockMigrationProviderBridge.unregister(host) }
        if (command.executor === commandHandler) command.setExecutor(previousExecutor)
        if (command.tabCompleter === commandHandler) command.tabCompleter = previousCompleter
        commandHandler = null
    }

    private fun cleanup(action: () -> Unit) {
        runCatching(action).onFailure { host.logger.log(Level.SEVERE, "InfinityExpansion2 cleanup failed", it) }
    }

    companion object {
        const val DEFAULT_LANG = "en"
        private var attempted = false
        lateinit var instance: InfinityExpansion2
            private set
        lateinit var configService: ConfigService
            private set
        lateinit var debugService: DebugService
            private set
        lateinit var localization: LocalizationService
            private set
        lateinit var integrationService: IntegrationService
            private set
        lateinit var migrationService: LegacyMigrationService
            private set

        @JvmStatic @Synchronized
        fun start(host: Slimefun, jarFile: File): InfinityExpansion2 {
            check(!attempted) { "IE2 singleton registration cannot be retried in the same classloader" }
            check(host.server.pluginManager.getPlugin("InfinityExpansion2") == null) {
                "Remove the separate InfinityExpansion2 JAR before starting SlimefunUnified"
            }
            attempted = true
            val module = InfinityExpansion2(host, jarFile)
            instance = module
            try {
                module.enable()
                return module
            } catch (failure: Throwable) {
                module.close()
                throw failure
            }
        }

        @JvmStatic fun stop() {
            if (::instance.isInitialized) instance.close()
        }

        fun scheduler() = instance.moduleScheduler
        fun log(level: Level, message: String) = instance.host.logger.log(level, message)
        fun log(level: Level, ex: Throwable, message: String) = instance.host.logger.log(level, message, ex)
    }
}
