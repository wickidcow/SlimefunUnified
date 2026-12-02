"""Exact-pinned manual craft and custom Guide adapters; automated cargo is untouched."""


def adapt_networks_policy(patch, source_prefix="src/main/java/"):
    """Pinned 9757e25 main-source changes; patch asserts every occurrence count."""
    U = "com.wickidcow.slimefununified.runtime.UnifiedRuntime"
    G = "com.balugaq.netex.utils.GuideUtil"
    N = "io.github.sefiraat.networks.Networks"

    def edit(path, old, new, count=1):
        patch(source_prefix + path, old, new, count=count)

    event_paths = (
        ("io/github/sefiraat/networks/slimefun/network/grid/NetworkCraftingGrid.java", "player"),
        ("io/github/sefiraat/networks/slimefun/network/NetworkQuantumWorkbench.java", "player"),
        ("com/ytdd9527/networksexpansion/implementation/machines/networks/advanced/NetworkCraftingGridNewStyle.java", "player"),
        ("com/ytdd9527/networksexpansion/implementation/machines/networks/advanced/SmartNetworkCraftingGridNewStyle.java", "player"),
        ("com/ytdd9527/networksexpansion/core/items/machines/AbstractManualCrafter.java", "player"),
        ("com/ytdd9527/networksexpansion/implementation/machines/manual/StorageUnitUpgradeTable.java", "p"),
    )
    for path, actor in event_paths:
        # Smart grid deliberately reuses its existing cancellation/restore branch.
        edit(path, "if (event.isCancelled()) {",
             f"if (event.isCancelled() || {U}.denyPlayerCraft({actor}, event.getOutput())) {{")

    manual = "com/ytdd9527/networksexpansion/core/items/machines/AbstractManualCrafter.java"
    edit(manual,
         "                if (recipe.getHandler() != null) {\n                    success = recipe.getHandler().handle(player, blockMenu);",
         "                if (recipe.getHandler() != null) {\n"
         "                    for (ItemStack output : recipe.getOutput()) {\n"
         f"                        if ({U}.denyPlayerCraft(player, output)) return;\n"
         "                    }\n                    success = recipe.getHandler().handle(player, blockMenu);")
    edit(manual, "        /*\n         * Do not structurally modify the requirement map while iterating it.",
         "        for (ItemStack output : recipe.getOutput()) {\n"
         f"            if ({U}.denyPlayerCraft(player, output)) return false;\n"
         "        }\n\n        /*\n         * Do not structurally modify the requirement map while iterating it.")
    edit(manual, "            preparedOutputs[i] = event.getOutput();\n        }\n\n",
         "            preparedOutputs[i] = event.getOutput();\n        }\n\n"
         "        // A later output callback may have mutated an earlier prepared output.\n"
         "        for (ItemStack output : preparedOutputs) {\n"
         f"            if ({U}.denyPlayerCraft(player, output)) return false;\n        }}\n\n")

    upgrade = "com/ytdd9527/networksexpansion/implementation/machines/manual/StorageUnitUpgradeTable.java"
    edit(upgrade, "                ItemStack out = each.getValue().clone();\n                if (id != -1) {",
         "                ItemStack out = each.getValue().clone();\n"
         f"                if ({U}.denyPlayerCraft(p, out)) return;\n                if (id != -1) {{")
    persistence = """                    if (DataStorage.isContainerLoaded(id)) {
                        if (DataStorage.getCachedStorageData(id).isPresent()) {
                            StorageUnitData data =
                                DataStorage.getCachedStorageData(id).get();
                            upgrade(data);
                        }
                    } else {
                        // Schedule to the same thread to ensure that this task is running after data request
                        DataStorage.requestStorageData(id);
                        Networks.getQueryQueue().scheduleQuery(() -> {
                            if (DataStorage.getCachedStorageData(id).isPresent()) {
                                StorageUnitData data =
                                    DataStorage.getCachedStorageData(id).get();
                                upgrade(data);
                            }
                            return true;
                        });
                    }
"""
    edit(upgrade, persistence, "")
    edit(upgrade, "                NetworkCraftEvent event = new NetworkCraftEvent(p, this, inputs, out);",
         "                // Event input arrays are mutable; retain a separate private commit snapshot.\n"
         "                ItemStack[] commitInputs = java.util.Arrays.stream(inputs)\n"
         "                    .map(stack -> stack == null ? null : stack.clone()).toArray(ItemStack[]::new);\n"
         "                NetworkCraftEvent event = new NetworkCraftEvent(p, this, inputs, out);")
    edit(upgrade, "                out = event.getOutput();\n\n",
         "                out = event.getOutput();\n\n"
         "                if (out == null || out.getType().isAir() || out.getAmount() <= 0\n"
         "                    || out.getAmount() > out.getMaxStackSize()) return;\n"
         "                for (int i = 0; i < inputSlots.length; i++) {\n"
         "                    if (!java.util.Objects.equals(commitInputs[i], menu.getItemInSlot(inputSlots[i]))) return;\n"
         "                }\n"
         "                if (NetworksDrawer.getBoundId(menu.getItemInSlot(inputSlots[4])) != id) return;\n"
         "                if (id != -1 && NetworksDrawer.getBoundId(out) != id) return;\n"
         "                // Callbacks may change the output slot as well as the event result.\n"
         "                itemInSlot = menu.getItemInSlot(outputSlot);\n"
         "                boolean outputEmpty = itemInSlot == null || itemInSlot.getType().isAir();\n"
         "                if (id != -1 && !outputEmpty) return;\n"
         "                if (!outputEmpty && (!StackUtils.itemsMatch(itemInSlot, out)\n"
         "                    || (long) itemInSlot.getAmount() + out.getAmount()\n"
         "                        > Math.min(itemInSlot.getMaxStackSize(), out.getMaxStackSize()))) return;\n\n"
         "                // Commit drawer metadata only after the final craft output is accepted.\n"
         "                if (id != -1) {\n" + persistence + "                }\n\n")
    edit(upgrade, """                if (itemInSlot == null || itemInSlot.getType() == Material.AIR) {
                    menu.replaceExistingItem(outputSlot, out);
                } else if (StackUtils.itemsMatch(itemInSlot, out)) {
                    if (itemInSlot.getAmount() + (out == null ? 0 : out.getAmount()) <= itemInSlot.getMaxStackSize()) {
                        itemInSlot.setAmount(itemInSlot.getAmount() + (out == null ? 0 : out.getAmount()));
                    } else {
                        return;
                    }
                } else {
                    return;
                }
""", """                if (outputEmpty) {
                    menu.replaceExistingItem(outputSlot, out);
                } else {
                    itemInSlot.setAmount(itemInSlot.getAmount() + out.getAmount());
                }
""")

    guide = "com/balugaq/netex/utils/GuideUtil.java"
    helper = f"""public class GuideUtil {{
    public static boolean canOpenGuide(
        Player player, io.github.thebusybiscuit.slimefun4.api.items.SlimefunItem item) {{
        {N} module = {N}.getInstance();
        return module != null && !module.isClosed() && {U}.isVisible(player, item);
    }}

    public static org.bukkit.inventory.ItemStack policyIcon(
        Player player, org.bukkit.inventory.ItemStack stack) {{
        if (stack == null || canOpenGuide(
            player, io.github.thebusybiscuit.slimefun4.api.items.SlimefunItem.getByItem(stack))) {{
            return stack;
        }}
        return new org.bukkit.inventory.ItemStack(org.bukkit.Material.BARRIER);
    }}
"""
    edit(guide, "public class GuideUtil {\n", helper)
    for declaration in (
        "    public static void openMainMenuAsync(Player player, SlimefunGuideMode mode, int selectedPage) {\n",
        "    public static void openMainMenu(Player player, PlayerProfile profile, SlimefunGuideMode mode, int selectedPage) {\n",
    ):
        edit(guide, declaration, declaration + "        if (!canOpenGuide(player, null)) return;\n")

    # Filter a per-player view before pagination, without modifying shared caches.
    for name, root in (("CraftItemGroup", "this.slimefunItem"), ("TypeItemGroup", "null")):
        path = f"com/balugaq/netex/api/groups/{name}.java"
        edit(path, "        playerProfile.getGuideHistory().add(this, this.page);",
             f"        if (!{G}.canOpenGuide(player, {root})) return;\n"
             "        playerProfile.getGuideHistory().add(this, this.page);")
        title = "this.slimefunItem.getItemName()" if name == "CraftItemGroup" else "ItemStackUtil.getItemName(super.item)"
        replacement_title = title if name == "CraftItemGroup" else f"ItemStackUtil.getItemName({G}.policyIcon(player, super.item))"
        edit(path, f"        ChestMenu chestMenu = new ChestMenu({title});",
             "        List<SlimefunItem> visibleItems = this.slimefunItemList.stream()\n"
             f"            .filter(candidate -> {G}.canOpenGuide(player, candidate)).toList();\n"
             "        int visiblePage = Math.max(1, Math.min(this.page,\n"
             "            (visibleItems.size() - 1) / MAIN_CONTENT.length + 1));\n"
             f"        ChestMenu chestMenu = new ChestMenu({replacement_title});")
        edit(path, "this.slimefunItemList.size()", "visibleItems.size()", count=4)
        edit(path, "this.slimefunItemList.get(index)", "visibleItems.get(index)")
        edit(path, "player, this.page,", "player, visiblePage,", count=2)
        edit(path, "Math.max(this.page - 1, 1)", "Math.max(visiblePage - 1, 1)")
        edit(path, "Math.min(this.page + 1,", "Math.min(visiblePage + 1,")
        edit(path, "int index = i + this.page * MAIN_CONTENT.length - MAIN_CONTENT.length;",
             "int index = i + visiblePage * MAIN_CONTENT.length - MAIN_CONTENT.length;")
        for slot in ("PREVIOUS_SLOT", "NEXT_SLOT"):
            anchor = f"chestMenu.addMenuClickHandler({slot}, (p, slot, item, action) -> {{\n"
            edit(path, anchor, anchor + f"            if (!{G}.canOpenGuide(p, {root})) return false;\n")
        anchor = "                    chestMenu.addMenuClickHandler(MAIN_CONTENT[i], (p, slot, item, action) -> {\n"
        edit(path, anchor, anchor + f"                        if (!{G}.canOpenGuide(p, {root})\n"
             + f"                            || !{G}.canOpenGuide(p, slimefunItem)) return false;\n", count=2)
        edit(path, "if (!event.isCancelled() && !playerProfile.hasUnlocked(research)) {",
             f"if (!event.isCancelled() && {G}.canOpenGuide(player, {root})\n"
             f"                            && {G}.canOpenGuide(player, slimefunItem)\n"
             "                            && !playerProfile.hasUnlocked(research)) {")
        if name == "TypeItemGroup":
            edit(path, "ItemStackUtil.cloneWithoutNBT(super.item)",
                 f"ItemStackUtil.cloneWithoutNBT({G}.policyIcon(player, super.item))")

    recipe_group = "com/balugaq/netex/api/groups/RecipeItemGroup.java"
    edit(recipe_group, "        if (slimefunItem != null) {",
         f"        if (slimefunItem != null && {G}.canOpenGuide(player, slimefunItem)) {{", count=3)
    edit(recipe_group, "        playerProfile.getGuideHistory().add(this, this.page);",
         f"        if (!{G}.canOpenGuide(player, SlimefunItem.getById(this.id))) return;\n"
         "        playerProfile.getGuideHistory().add(this, this.page);")

    # These are guide ChestMenus, not physical BlockMenus. Keep recipe positions/pairs.
    for size, click_count in (("3x3", 6), ("6x6", 8)):
        name = f"SlimefunItem{size}RecipeMenu"
        path = f"com/balugaq/netex/api/menu/common/{name}.java"
        edit(path, f"public class {name} extends ChestMenu {{\n",
             f"public class {name} extends ChestMenu {{\n"
             "    @Override\n    public void open(Player... players) {\n"
             "        for (Player viewer : players) {\n"
             f"            if ({G}.canOpenGuide(viewer, this.slimefunItem)) super.open(viewer);\n"
             "        }\n    }\n\n")
        edit(path, "(p, slot, item, action) -> {\n", "(p, slot, item, action) -> {\n"
             f"                if (!{G}.canOpenGuide(p, this.slimefunItem)) return false;\n", count=click_count)
        edit(path, "(pl, s, is, action) -> {\n", "(pl, s, is, action) -> {\n"
             f"            if (!{G}.canOpenGuide(pl, null)) return false;\n")
        edit(path, "slimefunItem.getRecipeType().toItem())));",
             f"{G}.policyIcon(player, slimefunItem.getRecipeType().toItem()))));")
        edit(path, "ItemStackUtil.cloneWithoutNBT(slimefunItem.getRecipeOutput())",
             f"ItemStackUtil.cloneWithoutNBT({G}.policyIcon(player, slimefunItem.getRecipeOutput()))")
        edit(path, "ItemStack icon = itemStack;", f"ItemStack icon = {G}.policyIcon(player, itemStack);", count=2)
        edit(path, "if (sfItem != null) {", f"if (sfItem != null && {G}.canOpenGuide(player, sfItem)) {{")
        edit(path, "if (slimefunItem != null) {", f"if (slimefunItem != null && {G}.canOpenGuide(player, slimefunItem)) {{")
        edit(path, "            TypeItemGroup typeItemGroup = TypeItemGroup.getByRecipeType(slimefunItem.getRecipeType());",
             f"            if (!{G}.canOpenGuide(p, SlimefunItem.getByItem(slimefunItem.getRecipeType().toItem()))) return false;\n"
             "            TypeItemGroup typeItemGroup = TypeItemGroup.getByRecipeType(slimefunItem.getRecipeType());")
        signature = "    private void setupWorkContent(int page) {\n" if size == "3x3" else "    private ChestMenu setupWorkContent(int page) {\n"
        result = "return;" if size == "3x3" else "return null;"
        edit(path, signature, signature + f"        if (!{G}.canOpenGuide(this.player, this.slimefunItem)) {result}\n")
