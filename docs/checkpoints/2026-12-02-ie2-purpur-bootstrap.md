# IE2 Purpur 26.3 bootstrap and restart — December 2, 2026

**Actual local result: `PURPUR_BOOT_RESTART_REGISTRATION_PASSED`.**

The first attempt ran the unmodified source-built main artifact on official
Purpur 26.3 build 2661 through two clean boots in a newly created localhost-only
fixture. Each boot produced two fresh API observations and full IE2/core
diagnostics. All 248 registered/enabled IE2 items, 88 exact-once mob-card
recipes, four sentinels and the canonical item-ID digest remained unchanged.
Duplicate/missing/invalid recipe and registry-conflict counters were zero.
Both guide visibility and ordinary-player manual-crafting flags were false on
restart. These flags did not unload the module.

Both native processes exited 0, with no strict ERROR/SEVERE or combined-host
database-drain failures. Core readiness was finalized and healthy, and restart
acknowledged the previous clean shutdown. All three actual loaded world UUIDs
were unchanged. No native server remained after completion; the shared local
native-server slot was released.

## Actual provenance

| Input or evidence | Exact identity |
| --- | --- |
| Product producer | Main push [run 46966932505](https://github.com/wickidcow/SlimefunUnified/actions/runs/46966932505), all four jobs successful |
| Actual product checkout | `55d5c5177730e00bc7156f079566deed73897ddf` |
| Product source tree | `240307c625e31ee55cd8a9f1f5a094fc20e816b8` |
| Product artifact | `15652732038`, `SlimefunUnified-EXPERIMENTAL-NOT-PRODUCTION` |
| Artifact ZIP SHA-256 | `5c2b3c62e04c60010beb8080a076fb72f2739b149a6b9293739ff492ecb9147e` |
| Actual Unified JAR SHA-256 | `06a3b7937f1cd0b4788ee1b2c05670d871e3febc7ec0c527693284a63c596b59` |
| Official Purpur target | `26.3`, build `2661`, successful build metadata |
| Publisher's Purpur MD5 | `555bf273fec88a7d0912c4de918b1f3f` |
| Independently computed Purpur SHA-256 | `2497b774580107ff0b9bc14fed86e87282162f9971fdaa3dd6836304b03dbcc5` |
| Actual running server API | `Purpur`, `26.3-2661-86a804a (MC: 26.3)`, Bukkit `26.3.build.2661-stable` |
| Original raw native receipt SHA-256 | `4f9411984c89fdff844aab5f03d172ef0d9509cb4f0bd250954c853543ce9b90` |
| Executed new harness SHA-256 | `0f5707332e552b28394047a10476495c7881f7fbebb7bf24cddd6dac4570a352` |
| Actual separate observer JAR SHA-256 | `f02aa22bcbdc7dee7fcd165f745047affa1388527ce9bfe71f6938b95d403058` |

The API publishes MD5, not SHA-256. The official HTTPS download first matched
that MD5; the exact SHA-256, byte size and embedded Minecraft/Java metadata were
then checked independently and pinned. The exact official metadata is retained
under `integration/native/`. No availability failure was converted into a pass.

The original native receipt and logs are retained at
`test-probes/ie2-purpur/evidence/purpur-2661-main-55d5c517/`. Original logs are
losslessly compressed with deterministic gzip metadata; their decompressed
bytes and SHA-256 values equal the actual server logs. They were not filtered.
The associated `provenance.json` identifies both the hosted product producer
and the separate local test execution, including compiler inputs, unchanged
Paper helper, registry baseline and new test-source hashes.

The product's revision remains `55d5c517…`. The new harness was executed locally
from this isolated branch and is bound by its source hash. No hosted Purpur CI
run or later product head is claimed. Main subsequently advanced through the
unrelated FastMachines source-only PR #86; that does not relabel this proof or
justify repeating its already completed native run.

## Isolation and review

The branch is `test/ie2-purpur-bootstrap-20261202`, based on the stated main
revision. Before editing, the live PR #77 head, activity, body, comments and
checkpoint were read. It remained a draft at
`a2f109e442728f9701cc82e217e9495f9319abd6`, unchanged since its earlier old-artifact
test, with no exclusive active ownership note for this independent current-main
target. Its branch, workflow and receipts were not edited. PR #85 storage work,
PR #86 source publication, standalone repositories and releases were untouched.

The new Purpur-specific harness imports the existing bounded server controller
and error/readiness logic without changing the Paper harness or accepting
Purpur as Paper. A tiny separate observer reads actual Bukkit server/world API
values; it never enters Unified.jar and performs no gameplay mutation. It does
not request the console version command or suppress background errors. No
product descriptor change or Folia override was used.

Before launch, the downloaded actual product passed the core/IE2, Networks,
MobDrops and owner-exclusion archive gates. The observer genuinely compiled
with Java 25 against the six hash-pinned provided APIs; the compiler receipt
continues to identify that compiler-only stage as `native_execution: NOT_RUN`,
while the distinct outer receipt records the actual subsequent native pass.

All **15 focused boundary tests** passed. They cover wrong platform/build/Java,
metadata/checksum changes, invalid or external world identity, duplicate/stale
responses, registry/recipe drift, independent policy failures, stop-on-failure,
strict log rejection, candidate mismatch and refusal to overwrite evidence.
A separate read-only reviewer inspected the code, actual logs and receipt and
independently recomputed artifact/server/helper/source/log hashes; no concrete
false-pass, cleanup or provenance blocker was found.

## Qualification limits

This adds Purpur bootstrap, IE2 registration and clean world-identity restart
coverage. It is not a saved item/machine world round-trip or gameplay test. Full
migration, Guide/manual crafting/OP bypass, automation, anti-dupe, crash recovery
and matching Folia scheduler-safety qualification remain incomplete. Other
addons' behavior is not certified merely because the combined artifact booted.

Full runtime qualification and stable release readiness remain false. Full
platform qualification states and counts are unchanged: **six experimental
integrations, zero fully runtime-qualified, 37 eligible integrations pending**
at the tested base. All 43 eligible addons still require their complete gates.

## Publication follow-through

The publication branch reconciles main `d67c1d934ce990b205e93deef41c1fe12ac65e68`
without changing the original native harness, observer or receipt. The manifest
and platform ledger now link this partial bootstrap evidence while retaining
pending/UNTESTED full-qualification states and the original Paper evidence.

A new Purpur job consumes the same workflow's newly assembled product and
records its actual checkout revision and JAR digest. It uses the unchanged
strict harness, a 1,000-second interrupt budget plus 100-second kill grace,
and always uploads original evidence, including failures. This future hosted
job is separate from the preserved first local result. Two additional tests
bind that CI artifact/timeout boundary and the original evidence bytes and
qualification limits; the complete local suite now contains 17 tests.
