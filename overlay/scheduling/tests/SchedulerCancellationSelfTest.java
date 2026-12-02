package com.wickidcow.slimefununified.scheduling;

// GPL-3.0. Unified scheduler ownership regressions against the actual compiled core.
// Proxy fixture pattern follows pinned Slimefun-Legacy scheduling tests (f04d8077).
// These are actual JVM/API tests, not native Paper/Folia execution or gameplay proof.
import com.google.gson.Gson;
import com.google.gson.GsonBuilder;
import io.github.thebusybiscuit.slimefun4.api.platform.PlatformCompatibilityService;
import io.github.thebusybiscuit.slimefun4.core.services.scheduling.TaskHandle;
import io.github.thebusybiscuit.slimefun4.implementation.scheduling.PaperScheduler;
import io.papermc.paper.threadedregions.scheduler.EntityScheduler;
import io.papermc.paper.threadedregions.scheduler.ScheduledTask;
import java.io.InputStream;
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.lang.reflect.Proxy;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.time.Duration;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.HexFormat;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.TreeSet;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.AtomicReference;
import java.util.function.Consumer;
import java.util.logging.Logger;
import org.bukkit.entity.Entity;
import org.bukkit.plugin.Plugin;
import org.bukkit.scheduler.BukkitTask;

public final class SchedulerCancellationSelfTest {
    private static final String PAPER_API_NAME = "paper-api-26.3.build.273-stable.jar";
    private static final String PAPER_API_SHA256 = "11906d2b9252f426c55c95fde27f8b799dd603104e36eca4b2f2162673d9a227";
    private static final List<String> failed = new ArrayList<>();
    private static final Map<String, Object> results = new LinkedHashMap<>();
    private static final Duration DEADLINE = Duration.ofSeconds(5);

