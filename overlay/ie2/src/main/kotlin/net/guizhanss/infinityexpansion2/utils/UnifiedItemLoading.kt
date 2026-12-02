package net.guizhanss.infinityexpansion2.utils

import io.github.thebusybiscuit.slimefun4.api.items.SlimefunItem
import io.github.thebusybiscuit.slimefun4.implementation.Slimefun
import java.util.Collections
import java.util.IdentityHashMap

/** Keep eager IE2 API registration and the finalized-event pass from loading recipes twice. */
internal object UnifiedItemLoading {
    private val initialized = Collections.newSetFromMap(IdentityHashMap<SlimefunItem, Boolean>())

    @Synchronized
    fun afterRegistration(item: SlimefunItem) {
        // Core PostSetup owns all early items, including cards from external addons.
        if (!Slimefun.getRegistryRuntimeService().snapshot.isInitialRegistrationFinalized) return
        if (SlimefunItem.getById(item.id) !== item || !initialized.add(item)) return
        try {
            // Disabled registrations still need their configured permission/texture defaults.
            Slimefun.getItemTextureService().register(listOf(item), true)
            Slimefun.getPermissionsService().update(listOf(item), true)
            // register() already loads enabled runtime items once auto-loading is active.
            if (!Slimefun.getConfigManager().isAutoLoadingEnabled &&
                item in Slimefun.getRegistry().enabledSlimefunItems) {
                item.load()
            }
        } catch (failure: Exception) {
            failed(item, failure)
        } catch (failure: LinkageError) {
            failed(item, failure)
        }
        // Deliberately never retry: a failed load may already have appended recipes.
    }

    private fun failed(item: SlimefunItem, failure: Throwable) {
        Slimefun.getAddonRuntimeHealthService().recordFailure(item.addon.javaPlugin, "item-load:" + item.id, failure)
        item.error("Failed to load newly registered IE2 item", failure)
    }
}
