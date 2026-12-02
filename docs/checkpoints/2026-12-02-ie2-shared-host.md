# IE2 shared-host implementation checkpoint — 2026-12-02

Base main: `2655656f2467268f210d157e340aba1b827818e6`. Continuing existing draft PR #76 from head `860efac704fdb58f79b0d77f5c5ea7d9ae69b062`; no concurrent branch writer or separate active event-driven writer observed. Scheduled Unified worker owns this implementation. Only SlimefunUnified is writable.

## Implemented

- Replace IE2's standalone AbstractAddon entrypoint with a pin-checked SlimefunAddon facade under the real shared Slimefun host. Preserve InfinityExpansion2, module version 2.0.23, item registrations, historical data folder/resources, commands and original authors.
- Own listeners, migration task handles, exact Doctor providers, command bindings and flight checker independently; shutdown must not cancel or unregister by shared host.
- Activate optional SlimefunTranslation/SlimeHUD after their dependency on core has enabled them. Preserve translation registration and lookup under InfinityExpansion2 rather than Slimefun. Provider APIs have no general per-addon unregister operation; close IE2 listeners and release HUD delegates without clearing shared maps.
- Retry dynamic items at the original LOWEST finalized-registry event; initialize new items' permission/texture caches and load only new enabled IE2 items once. Preserve the HIGHEST legacy alias pass. One failing new recipe must not skip all subsequent loads.
- IE2 source pin remains `5ef7e82dc745f0e27bfc33717ab55e012e9ce567` (GPLv3); core remains `f04d8077f496b5cc5e9f76bda4f8d47b5040a7c8`. Original standalone sources, workflows and releases are unchanged.

## Validation and environment interruption

Before the execution workspace became unavailable, the starting PR source and the first shared-host lifecycle implementation both passed local Java/Kotlin 25 compilation against Paper 26.3. The lifecycle build reported BUILD SUCCESSFUL (1m27s). All 21 existing IE2 staging tests also passed. These are local intermediate receipts, not exact-head CI or gameplay validation.

The workspace then disconnected before the complete assembler, license packaging, Guide/crafting adapters and native validation could execute. The reviewed lifecycle changes were recovered through GitHub using an expected-head ref update. This commit still uses the compile-only probe: it does not activate IE2 in the distributable artifact. Recheck this exact commit's CI; do not use an older green head.

Paper 26.3 build 273 was listed by the official API (server SHA-256 `2279e4e07120679c8847eee24565b37494b8189b7fd9f33767a3757f2f041364`); the attempted server download returned HTTP 403 before interruption. No server was booted. Purpur/Folia availability and native tests were not established in this interrupted run.

## Counts and next gate

Counts remain **3 integrated experimental addons / 43 eligible**, **0 runtime-validated**, **40 pending eligible integrations**, including IE2. The 44th historical row is permanently owner-excluded and contributes to neither pending nor completed counts. This lifecycle milestone alone is not integration.

Next: complete one-JAR assembler/start-stop/policy wiring and dependency receipts/notices, pass exact-head source/JAR CI, then perform actual Paper/Purpur and matching available Folia 26.3+ boot/restart/world/anti-dupe tests. Normal artifacts must retain folia-supported: false. Known region hazards remain in migration scans/queues, VeinMiner, NetherStarReactor, cross-player give commands and asynchronous recipe registration. No stable claim, no release mutation.

Owner priority remains IE2 → Networks Legacy → Supreme → remaining eligible addons.

## Continued source recovery: assembled candidate

Following the lifecycle commit `64e9d75a1209d22d5de384397a014fa2eb494beb`, the remaining reviewed local edits were reconstructed through GitHub after the workspace could not resume:

- The assembler imports the same exact IE2 source into core, invokes start/stop at the shared-host lifecycle boundaries, binds the returned addon identity to UnifiedRuntime and preserves the original command aliases/permissions. Output is `SlimefunUnified.jar`, experimental version 0.5.0. No nested standalone JAR.
- The shared descriptor now rejects runtimes below 26.3. Removed the obsolete pre-1.20.5 stack-size branch in staged IE2 Singularity Guide code; original standalone source is unchanged.
- IE2's custom Guide gates categories, direct/history details, ID completions and clicks, masks hidden recipe icons without changing recipes, and clamps remembered pages after filtering. Native player/menu tests remain required.
- Manual crafting checks the actual output before consumption/energy commitment in the crafting-machine base and AdvancedAnvil. Output identity remains the existing policy boundary: vanilla transformations, rune use, automation, withdrawals and existing machines retain their paths.
- Keep Kotlin stdlib/reflect 2.3.21 complete, unrelocated and unminimized; add service merging, original-runtime inventory/byte receipts and complete staged license notices. Remove duplicate core GuizhanLib minecraft/updater inputs because the aggregate already includes those exact classes. Optional provider implementations are excluded.
- Artifact checks require the IE2 facade, lifecycle hooks, historical namespace, source pin, module resources, license bytes and all Kotlin inventory entries. Reject nested JARs, extra descriptors, optional-provider classes and test libraries.

