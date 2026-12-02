# MobDrops source and shared-host modifications

MobDrops was created by Daniel Walsh (WalshyDev) and is maintained in
[`wickidcow/SF_MobDrops`](https://github.com/wickidcow/SF_MobDrops). The exact
reviewed source is `8943594f006a443ce8a77113f76709c871d03697` (version 1.0.4).
The full MIT license and Copyright (c) 2020 Daniel Walsh are preserved in
`COPYING-MIT.txt`; staged artifacts retain the same complete text as `COPYING-MIT`.

The stager reads all seven Java sources from this exact pin and verifies every
selected Git blob. Constants, GUI behavior, Drop and MobDrop value objects remain
byte-identical. Three Java files have explicit shared-host modifications:

- `SfMobDrops`: replace the separate JavaPlugin with a SlimefunAddon facade;
  retain the historical `SFMobDrops` identity and `plugins/SFMobDrops/config.yml`;
  own exactly two listeners, original command labels and the OP-default admin
  permission; preserve the upstream entity/name/PDC matching, deduplication,
  probability comparison, item cloning, amounts and per-world disabled checks.
  Use Unified's existing immutable snapshot store for event/reload publication
  and remove only module-owned registrations before clearing it on shutdown.
- `Config`: parse a candidate FileConfiguration and Logger instead of a separate
  JavaPlugin, rejecting the entire candidate on invalid entries or nonfinite
  chances so a failed reload retains the prior complete rule snapshot. Valid
  legacy and current configuration formats retain their upstream behavior.
- `MobDropsCommand`: perform one transactional reload and report a rejected
  candidate without discarding the currently active rules. Original admin
  permission, command names, aliases, list UI and valid reload message remain.

Standalone bStats startup (plugin ID 11950) is omitted as a shared-host telemetry
adaptation: the host already owns bStats 3.2.1 and its metrics lifecycle. There is
no additional runtime dependency. Upstream's provided Slimefun/Paper APIs resolve
to the actual shared source outputs and Paper 26.3 API. The standalone POM,
README and plugin descriptor are retained only as source provenance, not as old
runtime targets or an additional plugin descriptor. Its older MockBukkit test
dependency is not imported or used as 26.3 runtime evidence.

MobDrops adds configurable drop listeners, not its own Slimefun item IDs. The
configured IDs continue to resolve through the shared Slimefun registry. Guide
and ordinary-player crafting flags do not gate mob deaths, configured drops,
existing items, or automation. A native listener/command/drop-table census must
be reported separately from item counts. Compilation alone does not establish
host registration, gameplay validity, migration safety or Folia safety.
