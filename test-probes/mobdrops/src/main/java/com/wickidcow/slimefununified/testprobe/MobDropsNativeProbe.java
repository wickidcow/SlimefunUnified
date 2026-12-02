package com.wickidcow.slimefununified.testprobe;

import java.lang.reflect.Method;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.HexFormat;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;
import java.util.UUID;
import org.bukkit.Location;
import org.bukkit.NamespacedKey;
import org.bukkit.World;
import org.bukkit.command.Command;
import org.bukkit.command.CommandSender;
import org.bukkit.command.ConsoleCommandSender;
import org.bukkit.command.PluginIdentifiableCommand;
import org.bukkit.entity.EntityType;
import org.bukkit.entity.LivingEntity;
import org.bukkit.entity.Mob;
import org.bukkit.event.EventHandler;
import org.bukkit.event.EventPriority;
import org.bukkit.event.HandlerList;
import org.bukkit.event.Listener;
import org.bukkit.event.entity.EntityDeathEvent;
import org.bukkit.inventory.ItemStack;
import org.bukkit.persistence.PersistentDataType;
import org.bukkit.plugin.Plugin;
import org.bukkit.plugin.java.JavaPlugin;

/** Test-only Paper probe. No Slimefun/addon implementation is linked or packaged here. */
public final class MobDropsNativeProbe extends JavaPlugin implements Listener {
    private static final String PREFIX = "UNIFIED_MOBDROPS_PROBE ";
    private static final String ITEM = "MAGIC_LUMP_1";
    private static final String NAME = "\u00a7aUnified MobDrops Probe";
    private static final NamespacedKey TAG = new NamespacedKey("unified_mobdrops_probe", "eligible");
    private final Map<UUID, Observation> pending = new HashMap<>();
    private Plugin host;
    private Class<?> moduleClass;
    private Class<?> runtimeClass;
    private Class<?> itemClass;
    private Method lookupItem;

    @Override
    public void onEnable() {
        try {
            host = getServer().getPluginManager().getPlugin("Slimefun");
            if (host == null || !host.isEnabled()) throw new IllegalStateException("Shared Slimefun host is absent");
            ClassLoader loader = host.getClass().getClassLoader();
            moduleClass = Class.forName("dev.walshy.sfmobdrops.SfMobDrops", true, loader);
            runtimeClass = Class.forName("com.wickidcow.slimefununified.runtime.UnifiedRuntime", true, loader);
            itemClass = Class.forName("io.github.thebusybiscuit.slimefun4.api.items.SlimefunItem", true, loader);
            lookupItem = itemClass.getMethod("getByItem", ItemStack.class);
            getServer().getPluginManager().registerEvents(this, this);
            if (getCommand("mobdropsprobe") == null) throw new IllegalStateException("Probe command is absent");
            getCommand("mobdropsprobe").setExecutor(this);
        } catch (ReflectiveOperationException exception) {
            throw new IllegalStateException("Actual source-integrated MobDrops is required before native testing", exception);
        }
    }

    @Override
    public boolean onCommand(CommandSender sender, Command command, String label, String[] args) {
        // This destructive test command is console-only in a fresh isolated world.
        if (!(sender instanceof ConsoleCommandSender) || args.length != 2
            || !args[0].matches("[a-f0-9]{32}")
            || !List.of("baseline", "retained", "empty", "legacy", "restored", "restart").contains(args[1])) {
            return false;
        }
        Map<String, Object> result = new TreeMap<>();
        result.put("schema", 1);
        result.put("nonce", args[0]);
        result.put("suite", args[1]);
        try {
            result.put("server_name", getServer().getName());
            result.put("minecraft_version", getServer().getMinecraftVersion());
            result.put("server_version", getServer().getVersion());
            Object module = moduleClass.getMethod("getInstance").invoke(null);
            result.putAll(registry(module));
            World world = getServer().getWorlds().getFirst();
            result.put("world_uuid", world.getUID().toString());
            Object registeredItem = itemClass.getMethod("getById", String.class).invoke(null, ITEM);
            if (registeredItem == null || Boolean.TRUE.equals(
                itemClass.getMethod("isDisabledIn", World.class).invoke(registeredItem, world))) {
                throw new IllegalStateException("Probe item is missing or disabled in the actual world");
            }
            ItemStack template = ((ItemStack) itemClass.getMethod("getItem").invoke(registeredItem)).clone();
            List<Map<String, Object>> cases = new ArrayList<>();
            cases.add(kill(world, "matching", EntityType.ZOMBIE, NAME, true));
            if (args[1].equals("baseline") || args[1].equals("restart")) {
                cases.add(kill(world, "wrong_entity", EntityType.SKELETON, NAME, true));
                cases.add(kill(world, "wrong_name", EntityType.ZOMBIE, "Different name", true));
                cases.add(kill(world, "missing_tag", EntityType.ZOMBIE, NAME, false));
            }
            result.put("cases", cases);
            result.put("template_unchanged", template.equals(itemClass.getMethod("getItem").invoke(registeredItem)));
            result.put("ok", true);
        } catch (Exception exception) {
            result.put("ok", false);
            Throwable cause = exception.getCause() == null ? exception : exception.getCause();
            result.put("error", cause.getClass().getName() + ": " + cause.getMessage());
        }
        getLogger().info(PREFIX + json(result));
        return true;
    }

