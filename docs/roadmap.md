# Roadmap

## Phase 0 — completed
- [x] Separate SlimefunUnified GitHub repository and independent development policy.
- [x] Two independent owner-facing rules: hide in player Guide; deny ordinary-player manual crafting.
- [x] Pure Java module/item policy engine, tests and GPLv3 license alignment.

## Phase 1 — source-pinned core & classic Guide prototype
- [x] Exact-source Slimefun Legacy core build, reproducible provenance.
- [x] First OP-only classic Guide Server Management menu.
- [x] Persistent YAML flags, atomic save, owner bypass, initial Guide and crafting hooks.
- [x] Core-only prototype compiled and JAR entries verified.
- [ ] Comprehensive Guide/JEG, Flex groups, bookmarks, usages, crafting-path controls.
- [ ] Item-by-item owner menu, confirmations and audit logs.
- [ ] Live server smoke tests, old data round-trips and anti-duplication.

## Phase 2 — individually credited embedded addons
- [x] Identify compact MIT-licensed ExtraHeads as first proof-of-concept.
- [x] Source-pin ExtraHeads; implement shared JavaPlugin / distinct SlimefunAddon adapter.
- [x] Verify exact-source core+ExtraHeads compilation, JAR contents, original MIT notice and Java policy tests (CI only).
- [ ] Test old ExtraHeads config, item namespace, head drops and existing world upgrade/rollback.
- [ ] Verify external standalone plugin collision handling and multi-world/region safety.
- [x] Compile second addon SoulJars from exact source while retaining historical jar IDs and separate creator/license records (prototype only).
- [x] Integrate SlimyTreeTaps source-pinned module prototype, preserving original MIT notice and historical namespaces (compile-only, requires passing PR-head CI).
- [x] Compile and register InfinityExpansion2, Networks and MobDrops in the same source-built JAR; retain their actual Paper 26.3 bootstrap/restart receipts and separate narrow runtime evidence.
- [ ] Integrate additional maintainable modules one by one with license and data audits.
- [ ] Finish JEG integration and shared runtime/performance services before publishing stable binaries.

## Phase 3 — release quality
- [ ] Real Paper/Purpur 26.3+ server startup/restart tests with existing data migrated from historical installations; no older server runtime targets.
- [ ] Storage conservation, duplication prevention, old-item compatibility.
- [ ] Same-factory TPS A/B comparison vs independent addons.
- [ ] **Full Folia parity is required**, not optional: verify each integrated addon and the core with Folia-owned region/entity/global/async scheduling; detect cross-region shared-state, automation, cargo and world-save hazards.
- [ ] Paper, Purpur and available matching Folia 26.3+ boot/restart/world-data round-trips with region/thread ownership, anti-dupe and scheduler-safety checks before any stable release.
- [ ] Leaf compatibility exploration and verified one-JAR reproducibility (separate from mandatory Folia certification).

**6/43 eligible addons are compiled and registered experimental integrations: ExtraHeads, SoulJars, SlimyTreeTaps, InfinityExpansion2, Networks and MobDrops. Another 37 eligible integrations remain; all 43 still require complete runtime qualification. MagicExpansion remains excluded by owner. No stable or production-ready release is qualified.**