    public static void main(String[] args) throws Exception {
        require(args.length == 4, "report, source receipt, mode and exact staged core are required");
        require(Runtime.version().feature() == 25, "Tests require an actual Java25 JVM");
        boolean control = args[2].equals("original-control");
        require(control || args[2].equals("patched"), "Unknown test mode");
        Path report = Path.of(args[0]);
        Files.createDirectories(report.getParent());
        Files.deleteIfExists(report);
        Path core = Path.of(args[3]).toAbsolutePath().normalize();
        Path sourceReceiptPath = Path.of(args[1]);
        String sourceReceiptHash = digest(Files.readAllBytes(sourceReceiptPath));
        verifyCompiledInputs(core, sourceReceiptPath);
        Map<String, String> jars = new LinkedHashMap<>();
        for (String entry : System.getProperty("java.class.path").split(java.io.File.pathSeparator)) {
            Path file = Path.of(entry);
            if (Files.isRegularFile(file) && entry.endsWith(".jar")) {
                String name = file.getFileName().toString();
                require(jars.put(name, digest(Files.readAllBytes(file))) == null, "Duplicate classpath filename: " + name);
                require(!name.toLowerCase().contains("mockbukkit"), "Older MockBukkit graph must not enter these tests");
            }
        }
        require(jars.keySet().stream().filter(name -> name.startsWith("paper-api-")).toList().equals(List.of(PAPER_API_NAME)),
                "Tests must use only the reviewed real Paper26.3 API");
        require(PAPER_API_SHA256.equals(jars.get(PAPER_API_NAME)), "Reviewed Paper26.3 API checksum changed");

        for (Backend backend : Backend.values()) {
            String prefix = backend.name().toLowerCase() + "-";
            test(prefix + "native-failure-retry", () -> nativeFailureRetry(backend));
            test(prefix + "reentrant-cancel", () -> reentrantCancel(backend));
            test(prefix + "concurrent-cancel", () -> concurrentCancel(backend, false));
            test(prefix + "concurrent-failure-retry", () -> concurrentCancel(backend, true));
            test(prefix + "cancel-before-attach", () -> cancelBeforeAttach(backend, false));
            test(prefix + "attach-failure-preserved", () -> cancelBeforeAttach(backend, true));
            test(prefix + "bulk-failure-continuation", () -> bulkFailureContinuation(backend));
            test(prefix + "inflight-completion-keeps-failed-owner", () -> inflightCompletion(backend));
            test(prefix + "normal-completion-and-quiesce", () -> normalAndQuiesced(backend));
        }
        test("folia-retirement-exactly-once", SchedulerCancellationSelfTest::retirement);
        test("folia-submission-failure-identity", SchedulerCancellationSelfTest::submissionFailure);

        Set<String> expectedFailures = Set.of(
                "bukkit-native-failure-retry", "folia-native-failure-retry",
                "bukkit-concurrent-failure-retry", "folia-concurrent-failure-retry",
                "bukkit-attach-failure-preserved", "folia-attach-failure-preserved",
                "bukkit-bulk-failure-continuation", "folia-bulk-failure-continuation",
                "bukkit-inflight-completion-keeps-failed-owner", "folia-inflight-completion-keeps-failed-owner");
        boolean passed = failed.isEmpty();
        boolean expectedControl = control && failed.size() == expectedFailures.size()
                && Set.copyOf(failed).equals(expectedFailures);
        Map<String, String> loadedClasses = Map.of(
                "PaperScheduler", classDigest(PaperScheduler.class),
                "TrackedTask", classDigest(Class.forName(PaperScheduler.class.getName() + "$TrackedTask")),
                "TaskHandle", classDigest(TaskHandle.class),
                "test", classDigest(SchedulerCancellationSelfTest.class));
        List<String> publicMethods = Arrays.stream(PaperScheduler.class.getDeclaredMethods())
                .filter(method -> java.lang.reflect.Modifier.isPublic(method.getModifiers()))
                .map(Method::toGenericString).sorted().toList();
        if (!control) {
            Map<?, ?> original = new Gson().fromJson(
                    Files.readString(report.resolveSibling("original-control-tests.json")), Map.class);
            require("original-control".equals(original.get("mode"))
                    && "EXPECTED_ORIGINAL_FAILURES_OBSERVED".equals(original.get("status"))
                    && Boolean.FALSE.equals(original.get("passed"))
                    && Boolean.TRUE.equals(original.get("expected_original_failure_control_passed")),
                    "The original-class failure control did not pass");
            require(sourceReceiptHash.equals(original.get("source_receipt_sha256"))
                    && jars.equals(original.get("classpath_jars")), "Original control used different source/dependencies");
            require(publicMethods.equals(original.get("public_methods")), "Scheduler public API changed");
            Map<?, ?> originalClasses = (Map<?, ?>) original.get("loaded_class_sha256");
            require(loadedClasses.get("test").equals(originalClasses.get("test"))
                    && loadedClasses.get("TaskHandle").equals(originalClasses.get("TaskHandle")),
                    "Original control used a different test or public TaskHandle interface");
            require(!loadedClasses.get("PaperScheduler").equals(originalClasses.get("PaperScheduler"))
                    && !loadedClasses.get("TrackedTask").equals(originalClasses.get("TrackedTask")),
                    "Original and patched scheduler classes were not distinct");
        }
        Map<String, Object> receipt = new LinkedHashMap<>();
        receipt.put("schema", 1);
        receipt.put("mode", args[2]);
        receipt.put("status", control ? (expectedControl ? "EXPECTED_ORIGINAL_FAILURES_OBSERVED" : "CONTROL_FAILED")
                : (passed ? "SCHEDULER_JVM_TESTS_PASSED" : "FAILED"));
        receipt.put("passed", passed);
        receipt.put("expected_original_failure_control_passed", expectedControl);
        receipt.put("expected_original_failures", expectedFailures.stream().sorted().toList());
        receipt.put("same_inputs_and_public_api_control_verified", !control);
        receipt.put("post_compile_source_inputs_verified", true);
        receipt.put("runtime_qualified", false);
        receipt.put("native_execution", "NOT_RUN");
        receipt.put("java_version", System.getProperty("java.version"));
        receipt.put("test_count", results.size());
        receipt.put("failures", failed);
        receipt.put("tests", results);
        receipt.put("source_receipt_sha256", sourceReceiptHash);
        receipt.put("classpath_jars", jars);
        receipt.put("loaded_class_sha256", loadedClasses);
        receipt.put("public_methods", publicMethods);
        Files.writeString(report, new GsonBuilder().setPrettyPrinting().create().toJson(receipt) + "\n", StandardCharsets.UTF_8);
        System.out.println("Scheduler tests: " + receipt.get("status") + "; cases=" + results.size() + "; failed=" + failed.size());
        if (control ? !expectedControl : !passed) throw new AssertionError("Scheduler test gate failed; original receipt: " + report);
    }

