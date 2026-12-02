"""Pinned IE2 shared-host adaptations. Upstream repositories are read-only inputs."""

PREFIX = "src/main/kotlin/net/guizhanss/infinityexpansion2/"


def once(code, old, new):
    if code.count(old) != 1:
        raise ValueError(f"Pinned IE2 lifecycle anchor drift: {old[:120]!r}")
    return code.replace(old, new, 1)


def adapt_lifecycle(relative, code):
    if not relative.startswith(PREFIX):
        return code
    path = relative[len(PREFIX):]
    if path.startswith("implementation/listeners/") or path == "core/migration/LegacyMigrationService.kt":
        if "plugin.server.pluginManager.registerEvents(this, plugin)" in code:
            code = once(code, "plugin.server.pluginManager.registerEvents(this, plugin)",
                        "InfinityExpansion2.instance.registerListener(this)")
    if path == "core/migration/LegacyMigrationService.kt":
        code = once(code, """        plugin.server.scheduler.runTaskTimer(
            plugin,
            Runnable { processNextQueuedChunk() },""", """        InfinityExpansion2.scheduler().repeat(
            Runnable { processNextQueuedChunk() },""")
        if code.count("plugin.server.scheduler.runTaskLater(plugin, Runnable {") != 2:
            raise ValueError("IE2 delayed migration task anchors changed")
        code = code.replace("plugin.server.scheduler.runTaskLater(plugin, Runnable {",
                            "InfinityExpansion2.scheduler().runLater(Runnable {")
        code = once(code, "plugin.server.scheduler.runTask(plugin, Runnable {",
                    "InfinityExpansion2.scheduler().run(Runnable {")
    elif path.endswith(("LegacyAddonDoctorBridge.kt", "LegacyMigrationProviderBridge.kt",
                        "LegacyBlockMigrationProviderBridge.kt")):
        service = "doctorClass" if path.endswith("LegacyAddonDoctorBridge.kt") else "providerClass"
        code = once(code, "    private var registered = false", """    private var registered = false
    private var ownedService: Class<Any>? = null
    private var ownedProvider: Any? = null

    fun unregister(plugin: org.bukkit.plugin.Plugin) {
        val type = ownedService
        val provider = ownedProvider
        if (type != null && provider != null) plugin.server.servicesManager.unregister(type, provider)
        ownedProvider = null
        ownedService = null
        registered = false
    }""")
        code = once(code, "            registered = true",
                    f"            ownedService = {service}\n            ownedProvider = provider\n            registered = true")
    elif path == "implementation/listeners/MobDataCardRefreshListener.kt":
        code = once(code, "if (!plugin.isEnabled || !isRefreshEnabled()) return",
                    "if (InfinityExpansion2.instance.isClosed || !plugin.isEnabled || !isRefreshEnabled()) return")
        code = once(code, "if (!pending.remove(id, request) || !plugin.isEnabled || !player.isOnline || !isRefreshEnabled())",
                    "if (!pending.remove(id, request) || InfinityExpansion2.instance.isClosed || !plugin.isEnabled || !player.isOnline || !isRefreshEnabled())")
    elif path == "implementation/listeners/SlimefunRegistryListener.kt":
        code = once(code, "        DynamicItemSetup.loadAvailable(finalPass = true)", """        // Core's initial service/recipe loads precede this event. Bring only
        // new IE2 items into those caches; never reload existing registrations.
        val registry = Slimefun.getRegistry()
        val previousIds = registry.allSlimefunItems.mapTo(HashSet()) { it.id }
        DynamicItemSetup.loadAvailable(finalPass = true)
        val newItems = registry.allSlimefunItems.filter {
            it.addon === InfinityExpansion2.instance && previousIds.add(it.id)
        }
        newItems.forEach { net.guizhanss.infinityexpansion2.utils.UnifiedItemLoading.afterRegistration(it) }""")
    elif path == "implementation/items/tools/Oscillator.kt":
        code = once(code, """            // registering is post setup so need to call load manually.
            sfItem.load()""", "            net.guizhanss.infinityexpansion2.utils.UnifiedItemLoading.afterRegistration(sfItem)")
    elif path == "api/InfinityExpansion2API.kt":
        code = once(code, """        // in case autoloading is not yet enabled but item is registered
        if (!SlimefunReflection.isAutoLoadingEnabled()) {
            card.load()
        }""", "        net.guizhanss.infinityexpansion2.utils.UnifiedItemLoading.afterRegistration(card)")
    elif path == "core/commands/subcommands/DoctorCommand.kt":
        code = once(code, "                val aliases = service.aliasesInstalled",
                    "                val aliases = service.aliasesInstalled\n"
                    "                sender.sendMessage(net.guizhanss.infinityexpansion2.utils.UnifiedDiagnostics.registrationStatus())")
    elif path == "core/services/IntegrationService.kt":
        code = adapt_integrations(code)
    elif path == "integration/SlimeHUDIntegration.kt":
        code = once(code, "object SlimeHUDIntegration { init {", """object SlimeHUDIntegration {
    private val callbacks = mutableListOf<java.util.concurrent.atomic.AtomicReference<((HudRequest) -> String)?>>()

    fun detach() {
        // SlimeHUD 1.3.0 has no public unregister API. Release our delegates;
        // provider-owned map entries become inert without touching other handlers.
        callbacks.forEach { it.set(null) }
        callbacks.clear()
    }

    fun register() {
    detach()""")
        code = once(code, """        SlimeHUD.getHudController().registerCustomHandler(sfItem.javaClass) { request ->
            handler.call(sfItem::class.companionObjectInstance, request) as String
        }""", """        val callback = java.util.concurrent.atomic.AtomicReference<((HudRequest) -> String)?>({ request ->
            handler.call(sfItem::class.companionObjectInstance, request) as String
        })
        callbacks.add(callback)
        SlimeHUD.getHudController().registerCustomHandler(sfItem.javaClass) { request ->
            callback.get()?.invoke(request) ?: ""
        }""")
    return code


