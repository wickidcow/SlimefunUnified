# Networks source compilation milestone — 2026-12-02

## Scope and exact inputs

This milestone prepares **Networks** from
`wickidcow/SF_NetworksExp@9757e25a9e7f63588c7d94813dd02323bf3054d9`
(release 1.0.68). The isolated local implementation and initial compiler run
used Unified commit `5252930180929aaf6a80f660a60c4ce2fb3e9184`. Its twelve new
Networks files were then applied to current main
`cb410ae492a1082442a3d5f6d4ca5e27a148576b`, preserving all intervening IE2
lifecycle and native-test repairs. The historical manifest's Networks baseline
is not advanced. Networks remains pending, with its exact experimental source
pin and source-compilation milestone recorded separately.

PR [#76](https://github.com/wickidcow/SlimefunUnified/pull/76) is merged. All
five post-merge checks passed on `cb410ae`: policy, ledger, IE2 mixed-source
compilation, experimental assembly and Paper 26.3 boot/restart registration.
The post-merge [assembly/native run](https://github.com/wickidcow/SlimefunUnified/actions/runs/46935263288)
tested JAR SHA-256
`598ea284b889bfc196aecf017cfc65e0c6ad46837857dcd4a919dca3303d0b8d`:
248 IE2 items and 88 mob-card recipes survived the clean restart with both
player-policy flags disabled. This is IE2 bootstrap evidence only.
Counts remain **4 experimental integrations / 43 eligible, 0 fully
runtime-validated, 39 pending integrations**.

The reviewed source identity remains `Networks`, entrypoint
`io.github.sefiraat.networks.Networks`. “Networks Legacy” is branding, and
`networksexp` is the existing manifest identifier. Historical item IDs,
`networks`/`networks-changed` keys, the `plugins/Networks` data directory,
commands, recipes, storage records and attribution remain unchanged.

The probe uses the existing exact core and IE2 pins:

| Input | Pin |
| --- | --- |
| Slimefun Legacy | `f04d8077f496b5cc5e9f76bda4f8d47b5040a7c8` |
| InfinityExpansion2 | `5ef7e82dc745f0e27bfc33717ab55e012e9ce567` |
| Networks | `9757e25a9e7f63588c7d94813dd02323bf3054d9` |

## What the compile probe does

`scripts/compile_networks_probe.sh` creates three disposable exact-pin
checkouts and runs the existing IE2 stage unchanged. The new Networks stage
verifies the commit, tree, every selected upstream Git blob, complete main
source/resource inventory, license bytes, package roots and destination
collisions before writing anything.

Networks is staged as the **isolated Gradle child `:unifiedNetworksCompile`**.
It compiles against the actual root core/IE2 source output plus the root's
reviewed runtime libraries. Its 375 Java files are never added to root `main`.
All five original resources are byte-preserved under the child's
`unified/addons/networksexp/` resource prefix, including the original plugin
descriptor and `textures/layer/terminal.png`. No root descriptor or resource
is replaced. The standalone entrypoint is compiled, never instantiated.

Only 86 import names are changed: 78 released-core Dough imports and 8
PaperLib imports become the pre-Shadow library packages. Source headers and
all other source content remain intact. Original README, build/settings,
license and the historical 289-ID baseline are retained under the child's
`provenance/upstream/`; none of the standalone build wiring is executed.

The child disables every plugin archive task. The runner requests only the
successful compile receipt task, which depends on root Java/Kotlin compilation
and child Java compilation. No server JAR is built, no module is registered and no
addon is added to an owner menu or the integration ledger.

## Why dependencies are isolated

Networks calls mcMMO 2.3.000's `getChunkManager()`, which is absent from the
core's pinned 2.1.225 API. The child keeps Networks' API version outside the
root graph, preserving the upstream call and fallback without upgrading core
or introducing a gameplay adapter. Lombok 1.18.46 is likewise child-only.
SlimeHUD 1.3.0 matches IE2 and contains the Networks-used API signatures.

The child supplies its own Paper 26.3 API, JSR305 and annotation processor;
root runtime files do not include root compile-only dependencies. Shared
bStats 3.2.1 and MorePersistentDataTypes 2.4.0 are reused, not redeclared.
SefiLib 0.2.6 is non-transitive: its obsolete Dough 1.2.0 and fat FindBugs
annotations dependencies must not enter the shared graph. Optional plugin
APIs are all non-transitive and compile-only. No released Slimefun JAR,
standalone Networks JAR or arbitrary `lib/*.jar` discovery is accepted.

The actual compiler exposed two additional pre-Shadow classpath boundaries.
Kotlin's root runtime contains JetBrains annotations 13.0, whose `NotNull`
annotation has no `TYPE_USE` target. The child excludes that one component
from its imported runtime files and uses annotations 26.1.0 instead; the root
graph is unchanged. JEG's binary `ReflectionUtil` signature also references
the released-core Dough `Pair`, even when Networks calls a different method.

`compile-api-inputs.json` pins all eleven original API/library JAR digests.
ASM 9.9.1 creates deterministic child-only compile views with the reviewed
Dough, PaperLib and Commons Lang inverse package mappings applied to real
class-file signatures. Original and derived hashes and every mapped type are
recorded in `api-receipt.json`. This introduces no handwritten substitute
classes and changes no Networks gameplay source. Original license resources
are retained; stale signature/index entries and embedded older JetBrains
annotation classes are omitted from derived copies. The child uses one
explicit annotations 26.1.0 dependency. These temporary API views are compiler
inputs, never root runtime libraries or distributed server artifacts. Runtime
compatibility with separately installed providers remains a later milestone.

The dependency gate verifies the exact SefiLib binary digest, rejects a
standalone Slimefun/Networks implementation on the classpath, and rejects
duplicate original-package Dough, SefiLib, MorePersistentDataTypes or
JetBrains annotation classes.
Actual compile JAR digests are retained in the successful compile receipt.

Networks and SefiLib provenance, exact source/license URLs, source comparison
and binary digests are recorded in `licenses/networksexp/sources.json`.
The complete original GPLv3 text and separate attribution are retained beside
that receipt. SefiLib's 44 published Java files match source commit
`b440dded163990b7b51d5cc4839ce45262867a79` after newline normalization.

## Verification and operation

Run the focused staging boundary tests:

```sh
python3 -m unittest discover -s tests -p test_networks_compile_probe.py -v
```

Run the real source compiler with Java 25:

```sh
bash scripts/compile_networks_probe.sh
```

`NETWORKS_GRADLE_BIN` may select an installed Gradle instead of the pinned
core wrapper. `NETWORKS_PROBE_WORK_DIR` selects a new scratch directory and
retains it; the runner refuses an existing directory to prevent stale-output
success. Otherwise the disposable directory is deleted at exit unless
`NETWORKS_PROBE_KEEP=1`. Optional `NETWORKS_PROBE_CORE_SOURCE`,
`NETWORKS_PROBE_IE2_SOURCE` and `NETWORKS_PROBE_NETWORKS_SOURCE` use local Git
objects at the exact pins; they do not copy or change upstream working files.

`source-receipt.json` records staged input hashes and **not-run** compilation
status. Only `writeNetworksCompileReceipt`, after successful compilation,
writes `build/reports/networksexp/compile-receipt.json` with **passed** status.
Both receipts explicitly say runtime registration and artifact creation are
false, referring to the server plugin artifact. A precompile verifier checks
every staged source/resource/build/provenance byte against the source receipt
and invalidates an old compile receipt before compilation. A changed
non-entrypoint file cannot retain a previous passed source claim. The new CI
workflow runs this same path and preserves source, API and compile receipts.

The local staging suite passed all twelve cases: exact-pin refusal, modified
tracked source, ignored source injection, source/destination symlinks,
case-insensitive collisions, changed license text, repeated staging, unknown
relocated library imports, and successful preservation of core/IE2 and all
upstream resources, plus retained-probe source drift and injected-source
rejection. Real compiler outcome is recorded separately from those
unit checks; absence of a successful compile receipt means it did not pass.

The local Java 25 probe passed against **Paper API 26.3 build 273 stable**
(`paper-api-26.3.build.273-stable.jar`, SHA-256
`11906d2b9252f426c55c95fde27f8b799dd603104e36eca4b2f2162673d9a227`).
It verified 391 staged inputs and all eleven API input checksums, then
compiled Networks into 531 class files, all class-file major version 69.
There were six upstream deprecation warnings and no errors. The fresh final
checkout reused Gradle's verified cache for the already-compiled exact root
core/IE2 inputs; Networks javac and its verification/receipt tasks executed.
The task graph requested no plugin archive task. The complete compile
receipt SHA-256 is
`fa3709abf9bafd31a7287fdc215692c612bc9d5887d6a8b4d1b01e77c79db80d`.

This local result belongs to the documented base and inputs. The independent
Networks branch must run its own exact-head CI after publication on the
current main; it must not reuse the IE2 runtime receipts as Networks evidence.

## Work remaining before shared runtime integration

This child project's compile graph is not the eventual combined runtime
graph. A shared artifact still needs Networks-only handling of its obsolete
IE1 storage relocation; the standalone global relocation must not rewrite
IE2's legitimate IE1 references. Do not copy standalone Shadow minimization,
META-INF exclusion or duplicate exclusion into Unified.

The runtime adapter must preserve addon identity and module-owned resources,
task/listener/service handles and startup failure cleanup. Embedded IE2
discovery must compare the exact IE2 `SlimefunAddon` facade; the shared host
or classloader must not establish addon ownership. Localization currently
derives resource paths and recipe namespaces from `getJavaPlugin()`, and the
doctor bridge's `unregisterAll(plugin)` needs module-scoped provider cleanup.

Preserve the database worker's save/checkpoint/drain/final-checkpoint/close
ordering and existing database/journal formats. Networks explicitly loads
`org.sqlite.JDBC`, while its standalone SQLite dependency is test-only; the
selected server's driver boundary needs runtime verification. None of this
source compile work establishes lifecycle, migration, transfer/anti-dupe,
Paper/Purpur/Folia parity or production readiness.