    private static void nativeFailureRetry(Backend backend) {
        Fixture fixture = new Fixture(backend);
        Native nativeTask = new Native();
        RuntimeException first = new IllegalStateException("controlled native cancellation failure");
        nativeTask.cancel = () -> { if (nativeTask.attempts.get() == 1) throw first; };
        AtomicInteger work = new AtomicInteger();
        TaskHandle handle = fixture.submit(nativeTask, true, work::incrementAndGet);
        same(first, expectFailure(handle::cancel));
        require(handle.isCancelled(), "Callback cancellation must be immediate");
        nativeTask.callback.run();
        require(work.get() == 0, "Failed native release must not reopen callbacks");
        require(fixture.scheduler.getActiveTaskCount() == 1, "Failed native owner was discarded");
        handle.cancel();
        handle.cancel();
        require(nativeTask.attempts.get() == 2, "Native cleanup was not retried exactly once");
        require(fixture.scheduler.getActiveTaskCount() == 0, "Successful retry did not release ownership");
    }

    private static void reentrantCancel(Backend backend) {
        Fixture fixture = new Fixture(backend);
        Native nativeTask = new Native();
        AtomicReference<TaskHandle> handle = new AtomicReference<>();
        nativeTask.cancel = () -> { handle.get().cancel(); fixture.scheduler.cancelAll(); };
        handle.set(fixture.submit(nativeTask, true, () -> { throw new AssertionError("closed callback"); }));
        handle.get().cancel();
        handle.get().cancel();
        require(nativeTask.attempts.get() == 1, "Reentrant cancellation repeated the native action");
        require(fixture.scheduler.getActiveTaskCount() == 0, "Reentrant cancellation leaked ownership");
    }

    private static void concurrentCancel(Backend backend, boolean failFirst) throws Exception {
        Fixture fixture = new Fixture(backend);
        Native nativeTask = new Native();
        CountDownLatch entered = new CountDownLatch(1);
        CountDownLatch release = new CountDownLatch(1);
        RuntimeException failure = new IllegalStateException("controlled concurrent cancellation failure");
        nativeTask.cancel = () -> {
            if (nativeTask.attempts.get() == 1) {
                entered.countDown();
                await(release);
                if (failFirst) throw failure;
            }
        };
        TaskHandle handle = fixture.submit(nativeTask, true, () -> { throw new AssertionError("closed callback"); });
        AtomicReference<Throwable> firstFailure = new AtomicReference<>();
        Thread first = new Thread(() -> { try { handle.cancel(); } catch (Throwable error) { firstFailure.set(error); } }, "scheduler-cancel-owner");
        first.start();
        try {
            await(entered);
            handle.cancel();
            fixture.scheduler.cancelAll();
            nativeTask.callback.run();
            require(nativeTask.attempts.get() == 1, "Concurrent cancellation repeated an in-progress native action");
        } finally {
            release.countDown();
            join(first);
        }
        if (failFirst) {
            same(failure, firstFailure.get());
            require(fixture.scheduler.getActiveTaskCount() == 1, "Concurrent failed owner was discarded");
            fixture.scheduler.cancelAll();
            require(nativeTask.attempts.get() == 2, "Concurrent failed owner cannot be retried");
        } else {
            require(firstFailure.get() == null, "Unexpected successful-cancel failure");
        }
        handle.cancel();
        require(fixture.scheduler.getActiveTaskCount() == 0, "Concurrent cleanup did not drain ownership");
    }

    private static void cancelBeforeAttach(Backend backend, boolean fail) {
        Fixture fixture = new Fixture(backend);
        Native nativeTask = new Native();
        RuntimeException original = new IllegalStateException("late native attachment cancellation");
        Error cleanup = new LinkageError("secondary cleanup failure");
        if (fail) nativeTask.cancel = () -> { if (nativeTask.attempts.get() == 1) throw original; throw cleanup; };
        fixture.beforeAttach = fixture.scheduler::cancelAll;
        AtomicInteger work = new AtomicInteger();
        if (fail) {
            same(original, expectFailure(() -> fixture.submit(nativeTask, true, work::incrementAndGet)));
            require(Arrays.asList(original.getSuppressed()).contains(cleanup), "Cleanup replaced or lost the original attachment failure");
            require(fixture.scheduler.getActiveTaskCount() == 1, "Late failed attachment lost its native owner");
            nativeTask.callback.run();
            require(work.get() == 0, "Late attachment executed cancelled work");
            nativeTask.cancel = () -> {};
            fixture.scheduler.cancelAll();
            require(nativeTask.attempts.get() == 3, "Late failed attachment was not retryable");
        } else {
            TaskHandle handle = fixture.submit(nativeTask, true, work::incrementAndGet);
            require(handle.isCancelled(), "Pre-attachment cancellation was lost");
            nativeTask.callback.run();
            require(work.get() == 0, "Pre-attachment cancellation did not suppress work");
            require(nativeTask.attempts.get() == 1, "Late attachment was not released once");
        }
        require(fixture.scheduler.getActiveTaskCount() == 0, "Late attachment cleanup did not finish");
    }

