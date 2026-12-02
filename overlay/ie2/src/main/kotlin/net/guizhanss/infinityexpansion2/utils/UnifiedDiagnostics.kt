package net.guizhanss.infinityexpansion2.utils

import com.wickidcow.slimefununified.runtime.UnifiedRuntime
import io.github.thebusybiscuit.slimefun4.api.items.SlimefunItem
import io.github.thebusybiscuit.slimefun4.implementation.Slimefun
import net.guizhanss.infinityexpansion2.InfinityExpansion2
import net.guizhanss.infinityexpansion2.core.IERegistry
import net.guizhanss.infinityexpansion2.implementation.items.mobsim.MobDataCard
import net.guizhanss.infinityexpansion2.implementation.recipes.IERecipeTypes
import java.security.MessageDigest

/** Read-only facade-owned census: core plugin counts cannot distinguish embedded addons. */
internal object UnifiedDiagnostics {
    fun registrationStatus(): String {
        val module = InfinityExpansion2.instance
        val registry = Slimefun.getRegistry()
        val all = registry.allSlimefunItems.filter { it.addon === module }
        val enabled = registry.enabledSlimefunItems.count { it.addon === module }
        val ids = all.map { it.id }.sorted()
        val digest = MessageDigest.getInstance("SHA-256")
            .digest(ids.joinToString("\n").toByteArray(Charsets.UTF_8))
            .joinToString("") { "%02x".format(it) }
        val mismatches = all.count { SlimefunItem.getById(it.id) !== it }
        val sentinels = listOf("IE_IRON_SINGULARITY", "IE_INFINITY_WORKBENCH", "IE_STORAGE_UNIT_1", "IE_POWERED_BEDROCK")
        val owned = sentinels.count { SlimefunItem.getById(it)?.addon === module }
        // Crafted cards deliberately share IE_MOB_DATA_CARD. Their persistent mob
        // key, not that generic Slimefun ID, identifies each infuser recipe.
        val expectedCardKeys = registry.enabledSlimefunItems.filter {
            it.addon === module && it is MobDataCard && it.recipeType === IERecipeTypes.MOB_DATA_INFUSER
        }.map { MobDataCard.getMobDataId(it.item) }
        val outputKeys = IERegistry.mobDataInfuserRecipes
            .filter { SlimefunItem.getByItem(it.output) is MobDataCard }
            .map { MobDataCard.getMobDataId(it.output) }
        val invalidCards = expectedCardKeys.count { it.isNullOrBlank() } +
            outputKeys.count { it.isNullOrBlank() || MobDataCard.getMobDataCard(it) == null }
        val expectedCards = expectedCardKeys.filterNotNull().toSet()
        val cardRecipes = outputKeys.filterNotNull()
            .filter { MobDataCard.getMobDataCard(it)?.addon === module }
        val cardIds = cardRecipes.toSet()
        return "Unified IE2 registry: registered=${all.size}; enabled=$enabled; " +
            "duplicate-ids=${ids.size - ids.distinct().size}; identity-mismatches=$mismatches; " +
            "sentinels=$owned/${sentinels.size}; closed=${module.isClosed}; " +
            "bound=${UnifiedRuntime.isBundled("infinityexpansion2")}; " +
            "guide-visible=${UnifiedRuntime.guideVisibleFlag("infinityexpansion2")}; " +
            "player-crafting=${UnifiedRuntime.craftingFlag("infinityexpansion2")}; " +
            "mob-card-recipes=${cardRecipes.size}; mob-card-duplicates=${cardRecipes.size - cardIds.size}; " +
            "mob-card-missing=${(expectedCards - cardIds).size}; mob-card-disabled=${(cardIds - expectedCards).size}; " +
            "mob-card-invalid=$invalidCards; " +
            "ids-sha256=$digest"
    }
}
