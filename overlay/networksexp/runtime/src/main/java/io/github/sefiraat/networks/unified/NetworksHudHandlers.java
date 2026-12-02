package io.github.sefiraat.networks.unified;

import io.github.schntgaispock.slimehud.waila.HudController;
import io.github.schntgaispock.slimehud.waila.HudRequest;
import java.lang.reflect.Field;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.function.Function;

/** Scoped removal for the pinned SlimeHUD API, which exposes registration but no removal. */
public final class NetworksHudHandlers {
    private static final List<Registration> owned = new ArrayList<>();
    private NetworksHudHandlers() {}

    private static final class Handler implements Function<HudRequest, String> {
        private volatile Function<HudRequest, String> delegate;
        Handler(Function<HudRequest, String> delegate) { this.delegate = delegate; }
        @Override public String apply(HudRequest request) {
            Function<HudRequest, String> current = delegate;
            return current == null ? "" : current.apply(request);
        }
    }
    private record Registration(Map<Class<?>, Function<HudRequest, String>> map, Class<?> type,
                                Handler installed, Function<HudRequest, String> previous, boolean present) {}

    @SuppressWarnings("unchecked")
    public static void register(HudController controller, Class<?> type, Function<HudRequest, String> function) {
        try {
            Field field = HudController.class.getDeclaredField("customHandlers");
            if (!Map.class.isAssignableFrom(field.getType()) || !field.trySetAccessible()) {
                throw new IllegalStateException("SlimeHUD custom-handler API changed");
            }
            Map<Class<?>, Function<HudRequest, String>> map = (Map<Class<?>, Function<HudRequest, String>>) field.get(controller);
            Handler handler = new Handler(function);
            Registration registration = new Registration(map, type, handler, map.get(type), map.containsKey(type));
            controller.registerCustomHandler(type, handler);
            if (map.get(type) != handler) throw new IllegalStateException("SlimeHUD did not retain the registered handler");
            owned.add(registration);
        } catch (ReflectiveOperationException exception) {
            throw new IllegalStateException("Cannot own Networks SlimeHUD callbacks with this provider API", exception);
        }
    }

    public static void close() {
        for (Registration entry : owned) {
            entry.installed.delegate = null;
            if (entry.map.get(entry.type) == entry.installed) {
                if (entry.present) entry.map.put(entry.type, entry.previous);
                else entry.map.remove(entry.type);
            }
        }
        owned.clear();
    }
}
