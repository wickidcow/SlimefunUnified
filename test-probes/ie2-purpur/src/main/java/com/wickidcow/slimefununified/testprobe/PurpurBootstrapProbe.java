package com.wickidcow.slimefununified.testprobe;

import java.util.Comparator;
import java.util.Objects;
import org.bukkit.World;
import org.bukkit.command.Command;
import org.bukkit.command.CommandSender;
import org.bukkit.command.ConsoleCommandSender;
import org.bukkit.plugin.java.JavaPlugin;

/** Read-only test observer. Never packaged into SlimefunUnified.jar. */
public final class PurpurBootstrapProbe extends JavaPlugin {
    @Override
    public void onEnable() {
        Objects.requireNonNull(getCommand("unifiedpurpurprobe")).setExecutor(this);
    }

    @Override
    public boolean onCommand(CommandSender sender, Command command, String label, String[] args) {
        if (!(sender instanceof ConsoleCommandSender) || args.length != 1
                || !args[0].matches("[a-f0-9]{32}")) {
            return false;
        }
        StringBuilder result = new StringBuilder("{\"schema\":1,\"nonce\":")
                .append(quote(args[0]))
                .append(",\"server_name\":").append(quote(getServer().getName()))
                .append(",\"minecraft_version\":").append(quote(getServer().getMinecraftVersion()))
                .append(",\"server_version\":").append(quote(getServer().getVersion()))
                .append(",\"bukkit_version\":").append(quote(getServer().getBukkitVersion()))
                .append(",\"worlds\":[");
        boolean first = true;
        for (World world : getServer().getWorlds().stream().sorted(Comparator.comparing(World::getName)).toList()) {
            if (!first) result.append(',');
            first = false;
            result.append("{\"name\":").append(quote(world.getName()))
                    .append(",\"uuid\":").append(quote(world.getUID().toString()))
                    .append(",\"environment\":").append(quote(world.getEnvironment().name()))
                    .append(",\"folder\":").append(quote(world.getWorldFolder().getAbsolutePath()))
                    .append('}');
        }
        result.append("]}");
        getLogger().info("UNIFIED_PURPUR_BOOTSTRAP " + result);
        return true;
    }

    private static String quote(String value) {
        StringBuilder out = new StringBuilder("\"");
        for (char character : value.toCharArray()) {
            if (character == '\\' || character == '"') out.append('\\');
            if (character < 32) out.append(String.format("\\u%04x", (int) character));
            else out.append(character);
        }
        return out.append('"').toString();
    }
}
