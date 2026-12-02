package com.wickidcow.slimefununified.testprobe.ie2storage;

import java.io.File;
import java.lang.reflect.InvocationTargetException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.ArrayList;
import java.util.Base64;
import java.util.Comparator;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;
import net.kyori.adventure.text.Component;
import org.bukkit.Bukkit;
import org.bukkit.Location;
import org.bukkit.Material;
import org.bukkit.NamespacedKey;
import org.bukkit.World;
import org.bukkit.block.Chest;
import org.bukkit.command.Command;
import org.bukkit.command.CommandSender;
import org.bukkit.command.ConsoleCommandSender;
import org.bukkit.configuration.file.YamlConfiguration;
import org.bukkit.inventory.Inventory;
import org.bukkit.inventory.ItemStack;
import org.bukkit.persistence.PersistentDataType;
import org.bukkit.plugin.Plugin;
import org.bukkit.plugin.java.JavaPlugin;

/**
 * Separate test-only observer compiled against provided Paper APIs only.
 * Calls the actual host's public block/menu APIs; never fabricates a player,
 * placement event, machine tick, credit, persistence callback or qualification.
 */
public final class IE2StorageProbe extends JavaPlugin {
    private static final String PREFIX = "UNIFIED_IE2_STORAGE_PROBE ";
    private static final String UNIT_ID = "IE_STORAGE_UNIT_1";
    private static final String STOCK_ID = "IE_MAGSTEEL";
    private static final NamespacedKey CANARY = new NamespacedKey("unified_ie2_probe", "identity");
    private static final NamespacedKey PAYLOAD = new NamespacedKey("unified_ie2_probe", "payload");
    private ClassLoader hostLoader;
    private Class<?> sfItem, storageUtils, storageUnit, storageCache, runtime;
    private Object controller, unit;
    private String token, worldName;
    private File expectedFile;
    private int stage;

    @Override
    public void onEnable() {
        try {
            token = getConfig().getString("fixture-token", "");
            worldName = getConfig().getString("world-name", "");
            expectedFile = new File(getDataFolder(), "expected-fixture.yml");
            guard();
            Plugin host = getServer().getPluginManager().getPlugin("Slimefun");
            require(host != null && host.isEnabled(), "Actual shared core is absent");
            hostLoader = host.getClass().getClassLoader();
            sfItem = type("io.github.thebusybiscuit.slimefun4.api.items.SlimefunItem");
            storageUtils = type("com.xzavier0722.mc.plugin.slimefun4.storage.util.StorageCacheUtils");
            storageUnit = type("net.guizhanss.infinityexpansion2.implementation.items.storage.StorageUnit");
            storageCache = type("net.guizhanss.infinityexpansion2.implementation.items.storage.StorageCache");
            runtime = type("com.wickidcow.slimefununified.runtime.UnifiedRuntime");
            Object database = call(host.getClass(), null, "getDatabaseManager");
            controller = call(database.getClass(), database, "getBlockDataController");
            require(getCommand("ie2storageprobe") != null, "Probe command missing");
            getCommand("ie2storageprobe").setExecutor(this);
        } catch (Exception failure) {
            throw new IllegalStateException("Isolated native IE2 storage fixture unavailable", failure);
        }
    }

    private void guard() throws Exception {
        require(Bukkit.isPrimaryThread(), "Fixture requires the actual Paper server thread");
        require(token.matches("[a-f0-9]{32}") && worldName.equals("unified_ie2_storage_" + token),
            "Unexpected fixture identity");
        Path marker = Path.of(".unified-ie2-storage-fixture");
        require(!Files.isSymbolicLink(marker) && Files.isRegularFile(marker)
            && Files.readString(marker).equals(token + "\n"), "Not a runner-created isolated server");
        require(getServer().getIp().equals("127.0.0.1") && getServer().getOnlinePlayers().isEmpty(),
            "Fixture must be loopback-only with no connected players");
    }

