# MobDrops native observer — test only

This observer is a separate validation plugin for a **fresh isolated Paper 26.3
world**. It must never enter `SlimefunUnified.jar` or a distribution plugin set.
It contains no Slimefun or MobDrops implementation: javac uses only the pinned
Paper API and provided libraries, and the observer accesses the actual Unified
host through reflection. The runner rejects helper classes or nested JARs in
the supplied Unified artifact.

**The first native execution FAILED at command cleanup.** Its five first-boot
real death/reload suites passed, but the strict runner correctly refused restart
after Paper 26.3 rejected iterator-based command removal. The unmodified failed
receipt is `evidence/attempt-1-failed-shutdown.json`. A source repair now uses
identity-checked conditional map removal and permits incomplete cleanup to retry;
a fresh combined build and native run are required. Helper compilation and parser
tests are preparation evidence, never a substitute for that run.

## Implemented native scenarios

The runner installs a synthetic historical `plugins/SFMobDrops/config.yml` with
a raw-byte preservation comment and the original current schema. A matching
zombie has an exact colored name and PDC key and must produce exactly three
`MAGIC_LUMP_1` items at 100% chance. A real skeleton, wrong name and missing PDC
key must produce none of that configured item. The observer spawns real server
entities, invokes their actual death pipeline and reads `EntityDeathEvent` at
MONITOR; it neither fabricates events nor changes the event's drops. It also
checks that the registered item template remains unchanged.

The real `/mobdrops reload` command then receives an invalid NaN probability,
an explicit empty table, a valid historical legacy schema and the exact original
bytes. The resulting observed snapshots and real deaths must show old-table
retention, no configured output, preserved legacy behavior and restoration.
Complete source-derived rule digests, event counts, unique entity UUIDs, original
item IDs and amounts are checked in nonce-scoped JSON responses.

After clean shutdown, the runner changes only its own isolated MobDrops policy
flags to false and restarts the same world. It checks the world UUID and original
configuration bytes, actual bound facade, two module listeners, four historical
command labels and namespaced aliases, both loaded flags, and positive/negative
real-death cases again. The observer's own listener is not counted as a host
module listener.

This establishes **policy independence of loaded listeners, commands and death
drops** if it passes. Offline flag persistence and diagnostics do not validate
actual player Guide UI, manual crafting restrictions or OP bypass. Machine/item
world migration, full anti-dupe, automation, Purpur and Folia execution/scheduler
safety remain separate gates. Every runner receipt retains
`runtime_qualified: false`, including a successful native run.

## Inputs and invocation

The observer verifies the local Bukkit server name, Minecraft version and server
version in each fresh report. It does not issue the console `version` command.
Strict ERROR/SEVERE and shutdown checks still apply, including any server-owned
background update-fetch failure.

The server defaults to the repository's exact
`integration/native/paper-26.3-273.json` lock. Its bytes are checked before boot.
The provided Paper API is separately locked by `paper-api-lock.json`. The helper
build receipt records every compiler input and the helper source, descriptor and
JAR hashes. API libraries are compiler inputs only and are not copied into either
plugin JAR. Actual local helper compilation used these provided libraries:

- `paper-api-26.3.build.273-stable.jar`
- `adventure-api-5.2.0.jar` and `adventure-key-5.2.0.jar`
- `annotations-26.1.0.jar` and `jsr305-3.0.2.jar`
- `guava-33.6.0-jre.jar`

Compile the observer without launching a server:

```bash
python3 scripts/native_mobdrops_smoke.py --compile-only \
  --java-home /path/to/jdk25 \
  --paper-api /provided/paper-api-26.3.build.273-stable.jar \
  --compile-dependency /provided/adventure-api-5.2.0.jar \
  --compile-dependency /provided/adventure-key-5.2.0.jar \
  --compile-dependency /provided/annotations-26.1.0.jar \
  --compile-dependency /provided/jsr305-3.0.2.jar \
  --compile-dependency /provided/guava-33.6.0-jre.jar \
  --evidence /new/probe-compiler-evidence
```

For an authorized native run, use the same compiler inputs, replace
`--compile-only` with `--jar /path/to/SlimefunUnified.jar`, supply
`--revision <exact-40-character-candidate-commit>` and `--accept-eula`, and select
a new evidence directory. `--server-jar /path/to/paper-26.3-273.jar` can reuse
already downloaded bytes; its checksum is still verified. The revision is the
caller's candidate label; the receipt records the actual tested artifact SHA-256
and harness hashes. It does not infer source identity from the supplied label.

The runner creates a new localhost-only, whitelisted server directory under
`build/native-mobdrops`, keeps its world and logs for inspection, and never points
at an existing user world. The only additional plugin is the explicitly named
`TestOnly-MobDropsNativeProbe.jar` in that isolated directory. No releases,
standalone addon repositories or production data are modified.

Run parser and artifact-boundary tests separately:

```bash
python3 -m unittest discover -s tests -p test_native_mobdrops_smoke.py -v
```

These fixtures test rejection logic and orchestration only. They are not native
event or gameplay evidence. See `validation-status.json` and
`probe-build-receipt.json` for the current preparation checkpoint.

For hosted CI, `scripts/run_mobdrops_native_ci.py` downloads the six exact
provided API inputs listed in `compile-inputs.json`, verifies every SHA-256, and
invokes the same native runner. Download retries are limited to transient HTTP
or transport failures; an unexpected hash fails immediately. These compiler
inputs stay outside both plugin JARs.