    private static void bulkFailureContinuation(Backend backend) {
        Fixture fixture = new Fixture(backend);
        List<Native> natives = List.of(new Native(), new Native(), new Native());
        Set<Throwable> errors = Set.of(new IllegalStateException("one"), new LinkageError("two"), new IllegalArgumentException("three"));
        int index = 0;
        for (Throwable error : errors) {
            Native nativeTask = natives.get(index++);
            nativeTask.cancel = () -> { if (error instanceof Error fatal) throw fatal; throw (RuntimeException) error; };
            fixture.submit(nativeTask, true, () -> { throw new AssertionError("closed callback"); });
        }
        Throwable first = expectFailure(fixture.scheduler::cancelAll);
        Set<Throwable> reported = java.util.Collections.newSetFromMap(new java.util.IdentityHashMap<>());
        reported.add(first);
        reported.addAll(Arrays.asList(first.getSuppressed()));
        require(reported.equals(errors), "Bulk cancellation did not preserve every failure");
        require(natives.stream().allMatch(task -> task.attempts.get() == 1), "Bulk cleanup stopped before trying every owner");
        require(fixture.scheduler.getActiveTaskCount() == 3, "Bulk cleanup discarded failed owners");
        for (Native task : natives) { task.callback.run(); task.cancel = () -> {}; }
        fixture.scheduler.cancelAll();
        fixture.scheduler.cancelAll();
        require(natives.stream().allMatch(task -> task.attempts.get() == 2), "Bulk retries repeated successful native releases");
        require(fixture.scheduler.getActiveTaskCount() == 0, "Bulk retry did not drain ownership");
    }

    private static void inflightCompletion(Backend backend) throws Exception {
        Fixture fixture = new Fixture(backend);
        Native nativeTask = new Native();
        CountDownLatch entered = new CountDownLatch(1);
        CountDownLatch release = new CountDownLatch(1);
        RuntimeException failure = new IllegalStateException("cancel while callback is in flight");
        nativeTask.cancel = () -> { throw failure; };
        TaskHandle handle = fixture.submit(nativeTask, false, () -> { entered.countDown(); await(release); });
        AtomicReference<Throwable> workerFailure = new AtomicReference<>();
        Thread callback = new Thread(() -> {
            try { nativeTask.callback.run(); } catch (Throwable error) { workerFailure.set(error); }
        }, "scheduler-owned-work");
        callback.start();
        try {
            await(entered);
            same(failure, expectFailure(handle::cancel));
        } finally {
            release.countDown();
            join(callback);
        }
        require(workerFailure.get() == null, "In-flight worker failed independently of native cancellation");
        require(fixture.scheduler.getActiveTaskCount() == 1, "In-flight completion discarded a failed native release");
        nativeTask.cancel = () -> {};
        fixture.scheduler.cancelAll();
        require(nativeTask.attempts.get() == 2 && fixture.scheduler.getActiveTaskCount() == 0, "Completed callback's native owner was not retryable");
    }

    private static void normalAndQuiesced(Backend backend) {
        Fixture fixture = new Fixture(backend);
        Native normal = new Native();
        AtomicInteger work = new AtomicInteger();
        fixture.submit(normal, false, work::incrementAndGet);
        normal.callback.run();
        require(work.get() == 1 && fixture.scheduler.getActiveTaskCount() == 0, "Normal one-shot completion changed");
        fixture.scheduler.quiesce();
        Native rejected = new Native();
        TaskHandle handle = fixture.submit(rejected, true, work::incrementAndGet);
        require(handle.isCancelled() && rejected.callback == null && rejected.attempts.get() == 0,
                "Quiesced scheduler submitted native work");
        require(fixture.scheduler.getActiveTaskCount() == 0, "Quiesced rejection leaked a handle");
    }

