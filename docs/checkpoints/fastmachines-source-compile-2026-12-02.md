# FastMachines: actual source compilation, December 2, 2026

## State and ownership

The isolated FastMachines source-only milestone **compiled successfully** on
Java 25 against Paper **26.3 build 273 stable**, pinned core source, and actual
IE2 source outputs. All 72 Kotlin implementation files compiled into **133
FastMachines classes**, and all **four unmodified upstream allocation tests**
passed with zero failures/errors/skips. The 21 source-boundary and adapter tests
also passed.

FastMachines is **not registered, packaged, integrated, or runtime-qualified**.
The compile path builds no server JAR, and all child archive tasks are disabled.
The source-only `AbstractAddon` entrypoint is never instantiated. This change
does not alter integration counts, the module catalog, policy bindings, common
assembly, existing workflows, or the integration manifest. At the authorized
stacked base the manifest remains **5 experimental integrations / 43 eligible,
0 fully runtime-qualified, 38 eligible integrations pending**, including
FastMachines. These base counts do not substitute for a fresh main refresh.

Worktree base: `b048eff7851bf044ddd639b62b9c7d2251d9bf0f`; branch:
`integration/fastmachines-source-20261202`. Fresh read-only repository checks
found no FastMachines PR/branch or active ownership note. Main was still
`981fef93eb990e0d11ea047e20c336ce0a66bcf4` at the final ownership refresh; open
PRs were #77, #79, #81, #82, and #83. Supreme #79 and Networks #81 remain under
separate ownership. Parent coordinates publication and exact-head CI.

No GitHub writes, server launches or releases were performed by this worker.
All standalone repositories and releases remain unchanged. The owner-excluded
module is absent from source/class/API inputs and is never counted as pending.

## Exact source and adaptations

| Input | Exact commit |
| --- | --- |
| FastMachines (`wickidcow/SF_FastMachines`) | `695ac4e5a8a0b3dcfc114c97b6a4f43c6254d1b6` |
| Shared core | `f04d8077f496b5cc5e9f76bda4f8d47b5040a7c8` |
| InfinityExpansion2 | `5ef7e82dc745f0e27bfc33717ab55e012e9ce567` |

FastMachines source tree: `c2187aad6368d2f2163b95c9a78374beff4d0bc6`.
The complete GPLv3 text and ybw0014 / AlbionMC attribution are retained,
including Final_Root / FinalTECH and Sefiraat / Networks source credits.
See `licenses/fastmachines/NOTICE.md` and `sources.json` for exact license blobs
and dependency review.

Five source files receive explicit compatibility changes; all remaining source
bytes, eight resource files, original headers, recipes, config defaults, `FM_`
identities and namespaces are preserved:

1. Three imports use the unrelocated shared Dough package instead of a released
   core JAR's shaded package.
2. `FastMachineCache.kt` uses `BlockPosition(menu.location)` and
   `pos.toLocation()`. Actual GuizhanLib-KT 0.2.0 bytecode verified these are
   exactly the operations performed by its old relocated-type extensions.
3. `ItemExt.kt` drops its pre-1.20.5 potion branch and retains its existing
   modern `basePotionType` comparison for the 26.3 minimum.

Staging checks the exact Git HEAD/tree/blob bytes, complete source/resource/test
inventory, license text, source collisions and anchors before writing. An
always-run gate verifies all **96 staged inputs**, extra/missing entries,
symlinks, shared build/settings hashes and source-only receipt state. A failed
probe removes any old successful compiler receipt, including failures after
the receipt task.

Optional IE1, SlimeFrame and Translation API binaries have complete SHA-256
pins and no transitives. Derived compiler-only views retain provider packages
and license resources, map old shaded type references and exclude unrelated
classes, descriptors and nested JARs. Neither original nor derived APIs enter
the root dependency/packaging graph. No released core, IE2 or FastMachines JAR
is accepted on the compile classpath.

