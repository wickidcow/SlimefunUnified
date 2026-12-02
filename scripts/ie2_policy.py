"""Apply Unified player policy at pinned IE2 rendering and manual-commit boundaries."""
from ie2_lifecycle import PREFIX, once


def adapt_policy(relative, code):
    if not relative.startswith(PREFIX):
        return code
    path = relative[len(PREFIX):]
    policy = "com.wickidcow.slimefununified.runtime.UnifiedRuntime"
    icons = "net.guizhanss.infinityexpansion2.utils.UnifiedGuidePolicy"
    # Page arrows bypass FlexMenu.open; re-evaluate current policy on every redraw.
    if path == "implementation/guide/items/NormalSlimefunItem.kt":
        code = once(code, "        profile.guideHistory.add(this, page)",
                    "        if (!canOpen(p, profile, mode)) {\n"
                    "            p.closeInventory()\n            return\n        }\n"
                    "        profile.guideHistory.add(this, page)")
    elif path == "implementation/guide/groups/MobSimulationGuide.kt":
        code = once(code, "        (9..44).forEach { slot ->",
                    "        if (!canOpen(p, profile, mode)) {\n"
                    "            p.closeInventory()\n            return\n        }\n"
                    "        (9..44).forEach { slot ->")
    if path in ("implementation/items/machines/abstracts/AbstractCraftingMachine.kt",
                "implementation/items/machines/AdvancedAnvil.kt"):
        # Output-identity policy before input/energy mutations. Automatic ticks,
        # vanilla transformations, rune use and withdrawals remain unchanged.
        code = once(code, "        if (!menu.fits(output, *outputSlots)) {",
                    f"        if ({policy}.denyPlayerCraft(p, output)) return\n"
                    "        if (!menu.fits(output, *outputSlots)) {")
    elif path == "core/menu/FlexMenu.kt":
        code = once(code, "    final override fun open(p: Player, profile: PlayerProfile, mode: SlimefunGuideMode) {",
                    f"    protected open fun canOpen(p: Player, profile: PlayerProfile, mode: SlimefunGuideMode) = {icons}.moduleVisible(p)\n\n"
                    "    final override fun open(p: Player, profile: PlayerProfile, mode: SlimefunGuideMode) {\n"
                    "        if (!canOpen(p, profile, mode)) return")
    elif path == "core/menu/MenuItem.kt":
        code = once(code, "interface MenuItem {", "interface MenuItem {\n\n    fun isVisible(p: Player, profile: PlayerProfile): Boolean = true")
    elif path == "implementation/guide/items/AbstractItem.kt":
        code = once(code, "    override fun getGuideTitle(p: Player): String {",
                    "    override fun canOpen(p: Player, profile: PlayerProfile, mode: SlimefunGuideMode) =\n"
                    f"        {policy}.isVisible(p, sfItem)\n\n"
                    "    override fun getGuideTitle(p: Player): String {")
    elif path == "utils/slimefunext/SlimefunGuideExt.kt":
        code = once(code, "fun displayItem(profile: PlayerProfile, sfItem: SlimefunItem, mode: SlimefunGuideMode, item: ItemStack? = null) {",
                    "fun displayItem(profile: PlayerProfile, sfItem: SlimefunItem, mode: SlimefunGuideMode, item: ItemStack? = null) {\n"
                    "    val player = profile.player ?: return\n"
                    f"    if (!{policy}.isVisible(player, sfItem)) return")
    elif path == "core/commands/subcommands/GuideCommand.kt":
        code = once(code, "                .map { it.id }",
                    f"                .filter {{ sender is Player && {policy}.isVisible(sender, it) }}\n                .map {{ it.id }}")
    elif path == "implementation/guide/groups/AbstractItemGroup.kt":
        code = once(code, "        mode == SlimefunGuideMode.SURVIVAL_MODE", """        mode == SlimefunGuideMode.SURVIVAL_MODE && canOpen(p, profile, mode)

    override fun canOpen(p: Player, profile: PlayerProfile, mode: SlimefunGuideMode) =
        super.canOpen(p, profile, mode) && _menuItems.any { it.isVisible(p, profile) }""")
        code = once(code, """        profile.guideHistory.add(this, page)

        val pages = ceil(_menuItems.size / PAGE_SIZE.toDouble()).toInt()
        val startIdx = (page - 1) * PAGE_SIZE
        val endIdx = min(startIdx + PAGE_SIZE, _menuItems.size)
        val subList = _menuItems.subList(startIdx, endIdx)""", """        if (!canOpen(p, profile, mode)) {
            p.closeInventory()
            return
        }
        val visibleItems = _menuItems.filter { it.isVisible(p, profile) }
        val pages = maxOf(1, ceil(visibleItems.size / PAGE_SIZE.toDouble()).toInt())
        val currentPage = page.coerceIn(1, pages)
        profile.guideHistory.add(this, currentPage)
        val startIdx = (currentPage - 1) * PAGE_SIZE
        val endIdx = min(startIdx + PAGE_SIZE, visibleItems.size)
        val subList = visibleItems.subList(startIdx, endIdx)""")
        code = once(code, "                    item.onClick(p, profile, mode, action)",
                    "                    if (canOpen(p, profile, mode) && item.isVisible(p, profile)) item.onClick(p, profile, mode, action)")
        for old, new in (("getPreviousButton(p, page, pages)", "getPreviousButton(p, currentPage, pages)"),
                         ("if (page > 1)", "if (currentPage > 1)"),
                         ("menu, page - 1)", "menu, currentPage - 1)"),
                         ("getNextButton(p, page, pages)", "getNextButton(p, currentPage, pages)"),
                         ("if (page < pages)", "if (currentPage < pages)"),
                         ("menu, page + 1)", "menu, currentPage + 1)")):
            code = once(code, old, new)
    elif path == "implementation/guide/groups/MainGroup.kt":
        code = once(code, "            object : MenuItem {", "            object : MenuItem {\n"
                    "                override fun isVisible(p: Player, profile: PlayerProfile) =\n"
                    f"                    it.items.any {{ candidate -> {policy}.isVisible(p, candidate) }}")
    elif path == "implementation/guide/groups/DisplaySubGroup.kt":
        code = once(code, "            addMenuItem(object : MenuItem {", "            addMenuItem(object : MenuItem {\n"
                    f"                override fun isVisible(p: Player, profile: PlayerProfile) = {policy}.isVisible(p, sfItem)")
    elif path == "implementation/guide/groups/MobSimulationGuide.kt":
        code = once(code, "    private fun isAvailable(item: SlimefunItem, player: Player) = !item.isHidden && !item.isDisabledIn(player.world)",
                    "    private fun isAvailable(item: SlimefunItem, player: Player) =\n"
                    f"        {icons}.moduleVisible(player) && {policy}.isVisible(player, item) && !item.isHidden && !item.isDisabledIn(player.world)")
    elif path == "implementation/guide/items/NormalSlimefunItem.kt":
        for old, new in (
            ("menu.addItem(slot, ingredient)", f"menu.addItem(slot, {icons}.icon(p, ingredient))"),
            ("menu.addItem(outputSlot, sfItem.recipeOutput,", f"menu.addItem(outputSlot, {icons}.icon(p, sfItem.recipeOutput),"),
            ("menu.addItem(recipeTypeSlot, sfItem.recipeType.getItem(p),", f"menu.addItem(recipeTypeSlot, {icons}.icon(p, sfItem.recipeType.getItem(p)),"),
            ("menu.replaceExistingItem(displayRecipeSlots[index], item)", f"menu.replaceExistingItem(displayRecipeSlots[index], {icons}.icon(p, item))"),
        ):
            code = once(code, old, new)
    elif path in ("implementation/guide/items/InformationItem.kt", "implementation/guide/items/InfinityWorkbenchItem.kt"):
        code = once(code, "menu.addItem(INFO_SLOTS[index], infoItems[index])",
                    f"menu.addItem(INFO_SLOTS[index], {icons}.icon(p, infoItems[index]))")
        if path.endswith("InfinityWorkbenchItem.kt"):
            code = once(code, "menu.addItem(recipeTypeSlot, IEItems.INFINITY_WORKBENCH.toItem())",
                        f"menu.addItem(recipeTypeSlot, {icons}.icon(p, IEItems.INFINITY_WORKBENCH.toItem()))")
    elif path == "implementation/guide/items/InfinityRecipeDisplayMenu.kt":
        code = once(code, "menu.addItem(INFO_SLOTS[idx], item,",
                    f"menu.addItem(INFO_SLOTS[idx], {icons}.icon(p, item),")
    elif path == "implementation/guide/items/SingularityItem.kt":
        code = once(code, "menu.addItem(recipeTypeSlot, sfItem.recipeType.getItem(p))",
                    f"menu.addItem(recipeTypeSlot, {icons}.targetIcon(p, sfItem.recipeType.getItem(p), IEItems.SINGULARITY_CONSTRUCTOR.toItem()))")
        code = once(code, "import net.guizhanss.guizhanlib.kt.minecraft.items.edit\n",
                    "import net.guizhanss.guizhanlib.kt.minecraft.items.edit\nimport net.guizhanss.guizhanlib.kt.slimefun.items.toItem\n")
        # 26.3+ always has per-stack limits; this is not an older-runtime target.
        code = once(code, "import net.guizhanss.guizhanlib.minecraft.utils.MinecraftVersionUtil\n", "")
        code = once(code, """                        if (MinecraftVersionUtil.isAtLeast(1, 20, 5)) {
                            setMaxStackSize(progress.coerceAtMost(99))
                        }""", "                        setMaxStackSize(progress.coerceAtMost(99))")
    return code
