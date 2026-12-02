package io.github.sefiraat.networks.unified;

import io.github.sefiraat.networks.Networks;
import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.atomic.AtomicReference;
import java.util.function.Consumer;
import org.bukkit.Bukkit;
import org.bukkit.scheduler.BukkitRunnable;
import org.bukkit.scheduler.BukkitTask;

/** Owns only Networks tasks. Paper's host handle never becomes module identity. */
public final class NetworksScheduler implements AutoCloseable {
    private final Networks addon;
    private final Set<BukkitTask> tasks = ConcurrentHashMap.newKeySet();
    private volatile boolean closed;

    public NetworksScheduler(Networks addon) { this.addon = addon; }

    private void check(Networks owner) {
        if (owner != addon || closed) throw new IllegalStateException("Networks scheduler is closed or owner differs");
        pruneFinished();
    }

    private synchronized void pruneFinished() {
        var scheduler = Bukkit.getScheduler();
        tasks.removeIf(task -> task.isCancelled()
            || (!scheduler.isQueued(task.getTaskId()) && !scheduler.isCurrentlyRunning(task.getTaskId())));
    }

    private synchronized BukkitTask published(AtomicReference<BukkitTask> handle) {
        // Scheduling holds this same lock until the actual task handle is published.
        return java.util.Objects.requireNonNull(handle.get(), "Unpublished Networks task");
    }

    private synchronized BukkitTask track(BukkitTask task) {
        if (closed) task.cancel();
        else tasks.add(task);
        return task;
    }

    public BukkitTask runTask(Networks owner, Runnable work) { return runTaskLater(owner, work, 0L); }

    public synchronized BukkitTask runTask(Networks owner, Consumer<BukkitTask> work) {
        check(owner);
        AtomicReference<BukkitTask> handle = new AtomicReference<>();
        BukkitTask task = Bukkit.getScheduler().runTask(addon.getJavaPlugin(), () -> {
            BukkitTask current = published(handle);
            try { if (!closed) work.accept(current); }
            finally { tasks.remove(current); }
        });
        handle.set(task);
        return track(task);
    }

    public synchronized BukkitTask runTaskLater(Networks owner, Runnable work, long delay) {
        check(owner);
        AtomicReference<BukkitTask> handle = new AtomicReference<>();
        BukkitTask task = Bukkit.getScheduler().runTaskLater(addon.getJavaPlugin(), () -> {
            BukkitTask current = published(handle);
            try { if (!closed) work.run(); }
            finally { tasks.remove(current); }
        }, delay);
        handle.set(task);
        return track(task);
    }

    /** SQL/chat callbacks may race shutdown; discard only their UI dispatch after close. */
    public synchronized void runIfOpen(Runnable work) {
        if (!closed) runTaskLater(addon, work, 0L);
    }

    public synchronized BukkitTask runTaskTimer(Networks owner, Runnable work, long delay, long period) {
        check(owner);
        return track(Bukkit.getScheduler().runTaskTimer(addon.getJavaPlugin(), () -> {
            pruneFinished();
            if (!closed) work.run();
        }, delay, period));
    }

    // BukkitRunnable.cancel() requires its own scheduler registration and task ID.
    public synchronized BukkitTask runTask(Networks owner, BukkitRunnable work) {
        check(owner);
        return track(work.runTask(addon.getJavaPlugin()));
    }

    public synchronized BukkitTask runTaskTimer(Networks owner, BukkitRunnable work, long delay, long period) {
        check(owner);
        return track(work.runTaskTimer(addon.getJavaPlugin(), delay, period));
    }

    @Override
    public synchronized void close() {
        closed = true;
        tasks.forEach(BukkitTask::cancel);
        tasks.clear();
    }
}
