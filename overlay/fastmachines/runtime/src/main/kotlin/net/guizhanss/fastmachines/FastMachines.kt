package net.guizhanss.fastmachines

// GPL-3.0. Shared-host adaptation of FastMachines 1.0.4, source 695ac4e.
// Original authors: ybw0014, AlbionMC and credited upstream contributors.
// No standalone JavaPlugin, runtime library downloader or additional telemetry client.
import io.github.thebusybiscuit.slimefun4.api.SlimefunAddon
import io.github.thebusybiscuit.slimefun4.api.items.SlimefunItem
import io.github.thebusybiscuit.slimefun4.implementation.Slimefun
import net.guizhanss.fastmachines.core.FMRegistry
import net.guizhanss.fastmachines.core.services.ConfigService
import net.guizhanss.fastmachines.core.services.IntegrationService
import net.guizhanss.fastmachines.core.services.LocalizationService
import net.guizhanss.fastmachines.implementation.groups.FMItemGroups
import net.guizhanss.fastmachines.implementation.items.FMItems
import net.guizhanss.fastmachines.implementation.listeners.CauldronListener
import net.guizhanss.fastmachines.implementation.listeners.GravityListener
import net.guizhanss.fastmachines.implementation.listeners.HopperListener
import net.guizhanss.fastmachines.implementation.listeners.PlayerProfileListener
import net.guizhanss.fastmachines.implementation.listeners.SlimefunRegistryListener
import net.guizhanss.fastmachines.implementation.setup.ResearchSetup
import net.guizhanss.fastmachines.implementation.tasks.FastMachineTickingTask
import net.guizhanss.fastmachines.unified.FastMachinesAssets
import net.guizhanss.fastmachines.unified.FastMachinesLifecycle
import net.guizhanss.fastmachines.unified.FastMachinesScheduler
import net.guizhanss.infinityexpansion2.InfinityExpansion2
import org.bukkit.Bukkit
import org.bukkit.event.HandlerList
import org.bukkit.event.Listener
import java.util.logging.Level

/** Dormant shared-host source adapter; no bootstrap calls start in this milestone. */
class FastMachines private constructor(private val host: Slimefun, private val embeddedIe2: InfinityExpansion2) :
    SlimefunAddon, AutoCloseable {

    private val lifecycle = FastMachinesLifecycle {
        check(Bukkit.isPrimaryThread()) { "FastMachines lifecycle requires the Paper server thread" }
    }
    private val moduleScheduler = FastMachinesScheduler(host, lifecycle)
    private val listeners = mutableMapOf<Listener, AutoCloseable>()
    override fun getJavaPlugin() = host
    override fun getName() = "FastMachines"
    override fun getPluginVersion() = "1.0.4"
    override fun getBugTrackerURL() = "https://github.com/wickidcow/SF_FastMachines/issues"
    override fun getLogger() = host.logger
    val server get() = host.server
    val dataFolder get() = FastMachinesAssets.historicalDataFolder(host.dataFolder)
    val isClosed get() = lifecycle.state == FastMachinesLifecycle.State.CLOSED

    internal fun registerListener(listener: Listener) {
        lifecycle.requireOpen()
        check(listener !in listeners) { "FastMachines listener is already registered" }
        val ownership = lifecycle.own(AutoCloseable {
            HandlerList.unregisterAll(listener)
            listeners.remove(listener)
        })
        listeners[listener] = ownership
        server.pluginManager.registerEvents(listener, host)
    }

    internal fun unregisterListener(listener: Listener) {
        lifecycle.requireOpen()
        listeners[listener]?.close()
    }

    internal fun isProviderEnabled(name: String): Boolean = when (name) {
        "InfinityExpansion2" -> embeddedIe2.javaPlugin === host && !embeddedIe2.isClosed
        else -> server.pluginManager.isPluginEnabled(name)
    }

    private fun enable() = lifecycle.start {
        host.logger.info("Loading bundled FastMachines 1.0.4 (ybw0014, AlbionMC and contributors)")
        FMRegistry
        configService = ConfigService(this)
        if (configService.autoUpdate.value) {
            log(Level.WARNING, "FastMachines runtime auto-update is disabled in SlimefunUnified.")
        }
        debug("Debug mode is enabled.")
        val lang = configService.lang.value
        localization = LocalizationService(this)
        localization.idPrefix = "FM_"
        localization.addLanguage(lang)
        if (lang != DEFAULT_LANG) localization.addLanguage(DEFAULT_LANG)
        log(Level.INFO, "Loaded language {0}.", lang)
        integrationService = IntegrationService(this)
        FMItemGroups
        FMItems
        if (configService.enableResearches.value) ResearchSetup
        CauldronListener(this)
        GravityListener(this)
        HopperListener(this)
        PlayerProfileListener(this)
        SlimefunRegistryListener(this)
        FastMachineTickingTask()
    }

    override fun close() = lifecycle.close()

    companion object {
        const val DEFAULT_LANG = "en-US"
        private var attempted = false
        lateinit var instance: FastMachines
            private set
        lateinit var configService: ConfigService
            private set
        lateinit var localization: LocalizationService
            private set
        lateinit var integrationService: IntegrationService
            private set

        @JvmStatic @Synchronized
        fun start(host: Slimefun, embeddedIe2: InfinityExpansion2): FastMachines {
            check(Bukkit.isPrimaryThread()) { "FastMachines must start on the Paper server thread" }
            check(!attempted) { "FastMachines singleton registration cannot be retried in the same classloader" }
            check(embeddedIe2.javaPlugin === host && !embeddedIe2.isClosed) { "FastMachines requires the active embedded IE2 facade" }
            check(host.server.pluginManager.plugins.none {
                it !== host && (it.name.equals("FastMachines", true) || it.javaClass.name == FastMachines::class.java.name)
            }) { "Remove the separate FastMachines JAR before using bundled FastMachines" }
            FastMachinesAssets.open("item-ids-1.0.4.txt").bufferedReader(Charsets.UTF_8).useLines { ids ->
                ids.filter { it.isNotBlank() }.forEach { id ->
                    check(SlimefunItem.getById(id) == null) { "FastMachines item ID already registered: $id" }
                }
            }
            attempted = true
            val module = FastMachines(host, embeddedIe2)
            instance = module
            module.enable() // Lifecycle closes every owned resource if startup throws.
            return module
        }

        @JvmStatic fun stop() {
            if (::instance.isInitialized) instance.close()
        }

        internal fun scheduler() = instance.moduleScheduler
        fun useBukkitItemComparison(): Boolean =
            !Companion::configService.isInitialized || configService.fmUseBukkitItemComparison.value
        fun log(level: Level, message: String) = instance.host.logger.log(level, message)
        fun log(level: Level, message: String, vararg args: Any) = instance.host.logger.log(level, message, args)
        fun log(level: Level, ex: Throwable, message: String) = instance.host.logger.log(level, message, ex)
        fun debug(message: String) {
            if (Companion::configService.isInitialized && configService.debug.value) log(Level.INFO, "[DEBUG] $message")
        }
    }
}
