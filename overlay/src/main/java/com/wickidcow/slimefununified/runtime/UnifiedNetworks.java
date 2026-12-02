package com.wickidcow.slimefununified.runtime;

import io.github.thebusybiscuit.slimefun4.api.SlimefunAddon;
import io.github.thebusybiscuit.slimefun4.implementation.Slimefun;
import java.lang.reflect.InvocationTargetException;
import java.util.logging.Level;

/** A real child-source implementation, loaded after the shared core and embedded IE2. */
public final class UnifiedNetworks {
    private static AutoCloseable module;
    private static Slimefun host;
    private UnifiedNetworks() {}

    public static synchronized void start(Slimefun plugin, SlimefunAddon ie2) {
        if (host != null) throw new IllegalStateException("Networks bootstrap already attempted");
        host = plugin;
        try {
            Class<?> type = Class.forName("io.github.sefiraat.networks.Networks", true, plugin.getClass().getClassLoader());
            Object result = type.getMethod("createModule", Slimefun.class, SlimefunAddon.class).invoke(null, plugin, ie2);
            if (!(result instanceof SlimefunAddon addon) || !(result instanceof AutoCloseable closeable)) {
                throw new IllegalStateException("Networks runtime does not implement its shared-host contracts");
            }
            // Publish before enable can start SQL. A partial-start drain failure
            // must still prevent core/IE2 teardown during host disable.
            module = closeable;
            type.getMethod("enableModule").invoke(result);
            UnifiedRuntime.registerBundledAddon("networks", addon);
        } catch (ReflectiveOperationException | LinkageError exception) {
            Throwable cause = exception instanceof InvocationTargetException invocation ? invocation.getCause() : exception;
            throw new IllegalStateException("Networks shared-host startup failed", cause);
        }
    }

    /** Retain core storage context if a Networks SQL worker could still be using it. */
    public static synchronized boolean stop() {
        try {
            if (module != null) module.close();
            module = null;
            return true;
        } catch (Exception | LinkageError failure) {
            host.getLogger().log(Level.SEVERE,
                "Networks shutdown failed; core/IE2 storage teardown is withheld to preserve worker context.", failure);
            return false;
        }
    }
}
