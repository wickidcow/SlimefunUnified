# Isolated Purpur IE2 bootstrap probe

`scripts/native_ie2_purpur_smoke.py` runs the supplied source-built experimental
Unified JAR twice on the exact official **Purpur 26.3 build 2661 / Java 25**
target. It is separate from the existing Paper harness and its historical proof.

The test-only Bukkit observer reads the running server brand, Minecraft/build
identity and the three loaded world UUIDs. It has no gameplay or storage
mutation path and never enters `SlimefunUnified.jar`. It compiles against the
six exact provided API/library files in the existing MobDrops compiler lock;
the compiler receipt records each input and the helper's source/descriptor/JAR
hashes. The normal product descriptor remains unchanged, including
`folia-supported: false`.

## Gates

- Require the exact official successful Purpur metadata, its publisher MD5 and
  the independently recorded SHA-256/size. The API publishes MD5; the SHA-256
  was computed after matching those official download bytes.
- Require Java 25 and the embedded server Minecraft 26.3 metadata.
- Require an explicit product revision and SHA-256, matching copied bytes,
  the pinned compiled IE2 source identity and the normal 26.3 descriptor.
- Compile the observer separately; reject implementation/plugin JARs from its
  provided classpath and reject any observer classes or nested JAR in Unified.
- Observe a fresh nonce-scoped API response and complete IE2/core diagnostics
  twice per boot. Require the reviewed 248-item/88-recipe registry and digest.
- Keep all three actual world UUIDs unchanged after clean restart. Both IE2
  player-policy flags become false without removing registered items or recipes.
- Preserve the original strict ERROR/SEVERE and combined-host drain-warning
  checks. Every phase stops/waits/reaps its server through `finally`; downloads,
  compilation, startup, diagnostics and shutdown have finite deadlines.

The identity helper calls the local server API. It does not issue the console
`version` command or perform an update lookup. Background errors still fail the
strict native gate. Invalid inputs and native failures produce `FAILED`
receipts, and an existing evidence directory is never overwritten.

## Invocation

Obtain the exact candidate from a verified assembly workflow artifact and record
its actual checkout revision, ZIP digest and JAR SHA-256. For a pull-request
workflow, use its actual merge checkout when that is what the producer built.
Use a new evidence directory for every attempt:

```sh
python3 scripts/native_ie2_purpur_smoke.py \
  --jar /path/to/SlimefunUnified.jar \
  --jar-sha256 ACTUAL_64_CHARACTER_SHA256 \
  --revision ACTUAL_40_CHARACTER_PRODUCT_REVISION \
  --java-home /path/to/jdk25 \
  --evidence build/purpur-native-new-attempt \
  --accept-eula
```

An optional `--server-jar` is still fully checksum-verified. Optional `--inputs`
points to an existing directory containing the six exact compiler files and is
read-only; when omitted, the existing official checksum-checked downloader
populates a private build directory. The server/world is always newly created
below `build/native-ie2-purpur`, bound to localhost, online-mode and whitelisted.
Run only one local native fixture at a time.

Run the focused boundary tests with:

```sh
python3 -m unittest discover -s tests -p test_native_ie2_purpur_smoke.py -v
```

## Preserved first result and limits

`evidence/purpur-2661-main-55d5c517/` preserves the actual successful local run,
original receipt, compiler receipt, policies, official metadata and losslessly
compressed original logs. `provenance.json` binds those files to the downloaded
hosted product and separately hashes the new harness/observer sources. The
receipt's `revision` identifies the product; it does not falsely attribute these
later test sources to that earlier commit.

This establishes the observed Purpur bootstrap, IE2 registration and clean
same-world restart only. It does not establish populated item/machine world
round-trips, historical migration, player Guide/manual-crafting/OP behavior,
automation, comprehensive anti-dupe, crash recovery or Folia scheduler safety.
`runtime_qualified` remains false, and no integration or full-qualification
counter changes. The existing Paper registration proofs remain intact.