    @Override
    public boolean onCommand(CommandSender sender, Command command, String label, String[] args) {
        if (!(sender instanceof ConsoleCommandSender) || args.length != 2 || !args[0].matches("[a-f0-9]{32}")
                || !List.of("seed", "advance", "capture", "inspect").contains(args[1])) return false;
        Map<String, Object> result = new TreeMap<>();
        result.put("schema", 1);
        result.put("nonce", args[0]);
        result.put("action", args[1]);
        result.put("fixture_token", token);
        result.put("minecraft", Bukkit.getMinecraftVersion());
        result.put("server_version", Bukkit.getVersion());
        try {
            guard();
            unit = registered(UNIT_ID);
            require(storageUnit.isInstance(unit), "Actual pinned IE2 StorageUnit is not registered");
            result.put("bound", call(runtime, null, "isBundled", new Class<?>[] {String.class}, "infinityexpansion2"));
            result.put("guide_visible", call(runtime, null, "guideVisibleFlag", new Class<?>[] {String.class}, "infinityexpansion2"));
            result.put("player_crafting", call(runtime, null, "craftingFlag", new Class<?>[] {String.class}, "infinityexpansion2"));
            require(Boolean.TRUE.equals(result.get("bound")) && Boolean.FALSE.equals(result.get("guide_visible"))
                && Boolean.FALSE.equals(result.get("player_crafting")), "Both IE2 player policy flags must be false");
            World world = Bukkit.getWorld(worldName);
            require(world != null, "Exact fixture world is absent");
            Location machine = at(world, 8), chest = at(world, 10);
            machine.getChunk().load();
            machine.getChunk().addPluginChunkTicket(this);
            chest.getChunk().addPluginChunkTicket(this);
            if (args[1].equals("seed")) {
                seed(machine, chest);
                result.put("status", "SEEDED");
            } else {
                Object block = call(storageUtils, null, "getBlock", new Class<?>[] {Location.class}, machine);
                Object menu = call(storageUtils, null, "getMenu", new Class<?>[] {Location.class}, machine);
                Object cache = menu == null ? null : ((Map<?, ?>) call(storageUnit, unit, "getCaches"))
                    .get(type("io.github.thebusybiscuit.slimefun4.libraries.dough.blocks.BlockPosition")
                        .getConstructor(Location.class).newInstance(machine));
                if (block == null || menu == null || cache == null) {
                    require(args[1].equals("inspect"), "Seeded runtime storage objects disappeared");
                    result.put("status", "WAITING_FOR_RUNTIME_LOAD");
                } else if (args[1].equals("advance")) {
                    require(stage == 1 && !expectedFile.exists(), "Invalid or repeated advance phase");
                    if (ready(menu, cache, 0)) {
                        movePhysicalSource(chest, menu, 1, 37);
                        stage = 2;
                        result.put("status", "ADVANCED");
                    } else result.put("status", "WAITING_FOR_TICK");
                } else if (args[1].equals("capture") && !ready(menu, cache, 37)) {
                    require(stage == 2 && !expectedFile.exists(), "Invalid or repeated capture phase");
                    result.put("status", "WAITING_FOR_TICK");
                } else {
                    require(!args[1].equals("capture") || (stage == 2 && !expectedFile.exists()),
                        "Invalid or repeated capture phase");
                    Map<String, Object> snapshot = snapshot(machine, chest, block, menu, cache);
                    result.put("snapshot", snapshot); // Retain failed actual observations too.
                    result.put("raw_display_template_base64", encode(item(menu, 13)));
                    if (args[1].equals("capture")) {
                        YamlConfiguration expected = new YamlConfiguration();
                        expected.set("fixture-token", token);
                        expected.set("snapshot-json", json(snapshot));
                        Files.writeString(expectedFile.toPath(), expected.saveToString(), StandardOpenOption.CREATE_NEW);
                        stage = 3;
                    }
                    require(expectedFile.isFile() && !Files.isSymbolicLink(expectedFile.toPath()), "Expected fixture absent");
                    YamlConfiguration expected = YamlConfiguration.loadConfiguration(expectedFile);
                    require(expected.getString("fixture-token", "").equals(token), "Saved fixture token differs");
                    YamlConfiguration original = new YamlConfiguration();
                    original.loadFromString(expected.getString("snapshot-json", ""));
                    Map<String, Object> equal = compareItems(original, snapshot);
                    result.put("item_equality", equal);
                    for (Object group : equal.values()) for (Object entry : (List<?>) group) {
                        Map<?, ?> row = (Map<?, ?>) entry;
                        require(Boolean.TRUE.equals(row.get("equals")) && Boolean.TRUE.equals(row.get("similar"))
                            && Boolean.TRUE.equals(row.get("meta_equals")), "Item identity/amount/metadata changed: " + row);
                    }
                    require(json(nonItemState(original.getValues(false))).equals(json(nonItemState(snapshot))),
                        "Saved world/machine state differs from captured state");
                    result.put("status", "READY");
                }
            }
            result.put("ok", true);
        } catch (Throwable failure) {
            result.put("ok", false);
            Throwable cause = failure instanceof InvocationTargetException && failure.getCause() != null
                ? failure.getCause() : failure;
            result.put("error", cause.getClass().getName() + ": " + cause.getMessage());
        }
        getLogger().info(PREFIX + json(result));
        return true;
    }