    private static void retirement() {
        Fixture fixture = new Fixture(Backend.FOLIA);
        Native nativeTask = new Native();
        fixture.retiredCount = new AtomicInteger();
        TaskHandle accepted = fixture.submit(nativeTask, false, () -> { throw new AssertionError("retired work"); });
        fixture.retired.run();
        fixture.retired.run();
        nativeTask.callback.run();
        require(accepted.isCancelled() && fixture.retiredCount.get() == 1 && fixture.scheduler.getActiveTaskCount() == 0,
                "Accepted entity retirement changed");
        Fixture rejected = new Fixture(Backend.FOLIA);
        rejected.retiredCount = new AtomicInteger();
        rejected.reject = true;
        TaskHandle handle = rejected.submit(new Native(), false, () -> { throw new AssertionError("rejected work"); });
        require(handle.isCancelled() && rejected.retiredCount.get() == 1 && rejected.scheduler.getActiveTaskCount() == 0,
                "Already-retired entity rejection changed");
    }

    private static void submissionFailure() {
        for (Throwable error : List.of(new IllegalStateException("native submission rejected"), new LinkageError("native scheduler unavailable"))) {
            Fixture fixture = new Fixture(Backend.FOLIA);
            fixture.submissionFailure = error;
            same(error, expectFailure(() -> fixture.submit(new Native(), true, () -> {})));
            require(fixture.scheduler.getActiveTaskCount() == 0 && fixture.scheduler.isAcceptingTasks(),
                    "Rejected submission leaked ownership or closed the scheduler");
        }
    }

    private enum Backend { BUKKIT, FOLIA }

    private static final class Native {
        final AtomicInteger attempts = new AtomicInteger();
        Runnable cancel = () -> {};
        Runnable callback;
        final ScheduledTask folia = proxy(ScheduledTask.class, (method, args) -> {
            if (!method.equals("cancel")) throw new AssertionError("Unexpected native task call: " + method);
            attempts.incrementAndGet();
            cancel.run();
            return ScheduledTask.CancelledState.CANCELLED_BY_CALLER;
        });
        final BukkitTask bukkit = proxy(BukkitTask.class, (method, args) -> {
            if (!method.equals("cancel")) throw new AssertionError("Unexpected Bukkit task call: " + method);
            attempts.incrementAndGet();
            cancel.run();
            return null;
        });
    }

    private static final class Fixture {
        final Backend backend;
        Native pending;
        Runnable beforeAttach = () -> {};
        Runnable retired;
        AtomicInteger retiredCount = new AtomicInteger();
        Throwable submissionFailure;
        boolean reject;
        final EntityScheduler entityScheduler = proxy(EntityScheduler.class, (method, args) -> {
            if (submissionFailure != null) throw submissionFailure;
            require(method.equals("run") || method.equals("runAtFixedRate"), "Unexpected native entity method");
            @SuppressWarnings("unchecked") Consumer<ScheduledTask> callback = (Consumer<ScheduledTask>) args[1];
            Native selected = pending;
            selected.callback = () -> callback.accept(selected.folia);
            retired = (Runnable) args[2];
            beforeAttach.run();
            return reject ? null : selected.folia;
        });
        final Entity entity = proxy(Entity.class, (method, args) -> {
            if (method.equals("getScheduler")) return entityScheduler;
            throw new AssertionError("Unexpected entity method: " + method);
        });
        final PaperScheduler scheduler = new PaperScheduler(
                proxy(Plugin.class, (method, args) -> {
                    if (method.equals("getLogger")) return Logger.getLogger("UnifiedSchedulerTest");
                    throw new AssertionError("Unexpected plugin method: " + method);
                }),
                proxy(PlatformCompatibilityService.class, (method, args) -> {
                    if (method.equals("isRegionOwnedExecution")) return true;
                    throw new AssertionError("Unexpected platform method: " + method);
                }));

        Fixture(Backend backend) { this.backend = backend; }

        TaskHandle submit(Native nativeTask, boolean repeating, Runnable work) {
            pending = nativeTask;
            if (backend == Backend.FOLIA) {
                return repeating ? scheduler.runForAtFixedRate(entity, work, 0L, 2L)
                        : scheduler.runFor(entity, work, retiredCount::incrementAndGet);
            }
            // Exercise the actual BukkitTask attachment/common production submission path,
            // without a fake Bukkit server or the older MockBukkit registry/runtime.
            Consumer<Object> submission = handle -> {
                nativeTask.callback = () -> invoke(handle, "execute", new Class<?>[] {Runnable.class}, work);
                beforeAttach.run();
                invoke(handle, "attach", new Class<?>[] {BukkitTask.class}, nativeTask.bukkit);
            };
            return (TaskHandle) invoke(scheduler, "submit", new Class<?>[] {boolean.class, Consumer.class}, repeating, submission);
        }
    }

