package com.wickidcow.slimefununified.runtime;

import io.github.thebusybiscuit.slimefun4.api.SlimefunAddon;
import io.github.thebusybiscuit.slimefun4.implementation.Slimefun;
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;

/** Activates the actual source-compiled MobDrops facade after the shared item registry. */
public final class UnifiedMobDrops {
    private static Slimefun host;
    private static AutoCloseable module;
    private static Method stopHook;

    private UnifiedMobDrops() {}

    public static synchronized void start(Slimefun plugin) {
        if (host != null) throw new IllegalStateException("MobDrops bootstrap already attempted");
        host = plugin;
        try {
            Class<?> type = Class.forName("dev.walshy.sfmobdrops.SfMobDrops", true,
                plugin.getClass().getClassLoader());
            if (type.getClassLoader() != plugin.getClass().getClassLoader()) {
                throw new IllegalStateException("MobDrops must come from the shared plugin artifact");
            }
            // Publish cleanup before enable can register listeners or commands.
            // The source facade also closes partial startup failures itself.
            stopHook = type.getMethod("stop");
            type.getMethod("start", Slimefun.class).invoke(null, plugin);
            Object result = type.getMethod("getInstance").invoke(null);
            if (!(result instanceof SlimefunAddon addon) || !(result instanceof AutoCloseable closeable)) {
                throw new IllegalStateException("MobDrops shared-host contracts are absent");
            }
            module = closeable;
            if (addon.getJavaPlugin() != plugin || !"SFMobDrops".equals(addon.getName())
                || !"1.0.4".equals(addon.getPluginVersion()) || !UnifiedRuntime.isBundled("mobdrops")) {
                throw new IllegalStateException("MobDrops historical identity or runtime binding differs");
            }
        } catch (ReflectiveOperationException | RuntimeException | LinkageError failure) {
            Throwable cause = failure instanceof InvocationTargetException invocation ? invocation.getCause() : failure;
            try {
                stop();
            } catch (RuntimeException cleanupFailure) {
                cause.addSuppressed(cleanupFailure);
            }
            throw new IllegalStateException("MobDrops shared-host startup failed", cause);
        }
    }

    /** Close only this exact facade; it retains ownership of its command/listener handles. */
    public static synchronized void stop() {
        try {
            if (module != null) module.close();
            else if (stopHook != null) stopHook.invoke(null);
            module = null;
            stopHook = null;
        } catch (Exception | LinkageError failure) {
            Throwable cause = failure instanceof InvocationTargetException invocation ? invocation.getCause() : failure;
            throw new IllegalStateException("MobDrops scoped shutdown failed", cause);
        }
    }
}