    private Map<String, Object> registry(Object module) throws Exception {
        Map<String, Object> result = new TreeMap<>();
        List<Map<String, Object>> rules = new ArrayList<>();
        for (Object rule : (Iterable<?>) moduleClass.getMethod("getMobDrops").invoke(module)) {
            Map<String, Object> canonical = new TreeMap<>();
            Class<?> type = rule.getClass();
            Object entity = type.getMethod("getDropsFrom").invoke(rule);
            canonical.put("entity", entity == null ? null : ((Enum<?>) entity).name());
            canonical.put("all", type.getMethod("isAllMobs").invoke(rule));
            canonical.put("name", type.getMethod("getEntityName").invoke(rule));
            Object tag = type.getMethod("getEntityNbtTag").invoke(rule);
            canonical.put("tag", tag == null ? null : tag.toString());
            List<Map<String, Object>> drops = new ArrayList<>();
            for (Object drop : (Iterable<?>) type.getMethod("getDrops").invoke(rule)) {
                Class<?> dropType = drop.getClass();
                Map<String, Object> value = new TreeMap<>();
                value.put("id", dropType.getMethod("getSlimefunItem").invoke(drop));
                value.put("chance", dropType.getMethod("getChance").invoke(drop));
                value.put("amount", dropType.getMethod("getAmount").invoke(drop));
                drops.add(value);
            }
            drops.sort(Comparator.comparing(MobDropsNativeProbe::json));
            canonical.put("drops", drops);
            rules.add(canonical);
        }
        rules.sort(Comparator.comparing(MobDropsNativeProbe::json));
        result.put("rule_count", rules.size());
        result.put("rules_sha256", HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256")
            .digest(json(rules).getBytes(StandardCharsets.UTF_8))));
        int listeners = 0;
        for (var listener : HandlerList.getRegisteredListeners(host)) {
            if (listener.getListener() == module
                || listener.getListener().getClass().getName().equals("dev.walshy.sfmobdrops.Guis")) listeners++;
        }
        result.put("listeners", listeners);
        Command primary = getServer().getCommandMap().getCommand("mobdrops");
        boolean owned = primary instanceof PluginIdentifiableCommand identifiable && identifiable.getPlugin() == host;
        int labels = 0;
        for (String alias : List.of("mobdrops", "sfmobdrops", "mobdrop", "sfmd")) {
            if (owned && getServer().getCommandMap().getCommand(alias) == primary
                && getServer().getCommandMap().getCommand("sfmobdrops:" + alias) == primary) labels++;
        }
        result.put("command_labels", labels);
        result.put("bound", runtimeClass.getMethod("isBundled", String.class).invoke(null, "mobdrops"));
        result.put("guide_visible", runtimeClass.getMethod("guideVisibleFlag", String.class).invoke(null, "mobdrops"));
        result.put("player_crafting", runtimeClass.getMethod("craftingFlag", String.class).invoke(null, "mobdrops"));
        result.put("diagnostics", moduleClass.getMethod("diagnostics").invoke(module));
        return result;
    }

    private Map<String, Object> kill(World world, String name, EntityType type, String customName, boolean tagged)
        throws Exception {
        Location at = world.getSpawnLocation().add(0.5, 2, 0.5);
        world.getChunkAt(at).load();
        LivingEntity entity = (LivingEntity) world.spawnEntity(at, type);
        Observation observation = new Observation(name, entity.getUniqueId());
        try {
            entity.setCustomName(customName);
            if (entity instanceof Mob mob) mob.setAware(false);
            entity.setCanPickupItems(false);
            if (tagged) entity.getPersistentDataContainer().set(TAG, PersistentDataType.BYTE, (byte) 1);
            pending.put(entity.getUniqueId(), observation);
            entity.setHealth(0.0D); // Actual server death pipeline; no synthetic event dispatch.
            if (observation.failure != null) throw new IllegalStateException(observation.failure);
            Map<String, Object> result = new TreeMap<>();
            result.put("case", name);
            result.put("entity_uuid", observation.uuid.toString());
            result.put("death_events", observation.events);
            result.put("slimefun_drops", observation.items);
            return result;
        } finally {
            pending.remove(entity.getUniqueId());
            entity.remove();
        }
    }

    @EventHandler(priority = EventPriority.MONITOR)
    public void observe(EntityDeathEvent event) {
        Observation observation = pending.get(event.getEntity().getUniqueId());
        if (observation == null) return;
        observation.events++;
        try {
            for (ItemStack stack : event.getDrops()) {
                Object item = lookupItem.invoke(null, stack);
                if (item != null) {
                    String id = (String) itemClass.getMethod("getId").invoke(item);
                    observation.items.merge(id, stack.getAmount(), Integer::sum);
                }
            }
        } catch (Exception exception) {
            observation.failure = exception.toString();
        }
        // Never alter or synthesize the event's drops; observe the actual runtime.
    }

    @Override
    public void onDisable() {
        HandlerList.unregisterAll((Listener) this);
        pending.clear();
    }

    private static final class Observation {
        final String name;
        final UUID uuid;
        final Map<String, Integer> items = new TreeMap<>();
        int events;
        String failure;
        Observation(String name, UUID uuid) { this.name = name; this.uuid = uuid; }
    }

    private static String json(Object value) {
        if (value == null) return "null";
        if (value instanceof Number || value instanceof Boolean) return value.toString();
        if (value instanceof Map<?, ?> map) {
            List<String> fields = new ArrayList<>();
            for (var entry : map.entrySet()) fields.add(json(entry.getKey().toString()) + ":" + json(entry.getValue()));
            return "{" + String.join(",", fields) + "}";
        }
        if (value instanceof Iterable<?> items) {
            List<String> values = new ArrayList<>();
            for (Object item : items) values.add(json(item));
            return "[" + String.join(",", values) + "]";
        }
        StringBuilder out = new StringBuilder("\"");
        for (char c : value.toString().toCharArray()) {
            if (c == '\\' || c == '"') out.append('\\').append(c);
            else if (c < 32) out.append(String.format("\\u%04x", (int) c));
            else out.append(c);
        }
        return out.append('"').toString();
    }
}