    private interface Invocation { Object call(String method, Object[] args) throws Throwable; }
    private interface Checked { void run() throws Exception; }

    private static <T> T proxy(Class<T> type, Invocation invocation) {
        return type.cast(Proxy.newProxyInstance(type.getClassLoader(), new Class<?>[] {type}, (proxy, method, args) -> {
            if (method.getDeclaringClass() == Object.class) return switch (method.getName()) {
                case "hashCode" -> System.identityHashCode(proxy);
                case "equals" -> proxy == args[0];
                case "toString" -> "Controlled " + type.getSimpleName();
                default -> throw new AssertionError(method);
            };
            return invocation.call(method.getName(), args);
        }));
    }

    private static Object invoke(Object target, String name, Class<?>[] parameterTypes, Object... args) {
        try {
            Method method = target.getClass().getDeclaredMethod(name, parameterTypes);
            method.setAccessible(true);
            return method.invoke(target, args);
        } catch (InvocationTargetException wrapped) {
            Throwable cause = wrapped.getCause();
            if (cause instanceof Error error) throw error;
            if (cause instanceof RuntimeException failure) throw failure;
            throw new AssertionError(cause);
        } catch (ReflectiveOperationException error) {
            throw new AssertionError(error);
        }
    }

    private static void test(String name, Checked action) {
        long start = System.nanoTime();
        try {
            action.run();
            results.put(name, Map.of("passed", true, "duration_ms", (System.nanoTime() - start) / 1_000_000));
            System.out.println("PASS " + name);
        } catch (Throwable error) {
            failed.add(name);
            results.put(name, Map.of("passed", false, "error", error.toString(), "duration_ms", (System.nanoTime() - start) / 1_000_000));
            System.out.println("FAIL " + name + ": " + error);
            error.printStackTrace(System.out);
        }
    }

    private static Throwable expectFailure(Runnable action) {
        try { action.run(); } catch (Throwable error) { return error; }
        throw new AssertionError("Expected controlled failure was not thrown");
    }
    private static void same(Object expected, Object actual) { require(expected == actual, "Original failure identity was not preserved"); }
    private static void require(boolean condition, String message) { if (!condition) throw new AssertionError(message); }
    private static void await(CountDownLatch latch) {
        try { require(latch.await(DEADLINE.toMillis(), TimeUnit.MILLISECONDS), "Controlled concurrency deadline expired"); }
        catch (InterruptedException error) { Thread.currentThread().interrupt(); throw new AssertionError(error); }
    }
    private static void join(Thread thread) throws InterruptedException {
        thread.join(DEADLINE.toMillis());
        if (thread.isAlive()) { thread.interrupt(); thread.join(DEADLINE.toMillis()); }
        require(!thread.isAlive(), "Test worker did not terminate");
    }
    private static String digest(byte[] bytes) throws Exception {
        return HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(bytes));
    }
    private static String classDigest(Class<?> type) throws Exception {
        try (InputStream input = type.getResourceAsStream("/" + type.getName().replace('.', '/') + ".class")) {
            require(input != null, "Actual loaded class resource is missing");
            return digest(input.readAllBytes());
        }
    }

    private static void verifyCompiledInputs(Path core, Path sourceReceipt) throws Exception {
        Map<?, ?> receipt = new Gson().fromJson(Files.readString(sourceReceipt), Map.class);
        require("f04d8077f496b5cc5e9f76bda4f8d47b5040a7c8".equals(receipt.get("core_pin")),
                "Unreviewed core pin in scheduler source receipt");
        List<?> entries = (List<?>) receipt.get("inputs");
        require(entries.size() == 6, "Scheduler source inventory changed");
        for (Object value : entries) {
            Map<?, ?> entry = (Map<?, ?>) value;
            Path relative = Path.of((String) entry.get("path"));
            require(!relative.isAbsolute(), "Absolute source receipt path");
            Path input = core.resolve(relative).normalize();
            require(input.startsWith(core), "Source receipt path escaped staged core");
            Path component = core;
            for (Path part : relative) {
                component = component.resolve(part);
                require(!Files.isSymbolicLink(component), "Symlink in compiled scheduler input");
            }
            require(Files.isRegularFile(input) && digest(Files.readAllBytes(input)).equals(entry.get("sha256")),
                    "Scheduler source changed after compile preflight: " + relative);
        }
    }
}
