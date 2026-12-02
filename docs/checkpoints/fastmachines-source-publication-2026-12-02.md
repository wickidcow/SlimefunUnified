# FastMachines source-only publication candidate — December 2, 2026

## Scope and coordination

Fresh main was `65250954240fcd73f7cc337648799edfc1e8690a`, following Networks
PR #82. Open PRs #77, #79, #81, #83 and #84 had no FastMachines claim. Supreme
#79, MobDrops #83, Networks #81 and FlowerPower #84 remain independently owned.
This work uses isolated branch `integration/fastmachines-source-publish-20261202`.

The genuine FastMachines source-only handoff
`b2d57ea3b573215c4a858314f95080e6a20fff60` was cherry-picked as `ce0db1f`.
The original compile checkpoint and its five evidence files retain their exact
bytes and original tested base `b048eff7851bf044ddd639b62b9c7d2251d9bf0f`.
They are historical evidence, not a claim that a new revision already passed CI.

The only manifest row changed is FastMachines. Its source pin remains
`695ac4e5a8a0b3dcfc114c97b6a4f43c6254d1b6`; status is `pending`,
`integrated_source_sha` is null, and runtime validation is pending. At this
base the counts remain **5 experimental integrations / 43 eligible,
0 fully runtime-qualified, 38 pending**. No runtime registration, module
catalog, assembler, existing MobDrops validator or release was changed.

## Compiler proof and anti-inflation gate

The manifest now points to the preserved source, compiler, optional-API,
allocation-test XML and raw build-log receipts. These establish **72 pinned
Kotlin implementation files, 133 Java 25 class outputs and four passed,
unmodified upstream allocation tests**, against actual shared core/IE2 outputs
and the recorded Paper 26.3 build 273 API. These facts do not establish module
registration, distributed packaging, player interactions or gameplay safety.

`scripts/fastmachines_compile_evidence.py` verifies the current source pins
against the historical source tree and compiler inputs, binds all five evidence
digests, checks staged/class inventories, optional compile API identity, exact
test names and XML results, and rejects unsuccessful Gradle completion. A narrow
call from `check_manifest_pins.py` rejects any attempt to convert this compiler
milestone into integration or runtime-validation success. Later changes to the
wrapper or provenance verifier do not change or relabel this recorded run.

The compile wrapper now uses existing `gradle_http_retry.py`, preserving its
bounded, recognized dependency-HTTP retry policy. Compiler, test, checksum and
provenance failures remain failures. The FastMachines workflow always uploads
the unique raw attempt logs, including failed invocations, alongside any
available receipts. The wrapper's failure trap still removes an early compiler
receipt if the final command fails.

Publication follow-through enables setup-java's Gradle dependency cache, keyed
by the tracked upstream pins, compiler overlays and reviewed optional API input
manifests. This reduces repeated repository downloads after the observed HTTP
429/530 interruptions. No source, checksum, compiler, test or provenance step
is conditional on a cache hit; the same exact-head gates still execute.

## Verification

- 40 FastMachines tests passed: 21 existing source/adapter boundary tests,
  16 evidence rejection tests, and three wrapper orchestration tests.
- 27 manifest tests passed, including missing FastMachines proof and attempted
  promotion without registration.
- All 23 existing bounded HTTP retry tests passed.
- Shell syntax, `check_manifest_pins.py`, unchanged non-FastMachines manifest
  rows/scope, and whitespace checks passed.

Independent read-only review identified and closed three semantic receipt
boundaries: implementation source paths must remain actual compilation paths,
optional API classes must remain inside their reviewed provider prefixes, and
both compile and test JAR inventories reject excluded/standalone implementations.
Each has a deliberate altered-receipt regression case; real evidence is unchanged.

The orchestration tests use disposable fake commands only to exercise log
retention, command forwarding and failed-receipt cleanup. They are not compiler
or gameplay evidence. The genuine original Java25 compiler and four allocation
test results remain the immutable local evidence described above; hosted
exact-head CI must execute the actual compiler for the published candidate.

No native server was launched for this metadata/wrapper gate. FastMachines
still requires its shared-host lifecycle, registration and packaging, historical
config/persistence migration, independent Guide/manual-crafting policy behavior,
and actual Paper/Purpur/matching available Folia 26.3+ restart/world, anti-dupe
and scheduler validation. The owner-excluded module was neither imported nor
counted. Standalone repositories, workflows and releases were not changed.

Parent owns GitHub publication, exact-head checks and merge follow-through.

## Reconciled publication base

MobDrops PR #83 subsequently passed all 14 checks at its exact head
`360325bfc2c239f82a760cb99ed86d0c995f871f` and merged as
`55d5c5177730e00bc7156f079566deed73897ddf`. This candidate incorporates that
main. Import and adjacent validator-call conflicts were resolved by retaining
both independent evidence validators; MobDrops' registration proof and anti-inflation gates are
unchanged. Current counts are **6 experimental integrations / 43 eligible,
0 fully runtime-qualified, 37 pending**. FastMachines remains one of those
pending integrations. Historical receipts above retain their actual original
revision; publication still requires fresh hosted source compilation.

The isolated CLI/package-import regression fixture now includes both evidence
helper modules. It continues to require failure when MobDrops native proof is
absent, while the FastMachines compiler proof is independently present.

## Current-head hosted compilation and storage-gate reconciliation

Published source PR #86 at `f0c0d91e43cf6898b1ecc20693441197ac4f3274`
passed both genuine FastMachines compiler jobs: pull-request run `46967927447`
and push run `46967912535`. The first hosted compiler receipt artifact is
`15654776636`, ZIP SHA-256
`285939bf1d253a616fb69c946b64d3e5cc0abd08116a805a724076c54295203f`.
Those results remain attached to that exact earlier head.

Networks storage PR #85 then merged as
`b86224331f0270d7cd691193877ae02075440e2e` after all 16 checks passed,
including both actual populated-storage runs. This source candidate now
incorporates that main, including the new same-artifact native storage gate and
compiler dependency caches. No FastMachines implementation or historical proof
changed in this reconciliation. The new head must pass its own checks before
merge; an older green source job is not evidence for the new head. Counts stay
six experimental integrations, zero fully runtime-qualified and 37 pending.
