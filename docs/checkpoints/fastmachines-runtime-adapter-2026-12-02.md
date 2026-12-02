# FastMachines dormant shared-host adapter — December 2, 2026

## Milestone and boundaries

The FastMachines shared-host adapter **genuinely compiled** on Java 25 against
Paper 26.3 build 273 stable and actual pinned core/IE2 source outputs. Its
**72 upstream Kotlin files plus five new helpers produced 141 class files**.
All **four unchanged upstream allocation tests and nine lifecycle tests passed**
with zero failures, errors or skipped cases. Independent read-only review of
the used dependency APIs, source provenance, module ownership and corrected
cleanup/proof boundaries passed before the final compiler run.

This is a **dormant adapter**. No common bootstrap calls `FastMachines.start`,
no root dependency or assembler includes the module, and every child archive
task remains disabled. FastMachines is pending, unregistered, outside the
server artifact, and not runtime-qualified. Counts remain **6 experimental
integrations / 43 eligible, 0 fully runtime-qualified, 37 pending**. The
original source-only proof remains unchanged, including its 133-class result.

Worktree base: `7240162291607825878c393d584092815f4c99ef`; branch:
`integration/fastmachines-runtime-adapter-20261202`. This worker owns only
FastMachines-specific adapters, scripts, tests, its new compile workflow and
this checkpoint. The existing FastMachines probe gains an opt-in adapter hook;
its default source-only path is preserved. Parent owns current-main
reconciliation, publication and exact-head CI. No GitHub writes, server
launches or releases were performed by this worker. Supreme/FlowerPower
branches and every standalone repository remain untouched.

The parent reported source-only PR #86 merged at
`e9225f94594f108375d237230f2ba3e6d8be37d1`, followed by the separate IE2 retry
fix at `d67c1d934ce990b205e93deef41c1fe12ac65e68`. Those later changes are not
silently attributed to this frozen-base local compile. The exact staged
input hashes, bytecode hashes and test XML are preserved below.

## Source and API provenance

| Input | Exact source or artifact |
| --- | --- |
| FastMachines | `695ac4e5a8a0b3dcfc114c97b6a4f43c6254d1b6` |
| FastMachines tree | `c2187aad6368d2f2163b95c9a78374beff4d0bc6` |
| Shared core | `f04d8077f496b5cc5e9f76bda4f8d47b5040a7c8` |
| InfinityExpansion2 | `5ef7e82dc745f0e27bfc33717ab55e012e9ce567` |
| Actual Paper API | `paper-api-26.3.build.273-stable.jar` |

The reviewed GPLv3 source/license/credit inventory remains in
`licenses/fastmachines/`; ybw0014, AlbionMC and original source credits are
retained. All eight upstream resource files remain byte-preserved. Replaced
source files retain explicit upstream attribution and their complete original
bytes in the staged provenance. No optional provider implementation is added
to runtime packaging and no new library dependency is introduced.

Actual GuizhanLib 2.5.0 / GuizhanLib-KT 0.2.0 bytecode inspection verified why
their JavaPlugin/AbstractAddon-bound file loaders cannot receive a facade.
The replacement uses the actual public `ConfigField` constructor and retains
its cache invalidation/default semantics. Translation configuration registers
by `SlimefunAddon.name`; its message factory normally looks up a Plugin name,
so the new helper explicitly selects the historical `FastMachines` identity.
The exact artifact hashes inspected and used are:

| Artifact | SHA-256 |
| --- | --- |
| GuizhanLib 2.5.0 | `c01f1a95fee2e075fe4040a78ffae87c81d6287a34acbb12eee837c5ef142080` |
| GuizhanLib-KT 0.2.0 | `98c18aca891f7971fae970166e5510bd528b90af6e09c173a6f33f34423be61a` |
| Original Translation compiler API | `521d3c3dceb4e85bfc558594d6269bce0368506bb43d13f875ead4e41d01f856` |
| Derived Translation compiler view | `93601cefcb13f83303ea92acd8ce8b37aefb7e125657e39e7522f4de20658364` |
| Paper 26.3 build 273 stable API | `11906d2b9252f426c55c95fde27f8b799dd603104e36eca4b2f2162673d9a227` |

The original/derived optional API distinction and all other compiler inputs
are recorded in the real compiler/API receipts; these are compile-only views.

## Implemented behavior

The original entrypoint becomes a plain `SlimefunAddon` / `AutoCloseable`
facade, with the shared core as its JavaPlugin. Its actual classfile extends
`java.lang.Object`, not JavaPlugin or AbstractAddon. It retains FastMachines
1.0.4 identity, `plugins/FastMachines`, `FM_` IDs and `fastmachines` persistent
keys. Startup requires the active embedded IE2 facade, refuses a duplicate
standalone FastMachines plugin or occupied declared IDs, and forbids a second
attempt in the same classloader after Kotlin singleton initialization.

Listeners are individually owned; the scheduler is a separate PaperScheduler
instance. Closing FastMachines never cancels the shared host's task registry
or unregisters another module's listeners. Callbacks stop immediately on
close. Successful cleanup is released once; failed owners remain available
for retry, including failed optional-provider detach. Cleanup continues across
failures and preserves the primary startup exception with suppressed cleanup
errors. Reentrant close cannot publish a running module or repeatedly release
a successful owner.

The eight config fields, defaults and tick bounds stay unchanged. Existing
config/language files keep their bytes; missing defaults are copied from the
module's own resource directory. Invalid primary YAML reload fails before
publishing a replacement or invalidating cached fields. Item localization
preserves caller-case YAML lookup, uppercase generated IDs, fallback order and
coloring. Runtime library downloading, standalone updater activation and a
second telemetry client are omitted as explicit shared-host adaptations; the
historical auto-update setting remains readable and warns when enabled.

