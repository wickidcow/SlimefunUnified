# MobDrops shared-host activation candidate — 2026-12-02

## Result and exact inputs

The actual combined Java 25 build and archive gates passed with core,
ExtraHeads, SoulJars, SlimyTreeTaps, InfinityExpansion2, Networks and MobDrops
in one experimental plugin JAR. MobDrops' seven original Java source inputs,
its nested command class, the existing immutable snapshot store and the new
activation bridge account for **10 compiled runtime classes**. The packaged
MobDrops class bytes match the compiler receipt exactly. No test helper or
nested addon JAR is present.

**Preserved hosted MobDrops native status: PAPER_DEATH_RELOAD_POLICY_RESTART_PASSED.**
The immutable first hosted proof is for actual PR merge revision
`051d886b84671873466eb7b0c7a8b68d751e65ea`, not a later candidate. The manifest
promotion now records six experimental integrations, zero full runtime
qualifications and 37 eligible integrations pending. New candidate checks remain
mandatory. Existing Networks/IE2 evidence is not MobDrops evidence.

| Input | Exact revision |
| --- | --- |
| MobDrops source | `8943594f006a443ce8a77113f76709c871d03697` |
| MobDrops source milestone used for this branch | `074c3f423388693f7c2f097cf6dd5d72578d6acd` |
| Combined local assembly base | `b048eff7851bf044ddd639b62b9c7d2251d9bf0f` |
| Slimefun Legacy | `f04d8077f496b5cc5e9f76bda4f8d47b5040a7c8` |
| InfinityExpansion2 | `5ef7e82dc745f0e27bfc33717ab55e012e9ce567` |
| Networks | `9757e25a9e7f63588c7d94813dd02323bf3054d9` |

The combined build used an isolated archive of the stated base, the activation
file delta, and only the common-assembler hooks documented below. It did not
change the frozen source milestone, parent publication worktree, upstream
repositories, GitHub branches or other owners' PRs. The earlier MobDrops
source/adapter checkpoint remains `2026-12-02-mobdrops-runtime.md`.

## Activation and preserved behavior

`UnifiedMobDrops` loads the actual source-compiled `SfMobDrops` facade from the
shared host's classloader. Reflection keeps unrelated source-only probes free
of a hard MobDrops compiler dependency. The bridge publishes the exact static
cleanup hook before startup, retains the actual `AutoCloseable` facade, and
checks the shared host, historical name/version and successful `mobdrops`
policy binding. Startup failure invokes the scoped cleanup hook and fails
activation; it cannot silently count a missing module as active.

The adapted source facade retains `SFMobDrops`, version
`1.0.4`, `plugins/SFMobDrops/config.yml`, all four command labels and their
`sfmobdrops:` forms, OP-default `sfmobdrops.admin`, original data schemas,
matching rules, probabilities, item cloning and world checks. An omitted drop
table still receives pinned defaults in memory, an explicit empty table clears
the snapshot, and malformed/invalid reloads retain the prior snapshot without
rewriting historical configuration bytes. Shutdown removes only its exact
listeners, commands and any permission it created before clearing the snapshot.

The generated catalog entry uses **MobDrops**, credits **Daniel Walsh /
WalshyDev; maintained by wickidcow**, and links to the original maintained
source. It becomes bound only after the source facade has registered. MobDrops
defines drop listeners and rules, not new Slimefun item IDs. Guide/manual
crafting flags remain independent of death drops and do not unload the module.

The native interface remains:

```text
/mobdrops diagnostics
Unified MobDrops registry: listeners=2/2; command-labels=4/4; rules=N;
closed=false; bound=true; guide-visible=true; player-crafting=true
```

The actual command emits one line. Successful reload still says
`Reloaded config!`; a rejected reload says
`Reload failed; previous mob drops are still active.`

## Source and archive boundaries

`prepare_mobdrops_runtime.py` preserves its default source-only behavior.
`--activate-runtime` adds fail-closed, anchored changes only to a disposable
core: startup/shutdown calls, the catalog entry, and the two Gradle apply lines.
The original resource bytes and MIT license remain unchanged. The archived
upstream descriptor is packaged as `upstream-plugin.yml`; commands remain
owned by the facade, with no second plugin descriptor.

The source verifier checks every owned byte even when javac restores a cache
entry. Reused snapshot/bridge files must be identical and remain receipted.
Runtime wiring guards require the exact MobDrops calls, catalog row and Gradle
snippets while allowing separately reviewed sibling-module additions. The
root formatter excludes only the seven MobDrops sources, snapshot and bridge,
so it cannot invalidate their source provenance or rewrite preserved files.

Networks records the completed root Gradle input, so MobDrops activation must
run **before Networks staging**. A narrow `--finalize-runtime` hook runs after
all stages and moves MobDrops cleanup before Networks' worker-retention return
guard. It changes only the known generated Java sequence and records the
adaptation; it does not modify Networks' guarded Gradle/descriptor inputs.
Unknown shutdown layout fails rather than silently moving other owners' code.

