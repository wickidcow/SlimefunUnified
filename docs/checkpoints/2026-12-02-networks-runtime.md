# Networks shared-host runtime candidate — 2026-12-02

## Candidate and qualification boundary

This candidate source-compiles Networks 1.0.68 into the single experimental
Unified artifact. The real Java 25 build, combined ShadowJar, source boundary
checks and archive mutation gates passed locally. A subsequent Paper 26.3
boot registered **287 Networks items**, with 287 enabled, four of four
sentinels, no duplicate IDs and no registry identity conflicts. The same boot
retained IE2's 248 items and 88 mob-card recipes.

The initial local strict native harness failed on PaperVersionFetcher's external
HTTP/proxy error and produced no passing receipt. That failed attempt remains
failed. A later **exact-head hosted Paper 26.3 boot/restart passed** at
`b9cabfd19f99a44109cd04e79847975ec07a6260`, with all 12 candidate checks green.
Its actual receipt is retained under
`integration/evidence/networks-paper-26.3-bootstrap.json`.

The manifest now records **5 experimental integrations / 43 eligible,
0 fully runtime-validated, 38 pending integrations**. Real saved-item/machine
round-trips, player-policy behavior, anti-dupe, forced-crash recovery, Purpur and
Folia qualification remain pending. Normal artifacts retain
`folia-supported: false`.

| Source input | Exact pin |
| --- | --- |
| Slimefun Legacy | `f04d8077f496b5cc5e9f76bda4f8d47b5040a7c8` |
| InfinityExpansion2 | `5ef7e82dc745f0e27bfc33717ab55e012e9ce567` |
| Networks | `9757e25a9e7f63588c7d94813dd02323bf3054d9` |

The runtime delta was developed from Unified
`21b98f232c95f3e5dbe47721e7db64571ecf8d6e`. Publication must apply this delta
to the current main and run its own exact-head CI. The preceding source-only
milestone remains documented in `2026-12-02-networks-source.md`.

## Identity, resources and ownership

The original `io.github.sefiraat.networks.Networks` entrypoint becomes a
`SlimefunAddon`/`AutoCloseable` facade backed by the existing Slimefun
JavaPlugin. `UnifiedNetworks` stores its close handle before invoking enable,
so a partially started SQL worker cannot become invisible to shared-host
shutdown. The existing player-policy ID is **`networks`**; the source manifest
and provenance slug remains **`networksexp`**. There is no second policy entry
or standalone plugin descriptor.

The facade retains `Networks`, version `1.0.68`, `plugins/Networks`, original
packages, item IDs, `networks` and `networks-changed` persistent keys, source
headers and contributor attribution. Resources live under
`unified/addons/networksexp/`; original resource bytes are preserved, with the
historical descriptor named `upstream-plugin.yml`. Existing module YAML is
parsed before applying defaults, module configuration is written separately
from core configuration, and namespace adapters preserve Bukkit's historical
`Locale.ROOT` lowercase normalization. An installed standalone Networks
provider or pre-existing historical item-ID collision fails before module
workers and registrations start.

Tasks, listeners, command handlers, Guide options, chat requests, HUD handlers
and the three doctor service providers have module-owned cleanup. Cleanup
does not call host-wide task, listener or service cancellation. The scheduler
publishes task handles under the same lock used by callbacks and prunes
completed handles. Optional provider refresh handles late enable/disable;
runtime compatibility with every optional provider remains unqualified.

Shutdown stops producers, persists the module's ID/config, checkpoints amount
changes while the queue accepts work, drains the SQL worker, checks reported
save failures, checkpoints again after the worker stops, and then closes the
database and clears runtime references. A surviving worker or persistence
failure retains the data/context and makes the shared host stop before
tearing down IE2/core storage. Existing database, WAL, journal, template and
backup paths and formats remain unchanged. Queue drain alone is not treated
as proof that SQL operations succeeded.

Embedded IE2 ownership compares the exact IE2 `SlimefunAddon` facade. The
narrow IE1 adaptation uses Networks' existing internal legacy-link classes
and reflective transport path; it does not add substitute implementations or
apply the standalone global IE1 relocation to IE2.

