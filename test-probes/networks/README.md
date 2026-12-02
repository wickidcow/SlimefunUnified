# Isolated Networks storage and world round-trip probe

This observer is a separate test-only plugin. It never enters `SlimefunUnified.jar`,
and its compile classpath contains only the exact provided Paper 26.3 API and five
libraries listed in `paper-api-lock.json`. It resolves the actual source-built
Networks/core APIs through the running Slimefun host classloader. No addon or core
implementation JAR is used as a substitute for source integration.

The runner always creates a new loopback-only normal world with a random fixture
token, whitelist, no RCON and no connected players. The helper refuses to operate
without the matching marker/configuration. It creates a real Slimefun drawer block
using the core's `BlockDataController.createBlock` and Networks' real container
creation/binding APIs. This is fixture setup, **not a player placement test**.

Four real chest inventory debits pass through
`StorageUnitData.depositFromVerifiedSource`: two equal metadata-bearing diamond
stacks total 67, a distinct diamond template totals 19, and the registered
`MAGIC_LUMP_1` template totals 11. The helper verifies an actual source refusal
credits no stock, and a reentrant deposit cannot invoke a second debit. A bound
Networks drawer item and three item canaries remain in the actual world chest.
The clean restart must restore the same world UUID, physical blocks, core Slimefun
block ID, container ID/owner/size/location, three templates, 97 stored items and
every chest slot. Both Networks player-policy flags are false on restart.

Item comparison requires actual Paper `ItemStack.equals`, `isSimilar` and
`ItemMeta.equals` for every world slot and stored template. The runner also checks
the complete typed NBT tree, preserving every scalar bit, array element, list
position and compound member. It ignores only compound entry order and gzip
encoding: Paper may reserialize identical PDC values in a different order after
restart. Original serialized bytes remain in both receipts. Historical SQLite
template payloads are still compared byte for byte.

After each process stops cleanly, the runner opens the historical
`plugins/Networks/CargoStorageUnits.db` read-only. It requires exactly one matching
container, three matching amount rows, three unchanged serialized template
payloads, unchanged ID counters and `PRAGMA quick_check=ok`. Duplicate/lost rows,
changed templates, stale console replies, missing state, unexpected stock, severe
logs and incomplete database shutdown all fail the run. The console `version`
command is unnecessary: the official server bytes are SHA-pinned and the helper
reports the actual Minecraft/server version through Paper's local API.

Run `scripts/native_networks_storage_smoke.py --compile-only` with
`--java-home`, one `--compile-dependency` for each exact locked API/library, and a
new `--evidence` directory to build the helper without starting a server. A native
run additionally requires `--jar`, its exact `--jar-sha256`, the source candidate
`--revision`, and `--accept-eula`; `--server-jar` may provide the already-downloaded
SHA-verified Paper build. The fixture and logs are retained under the repository's
ignored build directory for inspection. No existing server directory is accepted.

This narrow API transaction/persistence test does not qualify real-player
placement/break, Guide or crafting behavior, full automation, comprehensive
anti-dupe, crash/corruption recovery, preexisting-world migration, other storage
families, Purpur, or Folia scheduler safety. Receipts always retain
`runtime_qualified: false`; helper compilation leaves native state `NOT_RUN`.

## Recorded Paper 26.3 result

The fresh two-boot run on December 2, 2026 passed using the source-built candidate
`b9cabfd19f99a44109cd04e79847975ec07a6260`, Unified SHA-256
`d1af07dc3ea5209222b0ee332d6b3c8c18f041d5f8b09f1fa87953154ffe1a67`, and
official Paper 26.3 build 273. The original complete receipt is retained in
[`evidence/paper-26.3-storage-roundtrip.json`](evidence/paper-26.3-storage-roundtrip.json).
[`evidence/checkpoint.json`](evidence/checkpoint.json) binds its source-build run,
observer source, API inputs, exact artifact, successful logs and earlier attempts.

Both phases reported zero strict native error/shutdown-drain failures and healthy
core diagnostics. The same placed drawer, container/owner/world identities, three
item templates with quantities 67/19/11, all 27 chest slots and original SQLite
template payloads survived the normal restart. The reloaded module remained active
with guide visibility and player crafting both false. The two source-debit checks
exercise rejection and reentrancy at that API boundary only.

The first two attempts remain recorded as failed: they initially compared gzip
serialization bytes, and Paper changed only compound member order in the bound
drawer item's PDC. A copied-fixture diagnostic confirmed identical actual
`ItemStack`/metadata values but encountered a separate asynchronous Paper startup
update-check timeout, so it also remains unqualified. The successful fourth attempt
used a new world and the complete typed-NBT plus live equality comparison described
above, with the strict error gate unchanged. No runtime implementation was changed
to obtain this result, and no addon integration or full-qualification count changes
are made by this test-only milestone.