These additions were **not locally assembled** because the execution environment is unavailable. They must pass this final head's CI; the earlier lifecycle compile and earlier prototype artifact are not evidence for the new artifact. The intermediate lifecycle commit's push `prototype-core` job succeeded in run [46929509203](https://github.com/wickidcow/SlimefunUnified/actions/runs/46929509203), but that run assembled the earlier three-addon distribution. IE2 mixed compilation now also runs on push so connector-driven branch updates receive that gate.

Counts remain 3 integrated experimental / 43 eligible, 0 runtime-validated, 40 pending eligible (IE2 is an experimental candidate, not a fourth completed integration). No native boot/restart/world/anti-dupe claim and no merge or release is authorized by a missing or older check.


## One-JAR build completed; native registration follow-through

Exact commit `54b466b751ff6de560e6884becc09901000dafe9` passed the mixed Java/Kotlin compile, ledger and full `prototype-core` assembly on Java 25 / Paper 26.3. The assembly staged 231 IE2 source/resource/license files, built a 16,205,599-byte JAR and passed packaging and owner-exclusion checks.

- Assembly: https://github.com/wickidcow/SlimefunUnified/actions/runs/46931369419
- Mixed-source compile and 21 staging tests: https://github.com/wickidcow/SlimefunUnified/actions/runs/46931369405
- Experimental artifact: https://github.com/wickidcow/SlimefunUnified/actions/runs/46931369419/artifacts/15632968436
- Uploaded ZIP SHA-256: `df13fb513f564ce38a106eca2276e4e30c619f922da3e83623d2ff16afc7411b` (ZIP digest, not the inner JAR digest).

Follow-through fixes are carried by the next candidate and require its own exact-head checks:

- Replace IE2's eager oscillator/card `load()` calls with phase-aware, identity-based initialization. Core PostSetup owns early items; the finalized event loads each enabled late item once; core auto-loading owns subsequent runtime registrations. Disabled items still receive permission/texture initialization. External addons using IE2's card API remain covered. Failures enter core runtime health without retrying partially appended recipes.
- Recheck current Guide visibility on detail/mob-category pagination, and use the actual item's owner policy for external-owned items rendered by IE2 detail pages.
- Record expected Kotlin reflection service providers before shading; reject an empty/truncated provider list. Mutation checks exercise the actual built JAR.
- Add a read-only `/ie2 doctor status` census by exact addon facade, including canonical ID digest, ownership/sentinel checks and missing/duplicate/disabled mob-card recipe counts.
- Add a bounded Paper 26.3 build 273 boot/clean-stop/restart probe. The second boot disables both IE2 player-policy flags and compares registration/recipe census, health and clean-shutdown evidence. This does not test player interaction, migrated or stored items/machines, automation, anti-dupe, or Folia safety.
- Align the remaining standalone policy test compiler/job to Java 25.

The execution workspace recovered. A descriptive User-Agent allowed the official Paper 26.3-273 binary to download; its 55,322,066 bytes matched SHA-256 `2279e4e07120679c8847eee24565b37494b8189b7fd9f33767a3757f2f041364`. The immutable server input is recorded in `integration/native/paper-26.3-273.json`. Native results are pending. No count increase: three recorded integrated addons, one source-compiled experimental IE2 candidate, zero fully runtime-validated addons, 40 eligible addons still not recorded integrated. The excluded owner row is not part of those 40.


### Native probe repair after 540dc42

The full assembly and its packaging mutation checks passed again at `540dc42e61d0e5c0782dfc081c2b34c0ff517b36` (run 46933096081). The first native Paper process reached finalized core diagnostics, then the census rejected mob-card recipe counts. Review identified a probe error: crafted cards intentionally share `IE_MOB_DATA_CARD` and must be distinguished by their persistent mob-data key; the generic hidden template has no infuser recipe. The corrected census uses the existing PDC accessor/registered-card resolver, excludes the non-recipe template, and fails on missing/invalid card data. Original item identities are unchanged. The standalone compile run 46933096092 failed to resolve Kotlin's BOM because Maven Central returned HTTP429; this is not a successful check and must be replaced by a green run for the next exact candidate. The next probe also waits for version evidence and guarantees cleanup when console writes race with process exit. Four parser regressions passed locally; native qualification still remains pending.

### Optional-provider reflection failure found by native bootstrap

At `5252930180929aaf6a80f660a60c4ce2fb3e9184`, the full assembly passed in run [46933484124](https://github.com/wickidcow/SlimefunUnified/actions/runs/46933484124), and mixed Java/Kotlin compilation passed in run [46933484090](https://github.com/wickidcow/SlimefunUnified/actions/runs/46933484090). The native log reported 248 IE2 registered/enabled items and 88 mob-card recipes, all census error counters zero, but failed the gate. Paper 26.3 uses a new version-command format; the probe was still waiting for an obsolete `(MC: 26.3)` token. More importantly, the log exposed an actual optional-provider error: registering IntegrationService as a Bukkit Listener reflectively resolved a Kotlin synthetic method with the absent SlimefunTranslation `TranslationConfiguration` parameter.

The next candidate separates the always-present Bukkit lifecycle dispatcher from IntegrationService. Only Bukkit event signatures are inspected when optional plugins are absent; the provider-specific listener remains gated on provider activation. Shutdown unregisters only this module's dispatcher. The probe now recognizes the observed Paper 26.3 server/API format and rejects both modern and thread-prefixed ERROR log lines. Five fail-closed parser tests passed locally. Counts remain unchanged until a clean native gate passes.

Official availability was refreshed on 2026-12-02: Purpur 26.3 build 2661 exists (API result SUCCESS), and Folia 26.3 build 30 exists with SHA-256 `a49e498c4973edbd1aaac2ca72da72e06ad8d423842f6a9595fab60e33f07cab`. Neither target is unavailable; both remain untested by Unified. Normal experimental artifacts keep `folia-supported: false` while region ownership hazards remain unresolved.

At `f6bd6027b8e0989f65a3e891f20126d133be6351`, both source builds passed (runs 46934111825 and 46934111827). The native gate reached healthy diagnostics and clean stop with no optional-provider error, then correctly rejected a server fixture error: flat-world generation lacked required layers. The isolated fixture now uses the normal 26.3 generator. The ERROR check remains strict. CI triggers also cover receipt/checkpoint changes and every IE2 candidate branch head so a metadata-only commit cannot rely on older green results.

Coordination refresh found independent draft PR #77 at `a2f109e442728f9701cc82e217e9495f9319abd6`, based on the older `54b466b` candidate. Its three native jobs in run 46932714358 failed their world-UID gate. It is being reviewed read-only; this run does not assume its writer is idle or edit that branch. Its older artifact cannot validate the current IE2 code. Networks source compilation is assigned to an isolated, separately owned local branch while this worker completes #76.

Inspection of #77's Paper artifact 15635720184 and Folia artifact 15635395224 confirmed `world_uid_sha256: null` on both boots, not a changed UUID. Both logs also contained the absent TranslationConfiguration listener error, while that older harness reported an empty errors list. Its UID path and log parser need correction, and it must test the current source. The local normal-world follow-through reached healthy diagnostics and removed the invalid-flat-generator error, but the overall local probe failed on PaperVersionFetcher's remote version-list error through the workspace proxy. This is not a native pass; the corrected exact-head CI must still pass without suppressing ERROR logs.

## Integration milestone: native Paper registration and restart passed

Exact revision `1de2b9598b7583d69059601dadb865c5737c9488` passed all three candidate gates:

- Mixed Java/Kotlin25 source compile: https://github.com/wickidcow/SlimefunUnified/actions/runs/46934557144
- Full assembly, policy suite, dependency/service-provider mutation and exclusion checks: https://github.com/wickidcow/SlimefunUnified/actions/runs/46934557136
- Native Paper26.3build273 clean boot/stop/restart in that same assembly run: job 143653095836, successful. Native evidence artifact 15637280128; experimental JAR artifact 15637225121.

The same assembled JAR (SHA-256 `e9c92a60e9aaf4d949071032a08292a5c9038ec3890769a467550a5234071ce7`) registered 248 facade-owned enabled IE2 items, all four sentinels and 88 mob-card recipes on both boots. Duplicate IDs, identity mismatches, duplicate/missing/disabled/invalid card counters were zero; the canonical ID digest was unchanged. The second boot read both IE2 player-policy flags as false while retaining those registrations. Core reached finalized healthy readiness, recognized the previous clean shutdown and stopped without native ERROR entries.

The complete receipt, input hashes and artifact links are retained in `integration/evidence/ie2-paper-26.3-bootstrap.json`. The manifest now records **4 source-integrated experimental addons / 43 eligible, 0 fully runtime-validated, 39 pending eligible integrations**. IE2's source SHA remains `5ef7e82dc745f0e27bfc33717ab55e012e9ce567`; original source/header/license/dependency receipts are unchanged. A manifest regression guard rejects an IE2 integration claim without a successful retained registration/policy-disabled restart receipt. The follow-up metadata commit must pass its own exact-head checks before merging; the receipt remains a historical test of the named revision.

Full Paper/Purpur/Folia gameplay qualification remains pending: saved item/machine world round-trips, migration/rollback, real OP/non-OP Guide and manual-crafting interactions, automation, anti-dupe and region/entity scheduler ownership. All qualification ledger targets remain UNTESTED and stable_ready remains false. Native bootstrap is deliberately separate evidence. No release was created or modified.

Next implementation: isolated exact-source Networks Legacy compilation, then its shared-host identity/lifecycle/persistence integration; Supreme follows. PR #77 remains independently owned and draft, needing current-source reconciliation, modern world UUID observation and strict error/census checks. No concurrent edits were made to its branch.
