    // Unified: callback cancellation and native-handle release are separate states.
    // Keep an unsuccessful native release owned so cancel()/cancelAll() can retry.
    private final class TrackedTask implements TaskHandle {

        private final boolean repeating;
        private final AtomicBoolean cancelled = new AtomicBoolean();
        private final Object cancellationMonitor = new Object();
        private Runnable cancellation;
        private boolean submissionPending = true;
        private boolean cancellingNative;
        private boolean nativeReleased;

        private TrackedTask(boolean repeating) {
            this.repeating = repeating;
        }

        private void attach(ScheduledTask scheduledTask) {
            attach(scheduledTask, null);
        }

        private void attach(ScheduledTask scheduledTask, Runnable retired) {
            if (scheduledTask == null) {
                // An already-retired entity rejects scheduling without invoking either native callback.
                retire(retired);
                return;
            }

            attachCancellation(scheduledTask::cancel);
        }

        private void attach(BukkitTask bukkitTask) {
            attachCancellation(bukkitTask::cancel);
        }

        private void attachCancellation(Runnable cancellationAction) {
            synchronized (cancellationMonitor) {
                cancellation = cancellationAction;
            }
            if (cancelled.get()) {
                cancel();
            }
        }

        private void finishSubmission() {
            synchronized (cancellationMonitor) {
                submissionPending = false;
                if (cancelled.get() && cancellation == null) {
                    // Rejected/quiesced submission returned no native handle to release.
                    tasks.remove(this);
                }
            }
        }

        private void retire() {
            retire(null);
        }

        private void retire(Runnable retiredCallback) {
            boolean firstRetirement = cancelled.compareAndSet(false, true);
            synchronized (cancellationMonitor) {
                // Native entity retirement definitively ends the task's ownership.
                nativeReleased = true;
                tasks.remove(this);
            }

            if (firstRetirement && retiredCallback != null) {
                try {
                    retiredCallback.run();
                } catch (RuntimeException | LinkageError ex) {
                    plugin.getLogger().log(Level.WARNING, "A scheduler retirement callback failed.", ex);
                }
            }
        }

        private void execute(Runnable runnable) {
            if (cancelled.get()) {
                return;
            }

            try {
                runnable.run();
            } finally {
                if (!repeating) {
                    synchronized (cancellationMonitor) {
                        // An in-flight callback finishing must not discard a failed release.
                        if (!cancelled.get() || nativeReleased) {
                            tasks.remove(this);
                        }
                    }
                }
            }
        }

        @Override
        public void cancel() {
            // This guard closes immediately, even while a previous native attempt is failing.
            cancelled.set(true);
            Runnable action;
            synchronized (cancellationMonitor) {
                if (nativeReleased || cancellingNative) {
                    return;
                }
                action = cancellation;
                if (action == null) {
                    if (!submissionPending) {
                        tasks.remove(this);
                    }
                    return;
                }
                cancellingNative = true;
                tasks.add(this);
            }

            // Native code runs outside our monitor. Reentrant/concurrent cancellation
            // observes the in-progress attempt instead of invoking the native action twice.
            try {
                action.run();
                synchronized (cancellationMonitor) {
                    nativeReleased = true;
                    tasks.remove(this);
                }
            } finally {
                synchronized (cancellationMonitor) {
                    cancellingNative = false;
                }
            }
        }

        @Override
        public boolean isCancelled() {
            return cancelled.get();
        }
    }
