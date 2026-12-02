# Shared scheduler cancellation ownership

This Unified-only overlay adapts `PaperScheduler` from core commit
`f04d8077f496b5cc5e9f76bda4f8d47b5040a7c8`. The exact original source Git blob is
`f510fcbca94cdc3f2d231058d89d5374645421cb`, with SHA-256
`46f63493989f652a83be49bb23c029d23f0317c607a20010ef8cdaa9d32c8120`.
The original file, headers and public API are retained in the disposable
checkout; the standalone core repository is never modified.

The pinned implementation removed a tracked task before invoking native
cancellation. If that invocation threw, callback execution stayed suppressed,
but the native task disappeared from the owner's retry set. A bulk cancellation
also stopped at its first failure. The adaptation keeps callback cancellation
separate from successful native release, retains failed native handles, prevents
duplicate concurrent or reentrant native cancellation, and attempts every owned
handle before reporting failures. A completed in-flight callback cannot discard
a failed release. Native entity retirement still ends ownership and retains the
existing once-only retirement callback behavior.

`scripts/prepare_ie2_compile.py` calls the common anchored preflight before staging
and applies this overlay in every combined core/IE2 build. The receipt lists the
exact source, original control, implementation fragment, verifier, Gradle gate
and test source hashes. Before compilation, the verifier rejects changes,
unexpected test sources, different core commits and symlinks, and invalidates old
test success receipts. The tests verify those source hashes again after
compilation, including any formatting step.

## Actual JVM regression gate

Run `testUnifiedSchedulerCancellation` in a staged core with Java 25 and
`-PpaperApiVersion=26.3.build.273-stable`. `shadowJar` depends on this gate.
The gate uses the real reviewed Paper API JAR, SHA-256
`11906d2b9252f426c55c95fde27f8b799dd603104e36eca4b2f2162673d9a227`, and the actual
compiled core classes. Any Paper API update requires an explicit reviewed hash
update. Tests do not inherit the upstream MockBukkit/older Paper test graph.

Twenty cases exercise genuine `BukkitTask` and Folia `ScheduledTask` interface
proxies. The entity cases call the public production scheduling methods. The
Bukkit-handle cases invoke the actual common submission and attachment methods
reflectively to avoid installing a synthetic Bukkit server. Thus these cases
verify shared handle behavior, not Bukkit routing or native scheduler execution.

The exact original class is separately compiled and tested first. It must fail
exactly ten known cancellation cases, while the patched class must pass all
twenty. The receipts require the same test and dependency bytes, preserve the
unchanged public scheduler/TaskHandle API, and record distinct loaded original
and patched implementation hashes. Each JVM task has a 90-second deadline.
Raw original failures remain recorded as failures; they are never relabeled as
successful scheduler behavior. Test classes and the original control are outside
production source/output roots and are not packaged in the Unified JAR.

## Limits

This is an actual JVM source/behavior regression gate. It does not certify native
Paper, Purpur or Folia scheduling, gameplay, shutdown while real world work is in
flight, persistence or anti-dupe behavior. It does not add, activate or promote an
addon. Existing runtime qualification and release gates remain unchanged.