MobDrops compiles in the actual root source set and adds no runtime dependency.
The runtime Gradle script requires the existing real parser/snapshot tests and
successful compile receipt, inventories all ten actual class outputs, and adds
the source/compiler/runtime receipts to Shadow. The project-backed receipt
tasks are explicitly incompatible with configuration caching. The combined
run completed successfully and discarded the cache with three expected
serialization warnings; no source, compiler, parser or archive gate was skipped.

## Common wiring required from the publication owner

The activation branch deliberately does not edit the tracked common assembler,
bootstrap source, catalog, workflows or manifest. The tested scratch assembler
used these hooks:

1. Check out `SF_MobDrops` at exactly `upstream/mobdrops.sha`, using the same
   disposable fetch/forced exact checkout/clean verification as other inputs.
2. Immediately after `apply_overlay.py`, before `prepare_networks_runtime.py`,
   invoke the activation stage:

   ```sh
   python3 "$ROOT/scripts/prepare_mobdrops_runtime.py" "$WORK" "$MOBDROPS_WORK" --activate-runtime
   ```

3. After Networks and any other module stages, before formatting/compilation:

   ```sh
   python3 "$ROOT/scripts/prepare_mobdrops_runtime.py" "$WORK" --finalize-runtime
   ```

4. Keep the existing compiler, core/IE2/Networks archive and exclusion gates.
   Before publishing the staged JAR, additionally require:

   ```sh
   python3 "$ROOT/scripts/verify_mobdrops_jar.py" "$STAGED" "$MOBDROPS_PIN"
   python3 "$ROOT/scripts/test_mobdrops_jar_mutations.py" "$STAGED"
   ```

5. Run the MobDrops Python suites and retain the independent native helper as
   a separate test plugin. Do not copy its classes into Unified or change the
   manifest until candidate-specific evidence passes.

## Verification and receipts

All **44 MobDrops Python tests** passed: the existing 35 source/staging cases
and nine new activation cases. The new cases cover pre-write anchor failure,
foreign receipt ordering, missing packaging inputs, reused bridge mutation,
stale receipt invalidation, exact shared hooks, shutdown ordering/idempotence,
unknown shutdown layout, and refusal to upgrade a retained source-only stage
in place. The bridge also compiled independently against the exact previously
compiled core and checksum-matched Paper/API inputs.

The full combined build then executed its actual Java/Kotlin compiler tasks,
the real adapted MobDrops Config/snapshot self-tests, and ShadowJar. It passed
the existing core/IE2 archive checks, Kotlin service mutation checks, all
Networks source/archive gates, and the new MobDrops verifier. All **11 real
damaged-JAR cases** were rejected: missing class, changed original config,
wrong pin, truncated MIT license, second descriptor, nested JAR, JavaPlugin
superclass, missing host lifecycle references, changed source/compiler receipts,
and an injected implementation class.

The local combined candidate is 18,074,251 bytes, SHA-256:

`3d5744d956f364cfd5a879805c2007eadb142fe06c5238d4c16a706b5aba2ef7`

| Receipt | SHA-256 |
| --- | --- |
| MobDrops source | `236eb9cfbc86ad6b5144c196de39f42dff787ad86a513708ff4c346cfb37d2bf` |
| MobDrops compile/parser | `30613dfd4815ec237250a71265955d8474c12befcba7b1574b540762a3ec7f35` |
| MobDrops runtime classes | `10c7f7a60362d8820f9323725c806d0f544ce5482ef995026bbc763f7e9e3b85` |

Receipts are packaged under `unified/addons/mobdrops/` and do not assert native
registration. These compiler and packaging observations
do not claim death-event, reload, policy-restart or platform-parity results.

## Publication wiring and native preparation

The publication branch has adopted the tested common-assembler hooks. The
product inputs and assembler matched the successful combined assembly above
before adding CI orchestration. The separate test observer now obtains its
server identity through the local Bukkit API; no console version/update command
is needed. This does not suppress Paper background errors: strict native
ERROR/SEVERE and shutdown gates are unchanged.

Actual Java 25 observer compilation passed again after that change. Its source
SHA-256 is `77cf59ae69ccf2ced89a3d6352c89ccc2f9d8945596028cc4615c57656120318`;
helper JAR SHA-256 is
`5e8570a73375b88e6dbbe7828f3fef12711c4d9ebecb7a16c847f312bfb01d6c`.
The unaltered compiler receipt is `test-probes/mobdrops/probe-build-receipt.json`.
All six provided API inputs were downloaded from their recorded official
repositories and checked against `test-probes/mobdrops/compile-inputs.json`.
They remain compiler inputs outside both the product and test-helper JARs.

The branch passes 82 focused Python checks: 35 source/staging, 9 activation,
20 immutable-evidence, 13 native-observer parser/boundary and 5 compiler-input
download checks. The workflow builds the candidate and then runs real entity
deaths, rejected/empty/legacy/restored reloads and a same-world restart with
both MobDrops policy flags false. A separate test-only helper observes events.
At this checkpoint that native execution is still NOT_RUN, so MobDrops is not
yet counted as integrated.