    private void seed(Location machine, Location chestAt) throws Exception {
        Path seeded = getDataFolder().toPath().resolve("seed-started");
        require(stage == 0 && !Files.exists(seeded) && !expectedFile.exists(), "Fixture can be seeded only once");
        require(machine.getBlock().getType().isAir() && chestAt.getBlock().getType().isAir(), "Fixture locations not untouched air");
        require(call(storageUtils, null, "getBlock", new Class<?>[] {Location.class}, machine) == null,
            "Existing Slimefun storage may not be replaced by a test");
        Files.writeString(seeded, token + "\n", StandardOpenOption.CREATE_NEW);
        machine.getBlock().setType(((ItemStack) call(sfItem, unit, "getItem")).getType(), false);
        chestAt.getBlock().setType(Material.CHEST, false);
        call(controller.getClass(), controller, "createBlock", new Class<?>[] {Location.class, String.class}, machine, UNIT_ID);
        Object menu = call(storageUtils, null, "getMenu", new Class<?>[] {Location.class}, machine);
        require(menu != null, "Core did not initialize real IE2 BlockMenu");
        require(java.util.Arrays.equals((int[]) call(storageUnit, unit, "getInputSlots"), new int[] {10})
            && java.util.Arrays.equals((int[]) call(storageUnit, unit, "getOutputSlots"), new int[] {16}), "Pinned slots changed");
        Inventory chest = chest(chestAt);
        require(chest.isEmpty(), "New source inventory must be empty");
        chest.setItem(0, template(STOCK_ID, "stored", 64));
        chest.setItem(1, template(STOCK_ID, "stored", 37));
        chest.setItem(18, template(STOCK_ID, "chest-alpha", 7));
        chest.setItem(19, template(STOCK_ID, "chest-beta", 19));
        chest.setItem(20, template("IE_MACHINE_CIRCUIT", "circuit", 23));
        chest.setItem(21, template(UNIT_ID, "storage-shell", 1));
        movePhysicalSource(chestAt, menu, 0, 64);
        stage = 1;
    }

    private void movePhysicalSource(Location chestAt, Object menu, int slot, int count) throws Exception {
        Inventory inventory = chest(chestAt);
        ItemStack expected = template(STOCK_ID, "stored", count);
        require(expected.equals(inventory.getItem(slot)) && empty(item(menu, 10)), "Physical source/input changed before transfer");
        inventory.setItem(slot, null); // Debit real world inventory before crediting physical machine input.
        require(empty(inventory.getItem(slot)), "Physical source debit was not retained");
        call(menu.getClass(), menu, "replaceExistingItem", new Class<?>[] {int.class, ItemStack.class}, 10, expected.clone());
        require(expected.equals(item(menu, 10)), "Physical input write was not retained");
    }

    private boolean ready(Object menu, Object cache, int stored) throws Exception {
        require(!Boolean.TRUE.equals(call(storageCache, cache, "hasBlockedTransfer"))
            && !Boolean.TRUE.equals(call(storageCache, cache, "hasUnassignedItems"))
            && !Boolean.TRUE.equals(call(storageCache, cache, "hasInvalidBalance")), "Storage entered blocked/invalid state");
        int amount = ((Number) call(storageCache, cache, "getAmount")).intValue();
        ItemStack input = item(menu, 10), output = item(menu, 16);
        require(amount + quantity(input) + quantity(output) == (stage == 1 ? 64 : 101),
            "Real ticker did not conserve all physical/stored source stock");
        return empty(input) && amount == stored && template(STOCK_ID, "stored", 64).equals(output);
    }

