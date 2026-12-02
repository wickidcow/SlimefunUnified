package com.wickidcow.slimefununified.testprobe.networks;

import java.io.File;
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Proxy;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.Base64;
import java.util.Collection;
import java.util.Comparator;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;
import java.util.UUID;
import java.util.function.BooleanSupplier;
import net.kyori.adventure.text.Component;
import org.bukkit.Bukkit;
import org.bukkit.Location;
import org.bukkit.Material;
import org.bukkit.NamespacedKey;
import org.bukkit.OfflinePlayer;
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
 * Test-only fixture using the real host's public storage APIs through reflection.
 * It does not simulate a Player, dispatch placement events, or qualify gameplay.
 * It is compiled separately against Paper only and never enters Unified.jar.
 */
public final class NetworksStorageProbe extends JavaPlugin {
    private static final String PREFIX = "UNIFIED_NETWORKS_STORAGE_PROBE ";
    private static final String DRAWER_ID = "NTW_EXPANSION_CARGO_STORAGE_UNIT_1";
    private static final String CORE_ITEM_ID = "MAGIC_LUMP_1";
    private static final NamespacedKey CANARY = new NamespacedKey("unified_networks_probe", "identity");
    private Plugin host;
    private ClassLoader hostLoader;
    private Class<?> sfItem, cache, drawers, dataStorage, storageData, storageType, sourceDebit, runtime;
    private Object blockController;
    private String token;
    private String worldName;
    private File checkpoint;

    @Override
    public void onEnable() {
        try {
            token = getConfig().getString("fixture-token", "");
            worldName = getConfig().getString("world-name", "");
            checkpoint = new File(getDataFolder(), "expected-fixture.yml");
            guard();
            host = getServer().getPluginManager().getPlugin("Slimefun");
            require(host != null && host.isEnabled(), "Actual shared Slimefun host is absent");
            hostLoader = host.getClass().getClassLoader();
            sfItem = type("io.github.thebusybiscuit.slimefun4.api.items.SlimefunItem");
            cache = type("com.xzavier0722.mc.plugin.slimefun4.storage.util.StorageCacheUtils");
            drawers = type("com.ytdd9527.networksexpansion.implementation.machines.unit.NetworksDrawer");
            dataStorage = type("com.ytdd9527.networksexpansion.utils.databases.DataStorage");
            storageData = type("com.balugaq.netex.api.data.StorageUnitData");
            storageType = type("com.balugaq.netex.api.enums.StorageUnitType");
            sourceDebit = type("com.balugaq.netex.api.data.StorageUnitData$SourceDebit");
            runtime = type("com.wickidcow.slimefununified.runtime.UnifiedRuntime");
            Object database = call(host.getClass(), null, "getDatabaseManager", new Class<?>[0]);
            blockController = call(database.getClass(), database, "getBlockDataController", new Class<?>[0]);
            require(getCommand("networksstorageprobe") != null, "Probe command is absent");
            getCommand("networksstorageprobe").setExecutor(this);
        } catch (Exception failure) {
            throw new IllegalStateException("Isolated native Networks storage fixture is unavailable", failure);
        }
    }

    private void guard() throws Exception {
        require(Bukkit.isPrimaryThread(), "Fixture operations require the actual Paper server thread");
        require(token.matches("[a-f0-9]{32}"), "Missing fixture token");
        require(worldName.equals("unified_networks_storage_" + token), "Unexpected fixture world name");
        Path marker = Path.of(".unified-networks-storage-fixture");
        require(!Files.isSymbolicLink(marker) && Files.isRegularFile(marker)
            && Files.readString(marker).equals(token + "\n"), "Not a runner-created isolated server");
        require(getServer().getIp().equals("127.0.0.1") && getServer().getOnlinePlayers().isEmpty(),
            "The test-only fixture must be loopback-only with no connected players");
    }