The six upstream listener bodies and machine ticker body/period remain
unchanged apart from registration/scheduling ownership. Embedded IE2 uses an
explicit facade capability. Translation supports attach/detach events using
an always-present listener without optional-provider types in its event
signatures; translation metadata work is serialized on the owning Paper
thread and guarded against stale callbacks. IE1/SlimeFrame item-producing
providers still require pre-registration ordering before future activation.

Staging preserves every upstream Git blob and the original source-only
receipt, backs up all 13 changed input files (12 sources plus the child build),
and checks exact anchors, helper inventory and all 24 item declarations before
writing. The always-run gate binds **119 staged inputs**, rejects extra files,
symlinks and drift, and removes an older runtime success receipt before a
retained-child recheck. The final proof verifies the exact class inventory,
facade parent/interfaces and all nine actual lifecycle test names. Every
activation, registration, artifact and runtime-qualification flag is false.

## Actual evidence

Raw receipts, JUnit XML and all four attempt logs are in
`docs/checkpoints/fastmachines-runtime-adapter-2026-12-02/`. `attempts.json`
records every preserved evidence file's digest and distinguishes the initial
pre-review success from the final corrected result. The prior source-only
stage receipt is still exactly
`76efe7361fa4624480155533e90ad155399fc46c95313d1662290d016f56cd85`.

| Final evidence | SHA-256 |
| --- | --- |
| Source receipt | `b8e1b076e351fdb09cc05a1f8e17601b54346358f334cb88d4d43fbab3ea7914` |
| Compiler receipt | `01ff424995347d17c3a4a60eff128df182a1a3da30abc360a301c64ba08def45` |
| Dormant adapter receipt | `75b3577cf0f50ce521014ad565775f50e76e241c23cdb1a7e2ea0fcbaeefa228` |
| Nine lifecycle tests | `65ff4aa873e6ae4d1e1c65c48f99ea93b3e8a923f252c52f3602d98e8cec427c` |
| Four upstream allocation tests | `5e4129e67c226815ad3830bf69f24ccdf71510e7f975a0e6b3b8cc2c6afc7850` |
| Final build log | `1488c7fe3692b4e9f953686a63e7839f739582c47c93383f42326bc9daa8f05e` |

Attempt 1 failed because importing a staged verifier created an unreceipted
Python cache. Executing its checked source without import side effects fixed
the cause without excluding any extra inputs. Attempt 2 actually passed six
initial lifecycle tests, but its proof is preserved separately and is not
relabeled after review found cleanup retention and stale-receipt defects.
Attempt 3 failed before compilation because the explicitly requested numeric
Paper coordinate lacked the actual `-stable` suffix. Attempt 4 used the
unchanged reviewed `26.3.build.+` selector offline and recorded the exact
273-stable API above. Failed attempts retain no successful compiler receipts.

The final invocation used Java 25, Gradle 9.8.2, Kotlin 2.3.21, two workers,
1536 MiB heap and in-process compilation. It reused valid source-task cache
outputs for shared core/IE2 and freshly compiled FastMachines and tests. The
three SHA-bound optional API files and official Maven test inputs use the
existing explicit local recovery path. No Gradle cache metadata, TLS settings
or source/receipt gates were weakened. Current overlay and verifier bytes
were compared with the final staged compiler inputs and match exactly.

Local checks passed: **53 FastMachines Python tests, 37 manifest tests,
23 shared retry tests**, the manifest pin validator, shell/Python syntax,
workflow read-only/always-upload checks, and `git diff --check`. The new
workflow runs the actual adapter compiler and always retains receipts and raw
dependency attempt logs; hosted exact-head checks remain pending parent
publication.

## Remaining activation and native gates

Before FastMachines can be counted, it needs common source/package wiring,
registration diagnostics and proof on a real candidate, safe registration
ordering relative to core-finalized events and optional item providers,
module-specific Guide/manual-craft policy coverage, and the required native
boot/restart/world/item/recipe/anti-dupe/scheduler scenarios. OP policy changes
must never unload the facade or stop existing machines/automation. A partial
item registration failure must remain terminal for that classloader; cleanup
of listeners/tasks is not a claim of item-registry rollback.

The adapter has not demonstrated Folia region/inventory ownership. Native
Paper/Purpur/available matching Folia 26.3+ tests are **NOT_RUN for
FastMachines**. An inherited shared scheduler limitation also remains for
parent follow-through: PaperScheduler marks a task cancelled and removes its
handle before a native cancellation action can throw, so that failed native
cancel cannot currently be retried through the same handle. The module scope
fix does not silently claim to fix that shared implementation. No stable or
production readiness is asserted.

## Publication reconciliation

The publication tree incorporates main `765c7d6cf0688094cb9eb303139c59fb529de56c`,
including the merged source-only FastMachines milestone, exact-head IE2 CI repair
and Purpur validation workflow. The earlier local compile keeps its original
base and byte receipts; it is not relabeled as a later-main build. All 53
FastMachines Python tests passed on the reconciled publication tree. The manifest
now links this dormant adapter milestone with native-registration, artifact and
runtime-qualification flags false. The original 133-class source-only milestone
and all other addon rows remain unchanged except earlier main updates. Hosted
CI must genuinely compile this new tree and run the allocation/lifecycle tests.
A separate unregistered activation branch is working on startup/provider ordering,
manual-output policy and nested Guide paths; no part of that work is claimed here.
