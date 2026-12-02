package dev.walshy.sfmobdrops;

import com.wickidcow.slimefununified.mobdrops.DropSnapshotStore;
import dev.walshy.sfmobdrops.drops.Drop;
import dev.walshy.sfmobdrops.drops.MobDrop;
import java.io.ByteArrayInputStream;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.AbstractMap;
import java.util.Collections;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.logging.Logger;
import org.bukkit.command.Command;
import org.bukkit.command.CommandSender;
import org.bukkit.configuration.file.YamlConfiguration;
import org.bukkit.entity.EntityType;

/** Real pinned/adapted parser checks against Paper 26.3, without an older mock server. */
public final class MobDropsConfigSelfTest {
    private static final Logger LOGGER = Logger.getLogger("MobDropsConfigSelfTest");

    private static Set<MobDrop> parse(String yaml) throws Exception {
        YamlConfiguration configuration = new YamlConfiguration();
        configuration.loadFromString(yaml);
        return new Config(configuration, LOGGER).loadConfig();
    }

    private static void require(boolean condition, String message) {
        if (!condition) throw new AssertionError(message);
    }

    private static final String MODERN = """
        drops:
          - entity: ALL
            name: '&aHistorical Name'
            nbtTag: 'plugin_name:awesome_mob'
            drops:
              - slimefunItem: BLANK_RUNE
                chance: 100
                amount: 2
              - slimefunItem: MAGIC_LUMP_1
                chance: 0.5
              - slimefunItem: BLANK_RUNE
                chance: 100
                amount: 2
        """;

    public static void main(String[] args) throws Exception {
        commandCleanup();
        Set<MobDrop> modern = parse(MODERN);
        require(modern.size() == 1, "Current drop schema lost its rule");
        MobDrop first = modern.iterator().next();
        require(first.isAllMobs(), "ALL entity matching changed");
        require("\u00a7aHistorical Name".equals(first.getEntityName()), "Legacy color/name identity changed");
        require("plugin_name:awesome_mob".equals(first.getEntityNbtTag().toString()), "PDC namespace changed");
        require(first.getDrops().size() == 2, "Identical drop values must deduplicate");
        List<Drop> values = List.copyOf(first.getDrops());
        require(values.get(0).getSlimefunItem().equals("BLANK_RUNE") && values.get(0).getAmount() == 2
            && values.get(0).getChance() == 100.0D, "Original ID/chance/amount changed");
        require(values.get(1).getAmount() == 1 && values.get(1).getChance() == 0.5D, "Default amount changed");
        try {
            first.getDrops().clear();
            throw new AssertionError("Nested rule values must be immutable");
        } catch (UnsupportedOperationException expected) { }

        MobDrop legacy = parse("""
            drops:
              - entity: ZOMBIE
                slimefunItem: MAGICAL_ZOMBIE_PILLS
                chance: 4.20
                amount: 3
            """).iterator().next();
        require(legacy.getDropsFrom() == EntityType.ZOMBIE && !legacy.isAllMobs(), "Legacy entity matching changed");
        require(legacy.getDrops().iterator().next().getAmount() == 3, "Legacy drop amount changed");

        Path historical = Files.createTempFile("mobdrops-historical-", ".yml");
        try {
            String oldConfig = "settings:\n  autoUpdate: false\n";
            Files.writeString(historical, oldConfig);
            YamlConfiguration fallback = SfMobDrops.readConfiguration(historical,
                new ByteArrayInputStream(MODERN.getBytes(StandardCharsets.UTF_8)));
            require(new Config(fallback, LOGGER).loadConfig().equals(modern),
                "An omitted drops section must retain JavaPlugin's pinned default fallback");
            require(!fallback.getBoolean("settings.autoUpdate"), "Historical operator setting changed");
            require(Files.readString(historical).equals(oldConfig), "Loading defaults rewrote the historical file");
            Files.writeString(historical, "drops: []\n");
            YamlConfiguration empty = SfMobDrops.readConfiguration(historical,
                new ByteArrayInputStream(MODERN.getBytes(StandardCharsets.UTF_8)));
            require(new Config(empty, LOGGER).loadConfig().isEmpty(), "Explicit empty drops must override defaults");
            Files.writeString(historical, "drops: wrong-type\n");
            try {
                SfMobDrops.readConfiguration(historical,
                    new ByteArrayInputStream(MODERN.getBytes(StandardCharsets.UTF_8)));
                throw new AssertionError("Invalid explicit drops must not silently fall back to defaults");
            } catch (IllegalArgumentException expected) { }
        } finally {
            Files.deleteIfExists(historical);
        }

        DropSnapshotStore<MobDrop> store = new DropSnapshotStore<>();
        store.publish(List.copyOf(modern));
        List<MobDrop> captured = store.snapshot();
        for (String invalid : List.of(
            MODERN + "  - entity: INVALID_ENTITY\n    drops: []\n",
            MODERN.replace("chance: 100", "chance: .nan"),
            MODERN.replace("chance: 100", "chance: .inf"),
            MODERN.replace("amount: 2", "amount: 65"),
            MODERN.replace("slimefunItem: BLANK_RUNE", "slimefunItem: ''"),
            "drops: [broken")) {
            boolean rejected = false;
            try {
                store.publish(List.copyOf(parse(invalid)));
            } catch (Exception expected) {
                rejected = true;
            }
            require(rejected, "Invalid candidate was silently accepted");
            require(store.snapshot() == captured, "Failed reload replaced the complete prior snapshot");
        }
        store.publish(List.copyOf(parse("drops: []\n")));
        require(store.snapshot().isEmpty(), "An explicit empty valid configuration must clear rules");
        require(captured.size() == 1 && captured.get(0).getDrops().size() == 2,
            "Published reload mutated a snapshot already captured by an event");
        store.publish(List.copyOf(modern));
        List<MobDrop> beforeClose = store.snapshot();
        store.clear();
        require(store.snapshot().isEmpty() && beforeClose.size() == 1, "Shutdown mutated an in-flight snapshot");
        System.out.println("MobDrops real parser/snapshot/command cleanup tests passed; no server or gameplay validation claimed.");
    }