def adapt_integrations(code):
    code = once(code, "class IntegrationService(private val plugin: InfinityExpansion2) {",
                "class IntegrationService(private val plugin: InfinityExpansion2) : AutoCloseable {")
    code = once(code, '    var slimefunTranslationEnabled = isPluginEnabled("SlimefunTranslation")',
                '    var slimefunTranslationEnabled = false')
    code = once(code, '    var slimeHudEnabled = isPluginEnabled("SlimeHUD")',
                '    var slimeHudEnabled = false')
    code = once(code, """    init {
        if (slimeHudEnabled) {
            SlimeHUDIntegration
        }
    }""", """    private var translationListener: org.bukkit.event.Listener? = null
    private var closed = false
    private val lifecycleListener = net.guizhanss.infinityexpansion2.utils.UnifiedIntegrationListener(this)

    init {
        // Bukkit reflects every declared method, including Kotlin synthetic lambdas.
        // Keep optional provider types off the class registered as a Listener.
        plugin.registerListener(lifecycleListener)
    }

    fun activateAvailable() {
        if (closed) return
        if (!slimefunTranslationEnabled && isPluginEnabled("SlimefunTranslation")) {
            try {
                slimefunTranslationEnabled = true
                translationListener = TranslationsLoadListener(plugin.javaPlugin)
                loadTranslations()
            } catch (failure: Exception) {
                detachTranslations()
                InfinityExpansion2.log(java.util.logging.Level.WARNING, failure, "Unable to activate SlimefunTranslation")
            } catch (failure: LinkageError) {
                detachTranslations()
                InfinityExpansion2.log(java.util.logging.Level.WARNING, failure, "Incompatible SlimefunTranslation API")
            }
        }
        if (!slimeHudEnabled && isPluginEnabled("SlimeHUD")) {
            try {
                SlimeHUDIntegration.register()
                slimeHudEnabled = true
            } catch (failure: Exception) {
                SlimeHUDIntegration.detach()
                InfinityExpansion2.log(java.util.logging.Level.WARNING, failure, "Unable to activate SlimeHUD")
            } catch (failure: LinkageError) {
                runCatching { SlimeHUDIntegration.detach() }
                InfinityExpansion2.log(java.util.logging.Level.WARNING, failure, "Incompatible SlimeHUD API")
            }
        }
    }

    fun onPluginEnable(event: org.bukkit.event.server.PluginEnableEvent) {
        if (event.plugin.name == "SlimefunTranslation" || event.plugin.name == "SlimeHUD") activateAvailable()
    }

    fun onPluginDisable(event: org.bukkit.event.server.PluginDisableEvent) {
        if (event.plugin.name == "SlimefunTranslation") detachTranslations()
        if (event.plugin.name == "SlimeHUD" && slimeHudEnabled) {
            SlimeHUDIntegration.detach()
            slimeHudEnabled = false
        }
    }

    private fun detachTranslations() {
        slimefunTranslationEnabled = false
        translationListener?.let { org.bukkit.event.HandlerList.unregisterAll(it) }
        translationListener = null
        // Translation has no per-addon unregister API. Its data is provider-owned;
        // never clear shared maps or remove entries merely by an IE_ prefix.
    }

    override fun close() {
        closed = true
        org.bukkit.event.HandlerList.unregisterAll(lifecycleListener)
        detachTranslations()
        if (slimeHudEnabled) SlimeHUDIntegration.detach()
        slimeHudEnabled = false
    }""")
    if code.count("net.guizhanss.infinityexpansion2.utils.UnifiedAssets.historicalDataFolder(plugin)") != 2:
        raise ValueError("IE2 translation directory anchors changed")
    code = code.replace("net.guizhanss.infinityexpansion2.utils.UnifiedAssets.historicalDataFolder(plugin)",
                        "plugin.dataFolder")
    code = once(code, "    fun loadTranslations() {",
                "    fun loadTranslations() {\n        if (closed || !slimefunTranslationEnabled) return")
    code = once(code, "SlimefunTranslationAPI.getMessageFactory(InfinityExpansion2.instance).getMessage(sender, key, *args)",
                "net.guizhanss.infinityexpansion2.utils.UnifiedMessages.getMessage(sender, key, *args)")
    code = once(code, "SlimefunTranslationAPI.getMessageFactory(InfinityExpansion2.instance).sendMessage(sender, key, *args)",
                "sender.sendMessage(net.guizhanss.infinityexpansion2.utils.UnifiedMessages.getMessage(sender, key, *args))")
    return code