## Player policy boundaries

The overlay applies the existing Unified player checks to the actual manual
craft output after event callbacks, before input/energy commits. Automation
is unchanged. The storage upgrade table additionally snapshots its input
independently of the mutable event, revalidates exact inputs and bound IDs,
rejects invalid output, and re-reads output-slot capacity before changing or
queuing saved capacity. No later capacity rejection occurs after that upgrade
commit begins.

Custom recipe, type, usage and cached Guide paths filter a per-player view
before pagination and recheck clicked items. Cached shared item lists and
physical machine/storage inventories are not filtered. These source guards
are not a substitute for interactive Guide/crafting and third-party recipe
handler validation.

## Runtime packaging and provenance

The isolated `:unifiedNetworksCompile` child compiles 375 pinned upstream
Java files plus seven Unified helper files into **540 Java 25 class files**.
The root ShadowJar consumes the child's actual output, not its optional API
configurations. Checksum-pinned inverse-relocated API views remain child
javac inputs only. The root receives one original, non-transitive SefiLib
0.2.6 runtime JAR; the child excludes that original from its imported root
runtime view and compiles against its reviewed derived view. Existing shared
Kotlin, Dough, bStats and MorePersistentDataTypes dependencies are reused.

Networks and SefiLib's GPLv3 text, source links, binary digests and attribution
remain in `licenses/networksexp/`. The runtime modification notice is
`RUNTIME-NOTICE.md`. Original SefiLib binary SHA-256 is
`2f3c4d7c530504321462ccc4c710040b8db22a4564ed9c164248484fdee426c3`.
The archive verifier checks the complete compiled module class inventory,
resources, exact source/compile receipts, original SefiLib class inventory,
licenses and facade superclass, and rejects optional implementation leakage.

The local assembled candidate, `Unified-0.6.0-experimental`, has SHA-256
**`020a41f171a823a70225c0a988734e0e6435e87f5edb4996a4a4a08e0f4ffed7`**
and size 18,029,204 bytes. Its source receipt SHA-256 is
`c0b0694c56b4f21012b354149d7a997ad0bde7d39b33823c70febc35c5c248b4`;
its successful child compile receipt SHA-256 is
`cb5b3fa1e7cfc41274fd09a4b22658121e34d38d99b3f6792ad439a6ee71abc7`.
Those receipts describe source/compiler observations, not native registration.

## Registration census and historical IDs

`networks doctor status` reports the exact facade-owned registry identity,
enabled count, player-policy flags, four canonical sentinels, and a sorted
item-ID digest. It also reports the count and digest of the loaded worlds'
namespaced keys and Bukkit UUIDs without loading chunks or altering storage.
The sentinels are `NTW_CONTROLLER`, `NTW_MONITOR`,
`NTW_QUANTUM_STORAGE_1` and `NTW_EXPANSION_CARGO_STORAGE_UNIT_1`.

The observed 287-ID digest was
`bef58a5cb42c2a1781cdbd6a5bbbb0eaff5c2b379924cdfb6d4a605e02d766e9`.
The actual `plugins/Slimefun/Items.yml` contained the same 287 `NTW_*` IDs
and reproduced that digest. Compared with the pinned 289-line historical
collision baseline, there were no additional IDs and exactly two absent IDs:

| Historical ID | Exact pinned-source explanation |
| --- | --- |
| `NTW_EXPANSION_LINKER_GRID` | `SupportedPluginManager` initializes `LogitechIntegration` only when LogiTech is enabled; that integration performs the item's registration. No LogiTech provider was installed in this boot. |
| `NTW_EXPANSION_WORLD_EDIT_AXE` | The identifier exists in the historical collision baseline and English language resource, but no Java definition or registration exists in this source pin. This checkpoint makes no claim about when or why it became historical. |

