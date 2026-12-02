package io.github.sefiraat.networks.unified;

import com.wickidcow.slimefununified.runtime.UnifiedRuntime;
import io.github.sefiraat.networks.Networks;
import io.github.thebusybiscuit.slimefun4.api.items.SlimefunItem;
import io.github.thebusybiscuit.slimefun4.implementation.Slimefun;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;
import java.util.List;
import org.bukkit.Bukkit;

/** Read-only addon-identity and loaded-world census; no chunk loading or item repair. */
public final class NetworksDiagnostics {
    private NetworksDiagnostics() {}

    public static String status() {
        Networks addon = Networks.getInstance();
        var registry = Slimefun.getRegistry();
        var owned = registry.getAllSlimefunItems().stream().filter(item -> item.getAddon() == addon).toList();
        var ids = owned.stream().map(SlimefunItem::getId).sorted().toList();
        long enabled = registry.getEnabledSlimefunItems().stream().filter(item -> item.getAddon() == addon).count();
        long mismatches = owned.stream().filter(item -> SlimefunItem.getById(item.getId()) != item).count();
        var sentinels = List.of("NTW_CONTROLLER", "NTW_MONITOR", "NTW_QUANTUM_STORAGE_1", "NTW_EXPANSION_CARGO_STORAGE_UNIT_1");
        long present = sentinels.stream().map(SlimefunItem::getById).filter(item -> item != null && item.getAddon() == addon).count();
        var worlds = Bukkit.getWorlds().stream().map(world -> world.getKey() + "=" + world.getUID()).sorted().toList();
        return "Unified Networks registry: registered=" + owned.size() + "; enabled=" + enabled
            + "; duplicate-ids=" + (ids.size() - ids.stream().distinct().count())
            + "; identity-mismatches=" + mismatches + "; sentinels=" + present + "/" + sentinels.size()
            + "; closed=" + (addon == null || addon.isClosed())
            + "; bound=" + UnifiedRuntime.isBundled("networks")
            + "; guide-visible=" + UnifiedRuntime.guideVisibleFlag("networks")
            + "; player-crafting=" + UnifiedRuntime.craftingFlag("networks")
            + "; ids-sha256=" + digest(ids) + "; world-count=" + worlds.size() + "; world-ids-sha256=" + digest(worlds);
    }

    private static String digest(List<String> values) {
        try {
            return HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256")
                .digest(String.join("\n", values).getBytes(StandardCharsets.UTF_8)));
        } catch (NoSuchAlgorithmException impossible) { throw new IllegalStateException(impossible); }
    }
}
