package net.guizhanss.infinityexpansion2.utils

import com.wickidcow.slimefununified.runtime.UnifiedRuntime
import io.github.thebusybiscuit.slimefun4.api.items.SlimefunItem
import org.bukkit.Material
import org.bukkit.entity.Player
import org.bukkit.inventory.ItemStack

/** Render policy only; never edit a recipe, registry, or an actual inventory item. */
internal object UnifiedGuidePolicy {
    fun moduleVisible(player: Player) = UnifiedRuntime.isOwner(player) ||
        UnifiedRuntime.guideVisibleFlag("infinityexpansion2")

    fun targetIcon(player: Player, display: ItemStack?, target: ItemStack): ItemStack? {
        val item = SlimefunItem.getByItem(target)
        return if (item != null && !UnifiedRuntime.isVisible(player, item)) hiddenIcon() else icon(player, display)
    }

    private fun hiddenIcon() = ItemStack(Material.BARRIER).apply {
        val metadata = requireNotNull(itemMeta)
        metadata.setDisplayName("§7Hidden item")
        itemMeta = metadata
    }

    fun icon(player: Player, stack: ItemStack?): ItemStack? {
        if (stack == null) return null
        val item = SlimefunItem.getByItem(stack) ?: return stack
        if (UnifiedRuntime.isVisible(player, item)) return stack
        return hiddenIcon()
    }
}
