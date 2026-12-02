# SlimefunUnified

**Experimental single-JAR Slimefun edition built independently from [Slimefun Legacy](https://github.com/wickidcow/Slimefun-Legacy).**

Slimefun Legacy remains actively developed in its own repository. This project **reads pinned source commits** and applies Unified-specific overlays in disposable build workspaces. It never pushes to or changes Legacy or the standalone addon repositories.

## Goal: one JAR, individually credited modules

One `SlimefunUnified.jar` will eventually contain Slimefun and the maintained addon modules. **All bundled code stays loaded and functional.** Server owners can separately hide an addon's items from regular players in the Guide and deny non-OPs manual crafting. OPs retain access; existing machines, inventories, storage, drops and automation are unaffected.

The OP-only **Server Management** screen appears in the classic Slimefun Guide's Settings & Info menu. Each addon retains its name, credits and separate original/maintained source links. The maintained JustEnoughGuide UI requires later integration.

**Scope exception:** Per the server owner's request, **MagicExpansion (`SF_MagicExpansion`) will not be bundled**. The historical addon matrix has 44 entries, but Unified's eligible target is **43**. All other eligible addon candidates remain in scope.

## Platform compatibility target — not yet certified

Minimum supported Minecraft server version: **26.3**. Historical item and world data migration remains in scope; older server runtime support does not.

**The final combined JAR must support Paper, Purpur, and Folia.** Combining plugins reduces separate-JAR integration/API clashes, but does not make block, entity, machine, cargo, or shared-data access automatically safe on Folia's parallel ticking regions. Platform validation is required for the core **and every integrated module**.

The pinned Legacy core currently declares `folia-supported: true`; that flag is **not inherited as a compatibility claim** by default. The Unified overlay changes it to `folia-supported: false` in normal experimental artifacts. For isolated, backed-up Folia evaluation builds only, set `UNIFIED_FOLIA_EXPERIMENTAL=1` when invoking `scripts/assemble_unified.sh`. This explicitly enables the test descriptor flag; it does **not** establish gameplay safety, a stable release, or permission to deploy it to a production server. The final JAR verifier checks the selected mode. See [Folia validation gates](docs/folia-compatibility.md).

## Current experimental content

| Component | Status |
| --- | --- |
| Slimefun Legacy core | Source-pinned, bundled into one JAR |
| ExtraHeads | Source-pinned integrated addon prototype (MIT, original credits retained) |
| SoulJars | Source-pinned integrated addon prototype (GPLv3, original credits retained) |
| SlimyTreeTaps | Third source-pinned prototype module (MIT original license; GPLv3 maintained modifications) |
| InfinityExpansion2 | Source-pinned experimental integration; Paper and Purpur 26.3 registration and clean restart verified; gameplay qualification pending |
| Networks Legacy | Source-pinned experimental integration; Paper 26.3 registration, policy-disabled restart, world UUID and empty database preservation verified; gameplay qualification pending |
| MobDrops | Source-pinned experimental integration; real Paper 26.3 deaths, atomic reloads and policy-disabled restart verified; gameplay qualification pending |
| FluffyMachines, Supreme, JEG and other addons | Not yet integrated; listed as unavailable candidates |

- Java access policy engine with module and individual-item flags and executable self-tests.
- Slimefun classic Guide OP Settings entry and source-pinned source overlays.
- Atomic `plugins/Slimefun/UnifiedModules.yml` with independent Guide-visible / player-crafting toggles and OP bypass.
- Initial classic Guide item list, search, detail filtering and manual crafting interceptors for multiblock, altar and workbench event paths.
- ExtraHeads historical item IDs, mob textures, `extraheads` namespace and prior `plugins/ExtraHeads/config.yml` preserved through a single-plugin facade; separate standalone ExtraHeads JAR detection.
- SoulJars original soul-collection and spawner recipes, `souljars` recipe/category namespaces, historical config path and preexisting entity item-ID aliases preserved by a separate addon facade.
- SlimyTreeTaps original tap tools, resin/rubber factory, resin extractor, amber, and magical mirror classes are sourced into the same JAR, retaining the original historical `slimytreetaps` persistent keys and `plugins/SlimyTreeTaps/config.yml` path.
- GPLv3 for Unified source and original MIT copyright/license notices carried inside the JAR for ExtraHeads and SlimyTreeTaps.

## Major limitations

**This is experimental, NOT production-ready.** The combined JAR has passed a Paper 26.3 boot and clean restart with IE2, Networks and MobDrops registered. Comprehensive saved-item/machine world round-trips, migration/rollback, native player permissions/crafting, automation, anti-dupe, Purpur and Folia scheduler safety still require validation. ExtraHeads, SoulJars, SlimyTreeTaps, InfinityExpansion2, Networks and MobDrops are integrated source modules. JEG and other addon-specific Guide/crafting paths remain incomplete. Hidden item discovery through alternative plugins and existing inventories remains possible; this toggle is not an item security boundary.

The plugin retains the internal Bukkit name `Slimefun` for legacy compatibility. Never install it next to the original Slimefun Legacy plugin. Only test it on a **backed-up, disposable server copy**.

## Building / testing

```bash
# Pure Java policy tests: Java 25
bash scripts/test.sh

# Single JAR from pinned core and addon source: Java 25 / Gradle / network required
bash scripts/assemble_unified.sh
```

CI uploads a time-limited **experimental artifact only after compilation and validation**; no stable release is authorized without live safety evidence. See [pinned source integration](docs/core-source-integration.md), [first addon](docs/first-addon-extraheads.md), [roadmap](docs/roadmap.md), [creator credits](docs/credits-and-licenses.md).

This community project is not an official Minecraft/Slimefun release and is not approved or affiliated with Mojang or Microsoft.

## Verified IE2 source integration (2026-12-02)

PR [#76](https://github.com/wickidcow/SlimefunUnified/pull/76) adds source-pinned
InfinityExpansion2 to the shared-host assembler, with separate Guide/manual-crafting
policy, original data paths and identity, and complete dependency notices.
The candidate output is `SlimefunUnified.jar`; its descriptor requires Minecraft
26.3+, and it is explicitly experimental.

The manifest records **6 integrated experimental addons out of 43 eligible,
0 fully runtime-validated**, and **37 eligible integrations still pending**.
The owner-excluded historical module contributes to neither count.

The first successful native receipt is for exact revision
`1de2b9598b7583d69059601dadb865c5737c9488`: **248 IE2 items and 88 mob-card recipes**
remained registered across a clean Paper 26.3 build 273 restart, with both
Guide visibility and player crafting flags disabled on the second boot.
This is registration evidence, not gameplay or data-migration certification.
See the [durable receipt](integration/evidence/ie2-paper-26.3-bootstrap.json),
[assembly/native CI](https://github.com/wickidcow/SlimefunUnified/actions/runs/46934557136)
and [mixed-source CI](https://github.com/wickidcow/SlimefunUnified/actions/runs/46934557144).
See the [implementation checkpoint](docs/checkpoints/2026-12-02-ie2-shared-host.md)
for source/license pins, exact-head CI requirements and remaining native gates.
Purpur 26.3 and matching Folia 26.3 builds are available and remain unqualified.
The separate [Purpur bootstrap checkpoint](docs/checkpoints/2026-12-02-ie2-purpur-bootstrap.md)
records actual local boots of main `55d5c5177730e00bc7156f079566deed73897ddf`
on official Purpur 26.3 build 2661: 248 IE2 items, 88 mob-card recipes and all
three world UUIDs survived restart with both policy flags false. Its original
receipt and unfiltered logs are retained with the tested product and server
hashes. CI also exercises each new assembled candidate on this exact Purpur
target. Bootstrap coverage does not complete saved-item/machine migration,
player crafting, automation, anti-dupe or scheduler qualification.
The separate [IE2 storage/world checkpoint](docs/checkpoints/2026-12-02-ie2-item-world-roundtrip.md)
records actual main `1a5cd060f709a404ddeaec581418eb9e9e5d3d48` on Paper 26.3
build 273. Its real storage ticker conserved **101 items: 64 physical output +
37 stored**, with the input empty. After clean restart, the historical IDs,
world UUID, core ledger, full item names/lore/PDC and all 27 physical chest slots
matched, while both player-policy flags remained false. The original three
failed attempts and successful raw evidence are preserved. A separate CI job
requires this narrow scenario against each workflow's own assembled product;
this does not complete player, migration, other-machine, anti-dupe or
Purpur/Folia storage and scheduler qualification.

Next source-integration priority: Supreme, with its active branch ownership respected.

## Verified Networks source integration (2026-12-02)

PR [#82](https://github.com/wickidcow/SlimefunUnified/pull/82) adds Networks
1.0.68 from exact source `9757e25a9e7f63588c7d94813dd02323bf3054d9` to the
same JAR. Its own facade preserves the `networks` player-policy ID, historical
item/namespace identities, `plugins/Networks` config and SQLite data, scoped
shutdown and GPLv3/SefiLib notices. Optional API views are compiler inputs only.

The first successful combined native receipt is for
`b9cabfd19f99a44109cd04e79847975ec07a6260`: **287 Networks items, 248 IE2 items
and 88 mob-card recipes** remained registered and enabled after a clean Paper
26.3 build 273 restart with both modules' Guide and manual-crafting flags false.
Three loaded world UUIDs, the empty Networks storage tables and original config
bytes were unchanged. This does not establish real stored-item/machine migration,
interactive player-policy behavior, anti-dupe or Folia safety.

See the [durable combined receipt](integration/evidence/networks-paper-26.3-bootstrap.json),
[assembly/native CI](https://github.com/wickidcow/SlimefunUnified/actions/runs/46951987401)
and [runtime checkpoint](docs/checkpoints/2026-12-02-networks-runtime.md).

The separate [Networks populated-storage receipt](test-probes/networks/evidence/paper-26.3-storage-roundtrip.json)
records a fresh Paper 26.3 normal restart with a real drawer, 97 stored items in
three identities, all 27 chest slots and original SQLite template payloads
preserved. Refused and reentrant verified-source deposits were rejected. Both
policy flags were false after restart. This narrow API test does not qualify
player placement/break, full automation/anti-dupe, crash recovery, existing-world
migration, Purpur or Folia; full runtime qualification remains zero.

## Verified MobDrops source integration (2026-12-02)

PR [#83](https://github.com/wickidcow/SlimefunUnified/pull/83) compiles all seven
MobDrops sources from `8943594f006a443ce8a77113f76709c871d03697` into the same
JAR and activates the SFMobDrops 1.0.4 facade. Daniel Walsh / WalshyDev's MIT
license, original resources, command aliases and historical
`plugins/SFMobDrops/config.yml` remain preserved. There is no nested addon JAR
or test observer in the product.

The first preserved hosted native receipt tested PR merge revision
`051d886b84671873466eb7b0c7a8b68d751e65ea` in
[run 46960232624](https://github.com/wickidcow/SlimefunUnified/actions/runs/46960232624).
It covers six suites and twelve distinct real entity deaths, exact configured
drops, rejected matches, invalid/empty/legacy/restored configuration reloads,
and a clean same-world restart. Both access-policy flags were false on restart
while the two module listeners and four historical command labels stayed bound.
Configuration bytes and world UUID were unchanged.

See the [durable receipt](integration/evidence/mobdrops-paper-26.3-bootstrap.json)
and [activation checkpoint](docs/checkpoints/2026-12-02-mobdrops-activation.md).
The earlier shutdown failure remains recorded separately; its actual Paper
Brigadier command-removal defect was repaired before this passing run. This
evidence does not qualify player Guide/crafting UI, OP bypass, full migration,
automation, comprehensive anti-dupe, Purpur or Folia scheduler safety. Each new
candidate must still pass its own compilation, archive and native checks.