The unavailable upstream Translation `e6da231617` artifact is not silently
substituted as runtime code: the existing exact shared IE2 `e03b01a7b7` API is
used only for compilation. Five used API classes are byte-identical in source;
the sixth retains all used public signatures and differs in a comment and an
item-name registration body. Both source commits and all six compared blobs
are recorded in `licenses/fastmachines/sources.json`.

## Actual evidence and validation

The unaltered local receipts, test XML and successful build log are retained in
`docs/checkpoints/fastmachines-source-compile-2026-12-02/`:

| Evidence | SHA-256 |
| --- | --- |
| Source receipt | `76efe7361fa4624480155533e90ad155399fc46c95313d1662290d016f56cd85` |
| Compiler receipt | `d415a177382a9a8346698019b4b74e93c5fcff8fd8db98ddb5f11ce4f3428922` |
| Optional API receipt | `619d2cb54be035b844fae603da08281119e1d04069fee1445d43be59db4f8e14` |
| Four upstream allocation tests | `401e8086e5190fbacc95db18c176aebd87b32d8e89bb03645c5cfec1889b0884` |
| Successful Gradle log | `24d43d4d543478fd769eb39ce6b9b8069bf9f313a92f1818dbfa94d1d2d55d1f` |

Actual Paper API file: `paper-api-26.3.build.273-stable.jar`, SHA-256
`11906d2b9252f426c55c95fde27f8b799dd603104e36eca4b2f2162673d9a227`.
The compiler receipt hashes all 133 Java-25 class outputs, all compile/test
JAR inputs, original/derived optional API views, the real shared core and IE2
entrypoint class files, and the exact source receipt/test result. It records
`runtime_registered=false`, `artifact_built=false`, and
`runtime_qualified=false`.

Commands validated locally:

```text
python3 -m unittest discover -s tests -p 'test_fastmachines*.py' -v
python3 scripts/check_manifest_pins.py
bash -n scripts/compile_fastmachines_probe.sh
bash scripts/compile_fastmachines_probe.sh
```

The final compiler invocation used direct Gradle 9.8.2 / Java 25, two workers,
1536 MiB heap, in-process Kotlin 2.3.21, and offline resolution. Core and IE2
were genuinely compiled in attempt 3; the final run reused their valid Gradle
source-task cache outputs and freshly compiled FastMachines and its test class.
The normal workflow uses online dependency resolution. For this environment,
the three identical SHA-bound optional API binaries and official unmodified
Maven Central test POM/module/JAR files were recovered to separate local input
directories. No Gradle cache metadata was edited and no source/receipt gate was
bypassed. `FASTMACHINES_PROBE_OFFLINE`,
`FASTMACHINES_COMPILE_API_DIRECTORY`, and `FASTMACHINES_TEST_REPOSITORY` select
that explicit local recovery path; both compiler and test JAR hashes remain in
the receipt.

Earlier attempts remain failures: attempt 1 found a Gradle Kotlin DSL import
shadowing error; attempt 2 hit Java network transport failure at Spigot's
repository; attempt 3 exposed the real relocated BlockPosition API mismatch.
Their successful-receipt outputs were removed. The final attempt 4 returned
exit 0 in 39 seconds. Exact-head hosted CI remains required after parent
publication; this local proof does not claim a hosted check passed.

## Next runtime work and limits

FastMachines still needs a scoped shared-host facade replacing standalone
plugin lifecycle assumptions, preserved `plugins/FastMachines` resources and
config behavior, registration/duplicate ownership checks and source packaging.
Its library loader, bStats startup, broad plugin-task cancellation and plugin
manager provider checks need explicit shared-host adaptation. Its custom
manual-craft path must use the separate OP-bypass policy without blocking
automation, existing items or machines; Guide behavior needs independent
coverage. None of those runtime changes are enabled here.

Native Paper/Purpur and available matching Folia 26.3+ boot/restart,
world/storage round-trips, migration, anti-dupe and scheduler-safety tests are
**NOT_RUN for FastMachines**. The four allocation tests are algorithm tests,
not native gameplay validation. Full runtime qualification and stable release
readiness remain false.