    private Map<String, Object> snapshot(Location machine, Location chestAt, Object block, Object menu, Object cache) throws Exception {
        ItemStack stored = (ItemStack) call(storageCache, cache, "getItemStack");
        ItemStack output = item(menu, 16), input = item(menu, 10);
        require(template(STOCK_ID, "stored", 1).equals(stored) && template(STOCK_ID, "stored", 64).equals(output)
            && empty(input), "Exact registered stored/output template or quantities differ");
        require(UNIT_ID.equals(call(block.getClass(), block, "getSfId")), "Historical storage block ID changed");
        require(STOCK_ID.equals(call(sfItem, call(sfItem, null, "getByItem", new Class<?>[] {ItemStack.class}, stored), "getId")),
            "Actual stored Slimefun identity changed");
        int amount = ((Number) call(storageCache, cache, "getAmount")).intValue();
        Object capacity = call(storageCache, cache, "getLimit");
        Object balance = call(storageUtils, null, "getData", new Class<?>[] {Location.class, String.class}, machine, "stored_amount");
        Object voided = call(storageUtils, null, "getData", new Class<?>[] {Location.class, String.class}, machine, "void_excess");
        require(amount == 37 && ((Number) capacity).intValue() == 1024 && "37".equals(balance) && "false".equals(voided),
            "Real core ledger/capacity differs from IE2 cache");
        require(!Boolean.TRUE.equals(call(storageCache, cache, "getVoidExcess"))
            && !Boolean.TRUE.equals(call(storageCache, cache, "hasBlockedTransfer"))
            && !Boolean.TRUE.equals(call(storageCache, cache, "hasUnassignedItems"))
            && !Boolean.TRUE.equals(call(storageCache, cache, "hasInvalidBalance")), "Unsafe stored cache state");
        Inventory inventory = chest(chestAt);
        for (int slot = 0; slot < 27; slot++) {
            ItemStack expected = switch (slot) {
                case 18 -> template(STOCK_ID, "chest-alpha", 7);
                case 19 -> template(STOCK_ID, "chest-beta", 19);
                case 20 -> template("IE_MACHINE_CIRCUIT", "circuit", 23);
                case 21 -> template(UNIT_ID, "storage-shell", 1);
                default -> null;
            };
            require(expected == null ? empty(inventory.getItem(slot)) : expected.equals(inventory.getItem(slot)),
                "Actual world chest slot changed: " + slot);
        }
        Map<String, Object> result = new TreeMap<>();
        result.put("world_name", worldName);
        result.put("world_uuid", machine.getWorld().getUID().toString());
        result.put("machine_location", position(machine));
        result.put("chest_location", position(chestAt));
        result.put("block_material", machine.getBlock().getType().name());
        result.put("slimefun_id", UNIT_ID);
        result.put("stored_item_id", STOCK_ID);
        result.put("capacity", capacity);
        result.put("stored_amount", amount);
        result.put("ledger_amount", balance);
        result.put("ledger_void_excess", voided);
        result.put("void_excess", false);
        result.put("blocked_transfer", false);
        result.put("total_machine_stock", amount + quantity(input) + quantity(output));
        result.put("input_slot", 10);
        result.put("output_slot", 16);
        result.put("cache_template_base64", encode(stored));
        result.put("physical_input_base64", encode(input));
        result.put("physical_output_base64", encode(output));
        result.put("world_inventory", inventorySnapshot(inventory));
        return result;
    }

    private Map<String, Object> compareItems(YamlConfiguration original, Map<String, Object> actual) {
        List<Map<String, Object>> physical = new ArrayList<>(), machine = new ArrayList<>();
        List<?> before = original.getList("world_inventory"), after = (List<?>) actual.get("world_inventory");
        require(before != null && before.size() == 27 && after.size() == 27, "Saved chest size changed");
        for (int slot = 0; slot < 27; slot++) physical.add(equality("slot-" + slot, before.get(slot), after.get(slot)));
        for (String field : List.of("cache_template_base64", "physical_input_base64", "physical_output_base64")) {
            machine.add(equality(field, original.get(field), actual.get(field)));
        }
        return Map.of("world_inventory", physical, "machine_items", machine);
    }

    private static Map<String, Object> nonItemState(Map<String, Object> source) {
        Map<String, Object> copy = new TreeMap<>(source);
        for (String key : List.of("world_inventory", "cache_template_base64", "physical_input_base64", "physical_output_base64")) copy.remove(key);
        return copy;
    }

    private static Map<String, Object> equality(String entry, Object before, Object after) {
        if (before == null || after == null) return Map.of("entry", entry, "equals", before == after,
            "similar", before == after, "meta_equals", before == after, "bytes_equal", before == after);
        ItemStack a = ItemStack.deserializeBytes(Base64.getDecoder().decode(before.toString()));
        ItemStack b = ItemStack.deserializeBytes(Base64.getDecoder().decode(after.toString()));
        return Map.of("entry", entry, "equals", a.equals(b), "similar", a.isSimilar(b),
            "meta_equals", a.getItemMeta().equals(b.getItemMeta()), "bytes_equal", before.equals(after));
    }

