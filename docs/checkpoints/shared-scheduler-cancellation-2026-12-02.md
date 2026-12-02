# Shared scheduler cancellation retry — December 2, 2026

## Result

The Unified overlay now retains native task ownership after cancellation throws,
while closing callback execution immediately. A later `cancel()` or `cancelAll()`
can retry cleanup. Successful native cancellation is not repeated; concurrent
and reentrant requests do not invoke the same native action concurrently. Bulk
cleanup attempts every owned handle and reports its failures afterward.

The final fresh staged-core build compiled the actual Java/Kotlin source and
passed all **20** scheduler JVM regression cases. The separately compiled exact
original implementation failed exactly the **10** expected cancellation cases.
Its normal completion, quiescence, retirement and successful concurrent/reentrant
cancellation cases still passed. Raw original failures remain recorded as
failures in the receipts.

## Provenance and scope

Work started from Unified `d67c1d934ce990b205e93deef41c1fe12ac65e68`, tree
`4e361b7b2cc441ec65eafabd9daa6ca0a123e72b`, on the independent branch
`fix/shared-scheduler-cancel-retry-20261202`. Later main advances are unrelated
publication/reconciliation work; these local results retain their original base.

| Input | Exact identity |
| --- | --- |
| Core source | `f04d8077f496b5cc5e9f76bda4f8d47b5040a7c8` |
| IE2 source compiled alongside core | `5ef7e82dc745f0e27bfc33717ab55e012e9ce567` |
| Original `PaperScheduler.java` Git blob | `f510fcbca94cdc3f2d231058d89d5374645421cb` |
| Original scheduler SHA-256 | `46f63493989f652a83be49bb23c029d23f0317c607a20010ef8cdaa9d32c8120` |
| Adapted scheduler SHA-256 | `fd50f81e1b308caf46cd1cb656e61532fc9ae22fd97c0385bebb502cec074694` |
| Actual Java / Gradle | Java `25.0.5.1` / Gradle `9.8.2` |
| Real Paper API | `paper-api-26.3.build.273-stable.jar` |
| Paper API SHA-256 | `11906d2b9252f426c55c95fde27f8b799dd603104e36eca4b2f2162673d9a227` |

Only Unified was edited. The original scheduler file and headers are preserved
in the disposable checkout, and the JVM comparison verifies identical public
method signatures and identical `TaskHandle` interface bytes. The overlay changes
no routing API, item identifier, configuration, persistent data, recipe or addon
registration. The six integrated experimental addons, zero fully qualified
addons and 37 remaining eligible addons at this base are unchanged.

The direct shared `PaperScheduler` owners are core and IE2, plus the independently
developed dormant FastMachines adapter. Networks has a separate module scheduler;
this change does not claim to modify its native task handles. Cleanup remains
scoped to the `PaperScheduler` instance's owned handle set.

## Build and verification

The common core/IE2 preparation applies a fail-closed anchored overlay. It checks
the exact upstream commit/file and rechecks source/target state before writing.
Before compilation, its verifier invalidates previous success receipts and
rejects changed, missing, duplicate or additional test inputs and unsafe symlinks.
The JVM tests recheck all staged source hashes after compilation and formatting.

`shadowJar` requires `testUnifiedSchedulerCancellation`. That task first runs the
same test code against the exact original scheduler in a separate class directory,
then against the actual patched main output. The final control accepts only the
observed ten-failure set: native failure retry, concurrent failure retry, late
attachment failure, bulk continuation, and in-flight completion retention, for
both Bukkit and Folia handle APIs. The patched result additionally binds identical
test/dependency bytes, distinct implementation class hashes and unchanged public
API to the original control receipt. Both JVM tasks have 90-second deadlines.

The final build ran:

```text
gradle --offline --no-daemon --max-workers=2 \
  -Dorg.gradle.jvmargs='-Xmx1536m -Dfile.encoding=UTF-8' \
  -Pkotlin.compiler.execution.strategy=in-process \
  -PpaperApiVersion=26.3.build.273-stable \
  spotlessApply testUnifiedSchedulerCancellation
```

The Java and Kotlin compile tasks executed in both attempts. The final attempt
reused the content-addressed original-control compile output from the first
actual compile. It compiled the tightened current test source and executed both
JVM suites. A separate dry run confirmed that `shadowJar` includes the source
guard, original-control compile/run and patched test tasks. It built no JAR.
Twelve source-boundary Python tests and 21 existing IE2 staging tests also passed.

The prototype CI job now runs the boundary tests and preserves the exact scheduler
source receipt and both raw JVM receipts, including on failure. The local workflow
change touches only those steps in `prototype-core`; it does not replace later
native jobs from newer main revisions.

## Durable evidence and limits

The sibling `shared-scheduler-cancellation-2026-12-02/` directory contains both raw
attempts, original and patched receipts, source receipts, build logs and exact
invocations. `proof.json` hashes those original files and records the exact tested
repository inputs. Attempt 1 established the concrete ten-failure control; attempt
2 tightened the expected set and source/API/dependency comparisons and passed.

These are actual source-compiled JVM tests with the real reviewed Paper API and
controlled API-interface proxies. The Bukkit handle tests invoke the production
common submission/attachment methods reflectively; they do not establish Bukkit
routing. No server was launched, and no artifact was built or published in this
task. The result does not certify native Paper/Purpur/Folia scheduling, completion
of already-running world callbacks, persistence, gameplay or anti-dupe behavior.
`runtime_qualified` remains false. Root still owns publication, exact-head hosted
CI and reconciliation to current main; no local result is relabeled as hosted CI.