## Actual native failure and source repair

The first actual isolated Paper 26.3 run used the compiled artifact
`3d5744d956f364cfd5a879805c2007eadb142fe06c5238d4c16a706b5aba2ef7` and
local candidate label `da65f0f43ee5b32f03045d4bc6f57696ea048a99`. Its product
inputs and assembler were byte-verified against the recorded pre-commit build
origin before launch. All five first-boot suites passed: baseline positive and
three negatives, rejected invalid reload, empty rules, legacy rules and restored
original config. These eight real entity deaths are observations from a FAILED
overall run, not a passing registration/restart claim.

Shutdown threw UnsupportedOperationException from
`SfMobDrops.close` through `Collection.removeIf` and `Iterator.remove`.
The unaltered failure receipt is
`test-probes/mobdrops/evidence/attempt-1-failed-shutdown.json`
(SHA-256 `b1b32beca45218c3d4b23fcaf59cdb02ad7864ea9ed11b9a18e90e82a4d28dbc`).
Restart was correctly not attempted. Inspection of the exact patched Paper273
classes confirmed CraftCommandMap uses BukkitBrigForwardingMap: that map
provides remove(key,value), but its entry iterator cannot remove entries.

The source repair snapshots label keys and conditionally removes only labels
whose current value is the exact owned command. A separate cleanup-complete
flag permits retry after a partial cleanup failure while the closed flag still
rejects ingress. A real Java regression reproduces a forwarding map with
non-removable view iterators and verifies all eight aliases disappear while
two sibling command mappings survive repeated cleanup. Fresh combined
compilation and a new native run are required; this historical failure remains
FAILED and full runtime qualification remains false.

## Preserved hosted registration milestone and promotion

All 14 triggered checks passed on MobDrops head
`4faa950160cd5d829ada60bfccef1f1c5b8aa645`. The preserved
[hosted run 46960232624](https://github.com/wickidcow/SlimefunUnified/actions/runs/46960232624)
actually checked out PR merge revision
`051d886b84671873466eb7b0c7a8b68d751e65ea`; both revisions have tree
`2c84456b208abf03cd1141100007b57f42575f10`. Its unaltered receipt is retained
under `test-probes/mobdrops/evidence/hosted-46960232624/`, with wrapper and
tested-input inventory at `integration/evidence/mobdrops-paper-26.3-bootstrap.json`.
The actual tested JAR SHA-256 is
`4b6e74b52a9e8d26a0a81bbf291a733e8bd61ace6be7bdc70f7b1e291d283eae`;
raw native receipt SHA-256 is
`851a82d2649656a8330468c9eb5c70eb078e272db727dcda3914782ebf19d4ed`.
Product artifact `15647982946` and native artifact `15648671278` were downloaded,
ZIP-digest checked, and independently verified before preserving their evidence.

The observer completed six suites covering twelve distinct actual entity deaths.
Exact drops and all negative matches, invalid/empty/legacy/restored rule reloads,
module-owned listener/command binding, clean stop/restart, configuration bytes
and world UUID all passed. Both access-policy flags were false after restart
without suppressing matching drops. Strict native error lists were empty.
Earlier failed receipts remain FAILED; the later separate local success is not
substituted for this hosted proof or relabeled as a newer candidate.

The manifest gate now requires the complete native proof plus the unchanged
historical source-only milestone. The latter remains separately stored with
its original false artifact/native flags. The primary evidence binds the actual
hosted revision and JAR hash, while platform targets remain UNTESTED for full
qualification and `stable_ready` remains false. This candidate records
**6 integrated experimental / 0 fully runtime-qualified / 37 eligible pending**.
All 43 eligible addons still require their complete qualification gates.

Networks PR #82 merged as `65250954240fcd73f7cc337648799edfc1e8690a` after
all 11 exact-head checks passed at `73bcfe01e2405a808747a113bcb9c285b7659951`.
MobDrops is reconciled with that main and PR #83 now targets main. Supreme #79
and the independent FlowerPower #84 branch remain separately owned.

An independent lifecycle review found one additional diagnostic defect:
cleanup failure could hide the original startup exception. Startup now retains
that cause, attaches a cleanup failure as suppressed and throws explicitly,
while keeping the existing stop handle available for a cleanup retry. Valid
startup/drop behavior and all historical identities are unchanged. The revised
sources genuinely compiled and passed real parser/snapshot/command-cleanup
tests, ShadowJar, and all core/IE2/Networks/MobDrops archive and mutation gates
locally using existing verified dependency bytes. That subsequent local JAR is
`0678af5e79204a76d2946b817381909fec7b12e434cb000bcba5725ad9f57934`.
It is separate from the first hosted native artifact; the publication must
pass its own current-head compilation and native suites before merge.