    private static void commandCleanup() {
        Command owned = new TestCommand("mobdrops");
        Command sibling = new TestCommand("slimefun");
        Map<String, Command> backing = new LinkedHashMap<>();
        for (String label : List.of("mobdrops", "sfmobdrops", "mobdrop", "sfmd")) {
            backing.put(label, owned);
            backing.put("sfmobdrops:" + label, owned);
        }
        backing.put("slimefun", sibling);
        backing.put("other:mobdrops", sibling);
        Map<String, Command> forwarding = new AbstractMap<>() {
            @Override
            public Set<Entry<String, Command>> entrySet() {
                return Collections.unmodifiableMap(backing).entrySet();
            }

            @Override
            public Command remove(Object key) {
                return backing.remove(key);
            }
        };
        try {
            forwarding.entrySet().removeIf(entry -> entry.getValue() == owned);
            throw new AssertionError("Fixture must reject the observed Paper iterator removal");
        } catch (UnsupportedOperationException expected) { }
        SfMobDrops.removeOwnedCommandLabels(forwarding, owned);
        require(backing.equals(Map.of("slimefun", sibling, "other:mobdrops", sibling)),
            "Command cleanup lost a sibling or retained an owned alias");
        SfMobDrops.removeOwnedCommandLabels(forwarding, owned);
        require(backing.size() == 2, "Repeated command cleanup must preserve siblings");
    }

    private static final class TestCommand extends Command {
        private TestCommand(String name) {
            super(name);
        }

        @Override
        public boolean execute(CommandSender sender, String label, String[] args) {
            return true;
        }
    }
}