Primary source: pinned [provider check and deferred initialization](https://github.com/wickidcow/SF_NetworksExp/blob/9757e25a9e7f63588c7d94813dd02323bf3054d9/src/main/java/io/github/sefiraat/networks/managers/SupportedPluginManager.java),
[Linker Grid registration](https://github.com/wickidcow/SF_NetworksExp/blob/9757e25a9e7f63588c7d94813dd02323bf3054d9/src/main/java/com/balugaq/netex/integrations/logitech/LogitechIntegration.java),
[historical item IDs](https://github.com/wickidcow/SF_NetworksExp/blob/9757e25a9e7f63588c7d94813dd02323bf3054d9/compatibility/item-ids-2.1.111.txt)
and [English language resource](https://github.com/wickidcow/SF_NetworksExp/blob/9757e25a9e7f63588c7d94813dd02323bf3054d9/src/main/resources/lang/en-US.yml).

The native observation also showed three loaded world identities, core
`READY`/`RUNNING`, and healthy IE2 ownership and recipes. The external Paper
version-fetch error prevents treating that local boot as a passing harness run.
The later successful hosted receipt below is separate evidence.

## Verification

The existing Networks source-staging suite passed **12 tests**. The new
runtime boundary suite passed **6 tests**, covering guarded source/Gradle
mutation, descriptor replacement, missing receipt guards and symlinks.
Eight generated-source regression cases passed against the actual combined
staged tree, including facade identity, scoped service cleanup, retained
worker context, own config persistence and the upgrade-table commit boundary.

The actual combined assembler compiled and built the JAR, passed the existing
Unified/IE2 archive gates and Kotlin service mutation cases, then passed the
Networks verifier and **9 damaged-archive rejection cases**. Those mutations
cover a missing class, changed resource, wrong pin, missing GPL license,
second descriptor, optional-provider implementation leakage, a JavaPlugin
facade superclass, altered source receipt and altered SefiLib receipt.

Reproduce the local source checks with:

```sh
python3 -m unittest discover -s tests -p test_networks_compile_probe.py -v
python3 -m unittest discover -s tests -p test_networks_runtime_boundaries.py -v
```

Build with Java 25 using `bash scripts/assemble_unified.sh`.
`UNIFIED_GRADLE_BIN` can select an installed Gradle when the wrapper cache is
unavailable. The assembler runs the generated-source regressions and archive
mutation gates before publishing `build/output/SlimefunUnified.jar`. The
independent native registration/restart workflow must pass on the published
candidate before a separate evidence-backed manifest promotion.

## Publication and current-main reconciliation

Runtime PR [#82](https://github.com/wickidcow/SlimefunUnified/pull/82) began at
`1a4a66e21bff3bdd8035062fdb62d9f9b6c1b4b3`. Its first hosted compile/assembly
attempts encountered Maven Central HTTP 429 and Paper repository HTTP 502
dependency errors; these are failed attempts, not native evidence.

MobDrops source-only PR [#80](https://github.com/wickidcow/SlimefunUnified/pull/80)
was merged as `981fef93eb990e0d11ea047e20c336ce0a66bcf4` after all nine checks
passed on `29da37e2949fa7c9ed7cc1729dab0dfd3a3eeb39`. The Networks candidate
now retains that complete source/compiler milestone and its manifest tests,
alongside the independent Networks native-promotion gate. MobDrops remains
unregistered and is not counted as integrated.

Separately owned draft PR #81 also adapts Networks Doctor providers and keys
in the source-only staging layer. This runtime already handles those paths,
including historical Locale.ROOT key normalization. The two anchored
transformation layers must not be combined without explicit reconciliation;
#81's branch is not edited by this implementation worker.

## First successful combined hosted receipt

All 12 checks passed on exact head
`b9cabfd19f99a44109cd04e79847975ec07a6260`, including source compilation,
shared-JAR assembly, ledger/policy checks and both native suites. Push
[run 46951987401](https://github.com/wickidcow/SlimefunUnified/actions/runs/46951987401)
produced the tested JAR SHA-256
`d1af07dc3ea5209222b0ee332d6b3c8c18f041d5f8b09f1fa87953154ffe1a67`.
The JAR artifact is `15643218876`; native evidence is `15645546271`. Both ZIP
digests were verified before their receipts were retained. Source and compiled
Networks receipt hashes match the actual locally reviewed runtime source.

The two native phases had identical 287-item Networks and 248-item IE2 census
digests, 88 mob-card recipes, four sentinels for each facade, no identity
conflicts and the same three loaded world UUIDs. Both modules' access-policy
flags were false on restart without unloading either module. SQLite quick_check
returned `ok`; schema, row counts, database bytes and historical config bytes
were unchanged. Storage tables were empty apart from two Environment rows, so
this is **not** a populated drawer, machine or migration round-trip claim.

The existing source-only milestone is retained separately in the module's
`source_compile_milestone` field. Platform qualification remains UNTESTED for
full gameplay on Paper/Purpur/Folia, with `runtime_qualified: false` and no
stable-release authorization. Further commits require their own exact-head
checks; this first-passing receipt must not be relabeled as a later revision.

## Populated storage and world restart slice

A fresh isolated Paper 26.3 build 273 two-boot run of the same actual hosted
`b9cabfd19f99a44109cd04e79847975ec07a6260` JAR passed
`PAPER_NETWORKS_STORAGE_WORLD_ROUNDTRIP_PASSED`. The complete unmodified
receipt is `test-probes/networks/evidence/paper-26.3-storage-roundtrip.json`
(SHA-256 `b374c1b3e9cc69df37f35b8d5ca1b3fcb8ec47320d94fd116fcead7d79879dc6`).
The accompanying checkpoint binds compiler inputs, helper and harness hashes,
original logs and the exact candidate artifact; earlier failed receipts are
preserved alongside the passing run.

The test creates a real placed drawer through the core and Networks APIs,
debits four physical chest stacks into three identities with quantities
67/19/11, and refuses both a failed-source debit and a reentrant second debit.
A normal restart with both Networks policy flags false preserves the world,
block/container/owner identities, capacities, all 97 stored items, each of 27
chest slots and exact historical SQLite template payloads/counters. Live Paper
ItemStack/isSimilar/ItemMeta equality and complete typed NBT agree.

Two earlier runs failed on raw serialized byte equality: only NBT compound
entry order changed in a bound drawer item's PDC. The corrected comparison
ignores only compound ordering/encoding, preserving types and all values, list
order and array bytes. A copied-fixture diagnostic retained its failure after
Paper's asynchronous startup update lookup timed out. The fresh successful run
passed the original strict log/drain gate; no runtime code or error suppression
was used to obtain it. Nine focused rejection tests pass.

This is an API transaction and normal persistence slice, not player placement
or break, full automation/anti-dupe, crash recovery, existing-world migration
or cross-platform scheduler qualification. Manifest count remains 5/43
experimental, full runtime-qualified count remains 0, and all full-platform
target states remain UNTESTED.

## Bounded CI dependency recovery

At candidate `d357bf0cb7b0379fc4f6a775772265ce829255ed`, the PR assembly and
both native jobs passed, but push assembly first failed with MavenCentral
HTTP429 and its retry failed with Paper API module HTTP502. Those failures
remain failures for that exact head. The same two download errors also
appeared in the new MobDrops candidate's shared build/source-probe jobs.

The shared assembler and Networks/MobDrops source probes now wrap only their
Gradle subprocess with a conservative dependency HTTP retry helper. It permits
three total attempts with 5/10-second backoff only for fully recognized
dependency-resolution GET/HEAD cause chains ending in HTTP429/500/502/503/504.
Compiler, test, checksum/provenance, mixed or unknown causes and socket errors
return the actual child failure immediately. All original stage, compiler,
archive and native gates remain mandatory; the helper never accepts an artifact.
Every raw attempt log is retained and uploaded, including failed attempts that
preceded a successful retry.

Twenty-three focused tests passed, including actual subprocess status/streaming
and argument preservation, bounded attempts, immutable separate logs and
negative mixed-failure cases. The observed raw 429, cache-wrapped502 and
plugin-labelled Kotlin-task502 cause sections were additionally checked against
the classifier. Source, storage and ledger checks remain separate from this
transport repair. The resulting new head must pass its own complete CI before
merge.