    private Object registered(String id) throws Exception {
        Object registered = call(sfItem, null, "getById", new Class<?>[] {String.class}, id);
        require(registered != null, "Genuine registered IE2 item absent: " + id);
        Object addon = call(sfItem, registered, "getAddon");
        require(type("net.guizhanss.infinityexpansion2.InfinityExpansion2").isInstance(addon), "Unexpected item owner: " + id);
        return registered;
    }

    private ItemStack template(String id, String kind, int amount) throws Exception {
        ItemStack original = (ItemStack) call(sfItem, registered(id), "getItem");
        ItemStack item = ItemStack.deserializeBytes(original.serializeAsBytes());
        item.setAmount(amount);
        var meta = item.getItemMeta();
        meta.displayName(Component.text("IE2 native " + kind));
        meta.lore(List.of(Component.text("fixture " + token), Component.text("Identity, lore and PDC must survive.")));
        meta.getPersistentDataContainer().set(CANARY, PersistentDataType.STRING, token + ":" + kind);
        meta.getPersistentDataContainer().set(PAYLOAD, PersistentDataType.BYTE_ARRAY, new byte[] {0, 1, -1, 42, -128, 127});
        require(item.setItemMeta(meta), "Fixture metadata rejected");
        return item;
    }

    private static Inventory chest(Location at) {
        require(at.getBlock().getState() instanceof Chest, "Actual world chest missing");
        Inventory inventory = ((Chest) at.getBlock().getState()).getBlockInventory();
        require(inventory.getSize() == 27, "Fixture chest must remain single");
        return inventory;
    }
    private static ItemStack item(Object menu, int slot) throws Exception {
        return (ItemStack) call(menu.getClass(), menu, "getItemInSlot", new Class<?>[] {int.class}, slot);
    }
    private static int quantity(ItemStack item) { return empty(item) ? 0 : item.getAmount(); }
    private static boolean empty(ItemStack item) { return item == null || item.getType().isAir(); }
    private static String encode(ItemStack item) { return empty(item) ? null : Base64.getEncoder().encodeToString(item.serializeAsBytes()); }
    private static List<Object> inventorySnapshot(Inventory inventory) {
        List<Object> result = new ArrayList<>();
        for (ItemStack item : inventory.getContents()) result.add(encode(item));
        return result;
    }
    private static Location at(World world, int x) { return new Location(world, x, world.getMaxHeight() - 16, 8); }
    private static List<Object> position(Location at) { return List.of(at.getWorld().getUID().toString(), at.getBlockX(), at.getBlockY(), at.getBlockZ()); }
    private Class<?> type(String name) throws ClassNotFoundException { return Class.forName(name, false, hostLoader); }
    private static Object call(Class<?> type, Object target, String method) throws Exception { return call(type, target, method, new Class<?>[0]); }
    private static Object call(Class<?> type, Object target, String method, Class<?>[] signature, Object... args) throws Exception {
        return type.getMethod(method, signature).invoke(target, args);
    }
    private static void require(boolean condition, String message) { if (!condition) throw new IllegalStateException(message); }

    private static String json(Object value) {
        if (value == null) return "null";
        if (value instanceof Boolean || value instanceof Number) return value.toString();
        if (value instanceof Map<?, ?> map) {
            List<String> parts = new ArrayList<>();
            map.entrySet().stream().sorted(Comparator.comparing(entry -> entry.getKey().toString()))
                .forEach(entry -> parts.add(json(entry.getKey().toString()) + ":" + json(entry.getValue())));
            return "{" + String.join(",", parts) + "}";
        }
        if (value instanceof Iterable<?> list) {
            List<String> parts = new ArrayList<>();
            list.forEach(item -> parts.add(json(item)));
            return "[" + String.join(",", parts) + "]";
        }
        StringBuilder text = new StringBuilder("\"");
        for (char character : value.toString().toCharArray()) {
            switch (character) {
                case '\\' -> text.append("\\\\");
                case '"' -> text.append("\\\"");
                case '\n' -> text.append("\\n");
                case '\r' -> text.append("\\r");
                case '\t' -> text.append("\\t");
                default -> { if (character < 32) text.append(String.format("\\u%04x", (int) character)); else text.append(character); }
            }
        }
        return text.append('"').toString();
    }
}
