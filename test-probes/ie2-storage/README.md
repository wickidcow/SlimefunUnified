# IE2 storage and world round-trip observer

This **separate test-only plugin** runs in a newly created loopback-only Paper
26.3 world with no connected players. It is never included in
`SlimefunUnified.jar`. Its compiler classpath contains only the six provided API
JARs in `paper-api-lock.json`; the real Unified implementation is accessed through
its public APIs on the actual server thread.

## Concrete scenario

The runner disables both `infinityexpansion2.guide-visible` and
`infinityexpansion2.player-crafting` before **both** boots. The observer verifies
that IE2 stays bound and both flags remain false on every protocol response.

1. Locate the genuinely registered `IE_STORAGE_UNIT_1` (capacity 1,024),
   `IE_MAGSTEEL`, and `IE_MACHINE_CIRCUIT`, checking their actual IE2 addon owner.
2. Create one real storage block through core `BlockDataController.createBlock`.
   The controller initializes the actual menu/cache and registers its normal
   ticker. The observer does not fabricate a player/event, invoke a private tick,
   mutate the cache balance, or pretend that this is player placement coverage.
3. Seed a physical world chest with 64 + 37 Magsteel source items. These carry a
   distinctive name, two lore lines, a fixture-specific string PDC field and a
   binary PDC field, while retaining their original Slimefun identity.
4. Debit each physical source slot before writing its contents to the actual
   machine input slot. Let the real IE2 synchronous ticker consume the first 64,
   fill physical output, and consume the remaining 37 into storage. Observe all
   101 items: **input 0 + output 64 + stored 37**, with the persisted core ledger
   matching the actual cache. Observe later real ticks again for conservation.
5. Preserve all 27 slots of the physical chest, including two metadata-distinct
   Magsteel stacks (7 and 19), 23 Machine Circuits and one genuine empty Storage
   Unit item. All other slots, including the two debited sources, must be empty.
6. Save and stop cleanly. Retain logs, immutable expected fixture, exact world/core
   file hashes, SQLite read-only `quick_check`, and the clean-shutdown marker.
7. Restart the same world with the same artifact and policies. Wait for real core
   storage loading; compare world UUID, coordinates, historical IDs, capacity,
   configuration, ledger, all chest slots, physical output and the decoded stored
   template, then observe later real ticks and stop cleanly again.

The full raw Paper item encodings are retained. Java compares actual
`ItemStack.equals`, `isSimilar` and `ItemMeta.equals`; the Python runner separately
compares every typed NBT value, array element and list position. Only unordered
compound key order is canonicalized. No metadata or identity tag is omitted.

The original GUI display-template encoding is also retained as a **raw
observation outside the identity comparison**: pinned IE2 code deliberately
regenerates its random display-only marker while restoring menus. The actual IE2
loader decodes this template into `StorageCache.itemStack`; the entire decoded
stack and metadata must match the seed and survive restart. The observer does
not remove tags itself or treat missing identity as equivalent.

## Running

Obtain the six exact provided compiler inputs using the existing
`scripts/run_mobdrops_native_ci.py` `obtain_inputs` helper, whose URL/checksum lock
is `test-probes/mobdrops/compile-inputs.json`. Pass each local JAR with a separate
`--compile-dependency` argument. Compiler inputs stay outside the product.

Compile-only, which starts no server:

```sh
python scripts/native_ie2_storage_smoke.py \
  --java-home /path/to/jdk25 \
  --compile-dependency /path/to/paper-api-26.3.build.273-stable.jar \
  --compile-dependency /path/to/adventure-api-5.2.0.jar \
  --compile-dependency /path/to/adventure-key-5.2.0.jar \
  --compile-dependency /path/to/annotations-26.1.0.jar \
  --compile-dependency /path/to/jsr305-3.0.2.jar \
  --compile-dependency /path/to/guava-33.6.0-jre.jar \
  --compile-only --evidence build/new-ie2-storage-compile
```

For a coordinated native slot, replace `--compile-only` with `--jar`,
`--jar-sha256`, `--revision` and `--accept-eula`. Supply `--server-jar` to reuse
already downloaded **checksum-verified** Paper 26.3 build 273 bytes. Every run
requires a new evidence directory and creates a new isolated world. The runner
does not edit an existing server or delete evidence after failure.

`--mojang-cache` optionally supplies an existing official `mojang_26.3.jar` when
the JVM cannot download it. Its exact name, official URL and SHA-256 must match
`META-INF/download-context` inside the already verified Paper launcher. Only that
file is copied; no world, plugin, configuration or generated server data is
reused. Normal environment proxy settings, if needed, belong to the execution
environment and are not inserted into repository workflows or the product.

## Evidence and limits

`evidence/compile-only.json` records the actual Java 25 API-only observer build.
It explicitly says `native_execution: NOT_RUN`. Python receipt tests are
adversarial validation of the observer protocol, not native evidence.

The actual local **Paper 26.3 build 273 round-trip passed** against Unified
revision `1a5cd060f709a404ddeaec581418eb9e9e5d3d48`, from GitHub Actions run
`46977466082`, artifact `15658910226`. Candidate SHA-256:
`06a3b7937f1cd0b4788ee1b2c05670d871e3febc7ec0c527693284a63c596b59`.
The artifact ZIP digest and extracted candidate bytes were independently checked
against the preserved GitHub artifact metadata.

| Attempt | Observed outcome |
| --- | --- |
| 1 | Failed before Minecraft startup: local JVM could not resolve Mojang's launcher download host. |
| 2 | Actual 101-item ticker/chest observations passed, but strict log gate failed on DNS errors from the console version command and Paper's startup updater. No restart claimed. |
| 3 | Fresh 101-item ticker/chest observations passed; startup updater DNS errors still failed the unchanged log gate. No restart claimed. |
| 4 | Both actual boots, clean stops, reload, exact item/metadata/ledger/world comparisons and SQLite checks passed, with zero strict errors/drain failures. |

Recovery reused only the official Mojang launcher cache verified against Paper's
embedded hash. A local launcher then used the existing credential-free
environment proxy through ordinary JVM proxy properties; an actual Java HTTPS
preflight returned HTTP 200. No TLS override, proxy credentials, product changes
or CI proxy settings were introduced. The local wrapper hash and redacted
preflight are retained. Attempts 1–3 remain failures and their original evidence
is retained unchanged.

The successful receipt is
`evidence/paper-26.3-storage-world-roundtrip/receipt.json`. Original log/text bytes
are stored as deterministic `.gz` files; `evidence-index.json` records both their
compressed and uncompressed hashes. Raw receipts, immutable expected fixture,
observer compiler receipts, actual server/API/source identities and all raw
observations are preserved alongside it.

Strict core health, `ERROR`/`SEVERE`, linkage, registration, database drain and
clean-shutdown gates apply. A timeout, missing original expectation, corrupt
database, metadata change, stale nonce or lost/duplicated stock fails the run.

A native pass covers this one real ticker/storage/world scenario only. It does
not qualify player placement/break, Guide behavior, manual crafting or OP bypass,
legacy migration, storage-shell placement, other machines, a complete automation
network, crash recovery, comprehensive anti-dupe, multiplayer races, Purpur or
Folia. Every receipt keeps `runtime_qualified: false`; addon integration and
qualification counts are unchanged.