    @Override
    public boolean onCommand(CommandSender sender, Command command, String label, String[] args) {
        if (!(sender instanceof ConsoleCommandSender) || args.length != 2
            || !args[0].matches("[a-f0-9]{32}") || !List.of("seed", "inspect").contains(args[1])) return false;
        Map<String, Object> result = new TreeMap<>();
        result.put("schema", 1);
        result.put("nonce", args[0]);
        result.put("action", args[1]);
        result.put("fixture_token", token);
        result.put("minecraft", Bukkit.getMinecraftVersion());
        result.put("server_version", Bukkit.getVersion());
        try {
            guard();
            World world = Bukkit.getWorld(worldName);
            require(world != null, "The exact fixture world is absent");
            Location drawer = drawerAt(world);
            world.getChunkAt(drawer).load();
            drawer.getChunk().addPluginChunkTicket(this);
            Location chest = chestAt(world);
            chest.getChunk().addPluginChunkTicket(this);
            if (args[1].equals("seed")) seed(drawer, chest);
            Object block = call(cache, null, "getBlock", new Class<?>[] {Location.class}, drawer);
            Object data = call(drawers, null, "getStorageData", new Class<?>[] {Location.class}, drawer);
            if (block == null || data == null || call(cache, null, "getMenu", new Class<?>[] {Location.class}, drawer) == null) {
                require(args[1].equals("inspect"), "Seed did not publish real drawer/block-menu data");
                result.put("status", "WAITING_FOR_RUNTIME_LOAD");
            } else {
                Map<String, Object> snapshot = snapshot(drawer, chest, block, data);
                result.put("snapshot", snapshot); // Preserve the actual observation even when comparison fails.
                YamlConfiguration expected = YamlConfiguration.loadConfiguration(checkpoint);
                require(expected.getString("fixture-token", "").equals(token), "Expected fixture token is absent");
                Map<String, Object> equality = compareItems(expected, snapshot);
                result.put("item_equality", equality);
                for (Object observations : equality.values()) {
                    for (Object observation : (List<?>) observations) {
                        Map<?, ?> entry = (Map<?, ?>) observation;
                        require(Boolean.TRUE.equals(entry.get("equals")) && Boolean.TRUE.equals(entry.get("similar"))
                            && Boolean.TRUE.equals(entry.get("meta_equals")), "Actual item identity/amount/metadata changed: " + entry);
                    }
                }
                YamlConfiguration original = new YamlConfiguration();
                original.loadFromString(expected.getString("snapshot-json", ""));
                require(json(nonItemState(snapshot)).equals(json(nonItemState(original.getValues(false)))),
                    "Real world/block/container state differs from the seeded checkpoint");
                result.put("status", "READY");
                result.put("checks", Map.of("refused_source_unchanged", expected.getBoolean("refused-source-unchanged"),
                    "reentrant_deposit_rejected", expected.getBoolean("reentrant-deposit-rejected"),
                    "physical_source_debits", expected.getInt("physical-source-debits")));
                result.put("bound", call(runtime, null, "isBundled", new Class<?>[] {String.class}, "networks"));
                result.put("guide_visible", call(runtime, null, "guideVisibleFlag", new Class<?>[] {String.class}, "networks"));
                result.put("player_crafting", call(runtime, null, "craftingFlag", new Class<?>[] {String.class}, "networks"));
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

    private void seed(Location drawer, Location chestAt) throws Exception {
        require(!checkpoint.exists(), "A fixture may be seeded only once");
        require(drawer.getBlock().getType().isAir() && chestAt.getBlock().getType().isAir(),
            "The fixture locations must be untouched air");
        require(call(cache, null, "getBlock", new Class<?>[] {Location.class}, drawer) == null,
            "Existing Slimefun block data cannot be replaced by a test");
        Object registered = call(sfItem, null, "getById", new Class<?>[] {String.class}, DRAWER_ID);
        require(registered != null && drawers.isInstance(registered), "Pinned drawer implementation is not registered");
        Object module = call(type("io.github.sefiraat.networks.Networks"), null, "getInstance", new Class<?>[0]);
        require(call(sfItem, registered, "getAddon", new Class<?>[0]) == module, "Drawer belongs to a different addon");
        ItemStack drawerTemplate = clean((ItemStack) call(sfItem, registered, "getItem", new Class<?>[0]));
        drawer.getBlock().setType(drawerTemplate.getType(), false);
        chestAt.getBlock().setType(Material.CHEST, false);
        call(blockController.getClass(), blockController, "createBlock",
            new Class<?>[] {Location.class, String.class}, drawer, DRAWER_ID);
        Object tiny = storageType.getField("TINY").get(null);
        UUID owner = UUID.nameUUIDFromBytes(("networks-fixture:" + token).getBytes(StandardCharsets.UTF_8));
        Object data = call(dataStorage, null, "createStorageUnitData",
            new Class<?>[] {OfflinePlayer.class, storageType, Location.class}, Bukkit.getOfflinePlayer(owner), tiny, drawer);
        int id = ((Number) call(storageData, data, "getId", new Class<?>[0])).intValue();
        call(drawers, null, "setStorageData", new Class<?>[] {Location.class, storageData}, drawer, data);
        call(drawers, null, "addBlockInfo", new Class<?>[] {Location.class, int.class, boolean.class, boolean.class},
            drawer, id, false, false);
        Inventory inventory = ((Chest) chestAt.getBlock().getState()).getBlockInventory();
        require(inventory.isEmpty(), "The new source inventory must be empty");
        inventory.setItem(0, template("alpha", 40));
        inventory.setItem(1, template("alpha", 27));
        inventory.setItem(2, template("beta", 19));
        inventory.setItem(3, coreTemplate(11));
        String beforeRefusal = json(inventorySnapshot(inventory));
        int[] refusedCalls = {0};
        Object refusal = debitProxy((amount, unchanged) -> { refusedCalls[0]++; return false; });
        int refused = deposit(data, drawer, inventory.getItem(0).clone(), refusal);
        require(refused == 0 && refusedCalls[0] == 1 && storedAmount(data) == 0
            && beforeRefusal.equals(json(inventorySnapshot(inventory))), "Refused source debit changed ownership");
        int[] debitCalls = {0};
        int[] reentrantCalls = {0};
        int[] reentrantResult = {-1};
        for (int slot = 0; slot < 4; slot++) {
            int sourceSlot = slot;
            ItemStack incoming = inventory.getItem(sourceSlot).clone();
            Object debit = debitProxy((amount, unchanged) -> {
                require(unchanged.getAsBoolean() && incoming.equals(inventory.getItem(sourceSlot)),
                    "The real source inventory or drawer changed before debit");
                if (sourceSlot == 0) {
                    Object nested = debitProxy((ignored, guard) -> { reentrantCalls[0]++; return false; });
                    reentrantResult[0] = deposit(data, drawer, incoming.clone(), nested);
                    require(reentrantResult[0] == 0 && reentrantCalls[0] == 0,
                        "Reentrant transfer crossed the real source-debit boundary");
                }
                require(amount > 0 && amount <= incoming.getAmount(), "Invalid physical debit quantity");
                ItemStack remaining = incoming.clone();
                remaining.setAmount(incoming.getAmount() - amount);
                inventory.setItem(sourceSlot, remaining.getAmount() == 0 ? null : remaining);
                ItemStack observed = inventory.getItem(sourceSlot);
                require(remaining.getAmount() == 0 ? observed == null : remaining.equals(observed),
                    "Physical inventory debit did not produce the exact state");
                debitCalls[0]++;
                return true;
            });
            require(deposit(data, drawer, incoming, debit) == incoming.getAmount(), "Actual drawer refused expected stock");
        }
        require(storedAmount(data) == 97 && debitCalls[0] == 4, "Source/drawer amount conservation failed");
        ItemStack bound = (ItemStack) call(drawers, null, "bindIdNew",
            new Class<?>[] {ItemStack.class, int.class, boolean.class, boolean.class}, drawerTemplate, id, false, false);
        inventory.setItem(18, clean(bound));
        inventory.setItem(19, template("alpha", 1));
        inventory.setItem(20, template("beta", 1));
        inventory.setItem(21, coreTemplate(1));
        Object block = call(cache, null, "getBlock", new Class<?>[] {Location.class}, drawer);
        YamlConfiguration expected = new YamlConfiguration();
        expected.set("fixture-token", token);
        expected.set("snapshot-json", json(snapshot(drawer, chestAt, block, data)));
        expected.set("refused-source-unchanged", true);
        expected.set("reentrant-deposit-rejected", reentrantResult[0] == 0 && reentrantCalls[0] == 0);
        expected.set("physical-source-debits", debitCalls[0]);
        expected.save(checkpoint);
        call(dataStorage, null, "saveAmountChange", new Class<?>[0]);
        drawer.getWorld().save();
    }

    private Map<String, Object> snapshot(Location drawer, Location chestAt, Object block, Object data) throws Exception {
        require(block != null && data != null && chestAt.getBlock().getState() instanceof Chest,
            "Actual world blocks or storage are absent");
        require(DRAWER_ID.equals(call(block.getClass(), block, "getSfId", new Class<?>[0])), "Historical block ID changed");
        require(!Boolean.TRUE.equals(call(storageData, data, "hasUnverifiedSourceTransfer", new Class<?>[0])),
            "Drawer reports an unverified source transfer");
        int id = ((Number) call(storageData, data, "getId", new Class<?>[0])).intValue();
        require(String.valueOf(id).equals(call(cache, null, "getData",
            new Class<?>[] {Location.class, String.class}, drawer, "containerId")), "Block and drawer identity diverged");
        Inventory inventory = ((Chest) chestAt.getBlock().getState()).getBlockInventory();
        require(((Number) call(drawers, null, "getBoundId", new Class<?>[] {ItemStack.class}, inventory.getItem(18))).intValue() == id,
            "Saved bound drawer item lost its historical container ID");
        List<Map<String, Object>> items = new ArrayList<>();
        for (Object container : (Collection<?>) call(storageData, data, "copyStoredItems", new Class<?>[0])) {
            ItemStack sample = clean((ItemStack) call(container.getClass(), container, "getSample", new Class<?>[0]));
            String kind = sample.equals(template("alpha", 1)) ? "alpha" : sample.equals(template("beta", 1)) ? "beta"
                : sample.equals(coreTemplate(1)) ? CORE_ITEM_ID : "unexpected";
            require(!kind.equals("unexpected"), "Persisted item template/metadata changed");
            int amount = ((Number) call(container.getClass(), container, "getAmount", new Class<?>[0])).intValue();
            require(amount == switch (kind) { case "alpha" -> 67; case "beta" -> 19; default -> 11; },
                "Persisted amount differs for " + kind);
            items.add(Map.of("item_id", call(container.getClass(), container, "getId", new Class<?>[0]),
                "kind", kind, "amount", amount, "template_base64", encode(sample)));
        }
        require(items.size() == 3 && items.stream().map(item -> item.get("kind")).distinct().count() == 3,
            "Missing, duplicate, or conflated storage template");
        items.sort(Comparator.comparing(item -> ((Number) item.get("item_id")).intValue()));
        Map<String, Object> result = new TreeMap<>();
        result.put("world_uuid", drawer.getWorld().getUID().toString());
        result.put("world_name", worldName);
        result.put("drawer_location", position(drawer));
        result.put("chest_location", position(chestAt));
        result.put("block_material", drawer.getBlock().getType().name());
        result.put("slimefun_id", DRAWER_ID);
        result.put("container_id", id);
        result.put("owner_uuid", ((OfflinePlayer) call(storageData, data, "getOwner", new Class<?>[0])).getUniqueId().toString());
        result.put("size_type", call(storageData, data, "getSizeType", new Class<?>[0]).toString());
        result.put("placed", call(storageData, data, "isPlaced", new Class<?>[0]));
        result.put("last_location", position((Location) call(storageData, data, "getLastLocation", new Class<?>[0])));
        result.put("locked", call(drawers, null, "isLocked", new Class<?>[] {Location.class}, drawer));
        result.put("void_excess", call(drawers, null, "isVoidExcess", new Class<?>[] {Location.class}, drawer));
        result.put("items", items);
        result.put("total_stored", storedAmount(data));
        result.put("world_inventory", inventorySnapshot(inventory));
        require(result.get("placed").equals(true) && result.get("size_type").equals("TINY")
            && result.get("locked").equals(false) && result.get("void_excess").equals(false)
            && result.get("last_location").equals(result.get("drawer_location")), "Container placement metadata changed");
        return result;
    }

    private Object debitProxy(Debit operation) {
        return Proxy.newProxyInstance(hostLoader, new Class<?>[] {sourceDebit}, (proxy, method, args) -> {
            if (method.getName().equals("commit")) return operation.commit((Integer) args[0], (BooleanSupplier) args[1]);
            return switch (method.getName()) {
                case "toString" -> "NetworksFixtureSourceDebit";
                case "hashCode" -> System.identityHashCode(proxy);
                case "equals" -> args != null && args.length == 1 && args[0] == proxy;
                default -> throw new UnsupportedOperationException(method.toString());
            };
        });
    }

    private static Map<String, Object> compareItems(YamlConfiguration expected, Map<String, Object> snapshot)
        throws Exception {
        YamlConfiguration original = new YamlConfiguration();
        original.loadFromString(expected.getString("snapshot-json", ""));
        List<?> savedSlots = original.getList("world_inventory");
        List<?> actualSlots = (List<?>) snapshot.get("world_inventory");
        require(savedSlots != null && savedSlots.size() == actualSlots.size(), "World inventory size changed");
        List<Map<String, Object>> inventory = new ArrayList<>();
        for (int slot = 0; slot < savedSlots.size(); slot++) {
            inventory.add(itemEquality("slot-" + slot, savedSlots.get(slot), actualSlots.get(slot)));
        }
        List<Map<?, ?>> savedItems = original.getMapList("items");
        List<Map<String, Object>> templates = new ArrayList<>();
        for (Object value : (List<?>) snapshot.get("items")) {
            Map<?, ?> item = (Map<?, ?>) value;
            Map<?, ?> saved = savedItems.stream().filter(row -> row.get("kind").equals(item.get("kind")))
                .findFirst().orElseThrow(() -> new IllegalStateException("Stored template kind changed"));
            templates.add(itemEquality(item.get("kind").toString(), saved.get("template_base64"), item.get("template_base64")));
        }
        return Map.of("world_inventory", inventory, "stored_templates", templates);
    }

    private static Map<String, Object> nonItemState(Map<String, Object> snapshot) {
        Map<String, Object> result = new TreeMap<>(snapshot);
        result.remove("world_inventory"); // All slots are checked with actual ItemStack.equals above.
        List<Map<String, Object>> items = new ArrayList<>();
        for (Object value : (List<?>) snapshot.get("items")) {
            Map<String, Object> item = new TreeMap<>();
            ((Map<?, ?>) value).forEach((key, entry) -> {
                if (!key.equals("template_base64")) item.put(key.toString(), entry);
            });
            items.add(item);
        }
        result.put("items", items);
        return result;
    }

    private static Map<String, Object> itemEquality(String label, Object before, Object after) {
        if (before == null || after == null) return Map.of("entry", label, "equals", before == after,
            "similar", before == after, "meta_equals", before == after, "bytes_equal", before == after);
        ItemStack original = ItemStack.deserializeBytes(Base64.getDecoder().decode(before.toString()));
        ItemStack current = ItemStack.deserializeBytes(Base64.getDecoder().decode(after.toString()));
        return Map.of("entry", label, "equals", original.equals(current), "similar", original.isSimilar(current),
            "meta_equals", original.getItemMeta().equals(current.getItemMeta()), "bytes_equal", before.equals(after));
    }

    private int deposit(Object data, Location at, ItemStack incoming, Object debit) throws Exception {
        return ((Number) call(storageData, data, "depositFromVerifiedSource",
            new Class<?>[] {Location.class, ItemStack.class, boolean.class, boolean.class, sourceDebit},
            at, incoming, false, false, debit)).intValue();
    }

    private long storedAmount(Object data) throws Exception {
        return ((Number) call(storageData, data, "getTotalAmountLong", new Class<?>[0])).longValue();
    }

    private ItemStack template(String kind, int amount) {
        ItemStack item = new ItemStack(Material.DIAMOND, amount);
        var meta = item.getItemMeta();
        meta.displayName(Component.text("Networks native " + kind));
        meta.getPersistentDataContainer().set(CANARY, PersistentDataType.STRING, token + ":" + kind);
        item.setItemMeta(meta);
        return item;
    }

    private ItemStack coreTemplate(int amount) throws Exception {
        Object registered = call(sfItem, null, "getById", new Class<?>[] {String.class}, CORE_ITEM_ID);
        require(registered != null, "Registered core item is absent");
        ItemStack item = clean((ItemStack) call(sfItem, registered, "getItem", new Class<?>[0]));
        item.setAmount(amount);
        return item;
    }

    private static ItemStack clean(ItemStack item) { return ItemStack.deserializeBytes(item.serializeAsBytes()); }
    private static String encode(ItemStack item) { return Base64.getEncoder().encodeToString(item.serializeAsBytes()); }
    private static List<Object> inventorySnapshot(Inventory inventory) {
        List<Object> slots = new ArrayList<>();
        for (ItemStack item : inventory.getContents()) slots.add(item == null || item.getType().isAir() ? null : encode(item));
        return slots;
    }
    private Location drawerAt(World world) { return new Location(world, 8, world.getMaxHeight() - 16, 8); }
    private Location chestAt(World world) { return new Location(world, 10, world.getMaxHeight() - 16, 8); }
    private static List<Object> position(Location location) {
        return List.of(location.getWorld().getUID().toString(), location.getBlockX(), location.getBlockY(), location.getBlockZ());
    }
    private Class<?> type(String name) throws ClassNotFoundException { return Class.forName(name, false, hostLoader); }
    private static Object call(Class<?> type, Object receiver, String method, Class<?>[] types, Object... args) throws Exception {
        return type.getMethod(method, types).invoke(receiver, args);
    }
    private static void require(boolean condition, String message) {
        if (!condition) throw new IllegalStateException(message);
    }
    @FunctionalInterface private interface Debit { boolean commit(int amount, BooleanSupplier unchanged) throws Exception; }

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
