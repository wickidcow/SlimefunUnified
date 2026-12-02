# IE2 real-storage/world probe checkpoint — 2026-12-02

Base: Unified main `765c7d6cf0688094cb9eb303139c59fb529de56c` (PR #88).
Independent branch: `test/ie2-item-world-roundtrip-20261202`.
Live main subsequently advanced through PR #90; no shared runtime/workflow,
manifest, existing native harness, or other worker branch was edited here.

## Implemented

- Separate Paper 26.3/Java 25 observer under `test-probes/ie2-storage`, standalone
  runner `scripts/native_ie2_storage_smoke.py`, and nine receipt rejection tests.
- Real registered `IE_STORAGE_UNIT_1` via public core block creation, real ticker
  input/output, exact 101-item conservation (64 output + 37 stored), metadata-rich
  genuine registered IE2 items, all 27 chest slots and original world identity.
- Both IE2 player-policy flags false throughout; module still bound. This checks
  automatic storage behavior under those flags, not manual-player enforcement.
- Clean restart, persisted core ledger, immutable expectations, complete typed
  item metadata comparisons, original raw encodings and strict errors/drains.
- Exact server/API/source hashes and explicit `runtime_qualified: false`.

Source inspected read-only: IE2
`5ef7e82dc745f0e27bfc33717ab55e012e9ce567`, core
`f04d8077f496b5cc5e9f76bda4f8d47b5040a7c8`. Public APIs were checked against the
actual compiled product, including the relocated Dough `BlockPosition` cache key.
No addon source or assets were imported by this test-only change; existing
license/header/identity/configuration boundaries are retained.

## Verification

- Nine adversarial Python tests passed, covering quantities/ledgers, metadata,
  world/chest identity, missing evidence, exact nonce/phase/policies, complete
  actual item-equality observations, missing/corrupt persistence, and exact
  official launcher-cache validation.
- Actual observer compilation passed using Java 25 and exactly six SHA-locked
  provided APIs; no core/addon implementation JAR on the compiler classpath.
- Compile receipt: `test-probes/ie2-storage/evidence/compile-only.json`.
- Native test: **PASSED, narrow Paper 26.3 storage/world round-trip only**.
  Actual tested product revision: `1a5cd060f709a404ddeaec581418eb9e9e5d3d48`.
  Run `46977466082`, artifact `15658910226`; original GitHub metadata, archive
  digest and independently verified extracted bytes retained under probe evidence.
  Product SHA-256:
  `06a3b7937f1cd0b4788ee1b2c05670d871e3febc7ec0c527693284a63c596b59`.
- Paper build 273/server SHA-256:
  `2279e4e07120679c8847eee24565b37494b8189b7fd9f33767a3757f2f041364`.
- Both boots retained all 101 machine items (input 0/output 64/stored 37), exact
  core ledger, identities, name/lore/PDC metadata, original world UUID and all
  physical chest slots with both policy flags false. Later real ticks were
  unchanged. Both clean stops, SQLite checks and strict error/drain gates passed.
- Initial attempts remain FAILED: launcher DNS (1), online version/startup-update
  DNS (2), startup-update DNS (3). Attempt 4 used only the verified official
  Mojang cache and existing credential-free environment proxy, without TLS
  overrides or changes to the error gates. No failed run was reclassified.
- Original raw logs/observations are preserved as deterministic gzip with
  compressed/uncompressed SHA-256 inventories. Successful receipt:
  `test-probes/ie2-storage/evidence/paper-26.3-storage-world-roundtrip/receipt.json`.
- Native slot released after both processes exited cleanly. Parent owns remote
  publication, exact-head CI and merge; this worker made no GitHub mutations.

Counts remain **6 integrated experimental / 0 fully runtime-validated / 37
eligible integrations pending**. The 43-addon eligible target is unchanged;
owner-excluded SF_MagicExpansion is neither imported nor counted. No stable or
production claim; all remaining platform, player, migration, anti-dupe and
scheduler qualification gates remain open.
