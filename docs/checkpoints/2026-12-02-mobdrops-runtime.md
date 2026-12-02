# MobDrops source/runtime adapter checkpoint — December 2, 2026

## Scope and coordination

Base: Unified main `9ddb9da03cf7d6ab852e6c22d54a14bb33c03054`, after PR78.
IE2's completed source integration and native Paper receipt remain preserved.
Networks runtime is the higher-priority concurrent implementation; Supreme PR79
has an independent owner and was left untouched. MobDrops preparatory PRs are
already merged, including the immutable snapshot store and exact-source gate.
This branch reuses that work instead of recreating it. Only Unified files change.

## Exact source and behavior

- Source: `wickidcow/SF_MobDrops` at
  `8943594f006a443ce8a77113f76709c871d03697`, tree
  `60b601bd7e116f9cfecde2fefa8438bb26103cb2`; version 1.0.4.
- License: MIT, Copyright (c) 2020 Daniel Walsh. The complete pinned license is
  included, with all seven Java files and both resources accounted for by Git
  blob and SHA-256. Sources and provenance remain read-only inputs.
- Constants, Guis, Drop and MobDrop remain byte-identical. The entrypoint becomes
  a shared-host facade; Config and the reload command receive narrow snapshot
  publication adaptations. All three changed files are explicitly disclosed in
  `licenses/mobdrops/NOTICE.md`.
- No new runtime dependency. The standalone bStats ID11950 startup is omitted as
  an explicit shared-host telemetry adaptation; the core owns existing bStats.
  Upstream's older provided APIs and MockBukkit target are archival metadata only.
- Historical `SFMobDrops` identity, `plugins/SFMobDrops/config.yml`, original
  command labels/aliases and OP-default `sfmobdrops.admin` permission remain.
  Original valid drop schemas, configured item IDs, entity/name/PDC matching,
  deduplication, chance comparison, cloned items, amounts and world checks remain.
- A malformed or invalid reload retains the entire previous immutable snapshot;
  nonfinite probabilities are rejected. An explicit valid empty table clears it.
  An omitted table retains the original JavaPlugin default fallback in memory;
  operator settings and historical configuration bytes are not rewritten.
  Enable and close share one lifecycle monitor, preventing shutdown from being
  overtaken by later listener/command registration in an in-flight enable.
  Shutdown unregisters only module-owned listeners/commands/permission before
  clearing the snapshot. It never cancels or unregisters shared-host facilities.
- Guide visibility and player manual-crafting flags do not gate deaths or drops.
  MobDrops defines listeners/drop tables, not its own Slimefun items; its native
  census must not be counted as an item registry count.

## Verification actually completed

- 35 Python MobDrops preflight/staging tests passed, including destination
  collisions, directory/casefold conflicts, symlink rejection, anchor drift,
  unchanged-source preservation, complete license preservation and second-stage
  refusal. All validation precedes destination writes.
- The always-running staged-input gate checks the exact owned Java, resource and
  provenance inventories, rejects extra files and symlinks, and hashes the shared
  snapshot even when an identical existing copy was reused. It runs before
  compilation/cache reuse and is required by receipt generation; the receipt
  also rechecks input hashes after the Java tests.
- Actual pinned core, IE2 and all seven MobDrops Java sources compiled with
  JDK25 / Gradle9.8.2 against Paper API `26.3.build.273-stable`. This uses the shared
  source set rather than a standalone Slimefun or MobDrops JAR.
- Real adapted Config/Drop/MobDrop/DropSnapshotStore tests ran against that Paper
  API without an older MockBukkit server. They cover valid legacy/current schemas,
  original item/name/PDC identities, duplicate values, immutable nested rules,
  failed reload retention, malformed YAML, NaN/infinite chances, bad amounts/IDs,
  omitted-table default fallback versus explicit-empty tables, retention of
  operator settings/file bytes, and captured snapshots during clear.
- The first Gradle invocation compiled and passed tests but exited unsuccessfully
  while saving the inherited configuration cache. The probe now explicitly uses
  `--no-configuration-cache`. After review fixes, a separate fresh exact-pin
  checkout reran compileKotlin, compileJava and all real parser tests successfully
  (exit0, 1m37s; 18 staged inputs verified). The durable receipts below are from
  that final successful run, not the earlier candidate. A failed probe exit
  invalidates its successful-task receipt so later Gradle errors cannot leave a
  misleading success record.
- Source-path owner-exclusion gate passed. No excluded addon input, class, asset,
  implementation or optional compile artifact was imported.
- Exact source and successful compiler receipts are preserved in
  [`mobdrops-20261202/source-receipt.json`](mobdrops-20261202/source-receipt.json)
  and [`mobdrops-20261202/compile-receipt.json`](mobdrops-20261202/compile-receipt.json).
  These are local compile evidence; they do not claim a GitHub check or native
  server run. The dedicated workflow must pass on the published candidate head.

## Integration boundary and next step

MobDrops remains **pending**: the branch stages and genuinely compiles its source
and implements its host facade, but does not yet wire the main assembler/startup
or claim native registration. No plugin artifact was built or distributed.
Main's recorded counts remain **4 experimental integrations /43 eligible,
0 fully runtime-qualified,39 pending** at this base. No count changes occur here.

The common-wiring owner must add the `mobdrops` catalog row (MobDrops; Daniel
Walsh / WalshyDev; maintained by wickidcow), invoke the stager after IE2's source
preparation, call `SfMobDrops.start(this)` after shared runtime/item startup, and
add its scoped `SfMobDrops::stop` shutdown step. The stager copies the exact
existing DropSnapshotStore only if absent or verifies an identical preexisting
copy. Command registration is host-owned and does not need a second descriptor.

Then build the single experimental artifact, validate actual listener/command/
drop-table registration through `/mobdrops diagnostics`, and perform real death,
valid/invalid reload, policy independence, shutdown/restart and historical-config
round-trips. Full Paper/Purpur and available matching Folia26.3+ gameplay,
anti-dupe, persistence and scheduler-safety gates remain outstanding. This
compiler milestone provides no production or stable-release qualification.
