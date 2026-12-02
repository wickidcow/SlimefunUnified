# FastMachines source compilation provenance

This is an experimental source-compilation milestone. FastMachines is **not
registered, packaged, integrated, or runtime-qualified** by this path.

## Source and attribution

- Addon: **FastMachines**; original creator **ybw0014**, AlbionMC maintenance.
- Source: `wickidcow/SF_FastMachines` at
  `695ac4e5a8a0b3dcfc114c97b6a4f43c6254d1b6` (tree
  `c2187aad6368d2f2163b95c9a78374beff4d0bc6`).
- License: GPLv3; the complete original `LICENSE` is retained byte for byte as
  `COPYING-GPLv3.txt`. Upstream README, build metadata, source comments and all
  eight resources are retained in the staged provenance/source tree.
- Upstream credits to **Final_Root / FinalTECH**, **GuizhanCraft/FastMachines**,
  the Slimefun community, and **wickidcow / Slimefun Legacy** remain intact.

## Unified changes, December 2, 2026

All 72 Kotlin implementation files and the actual upstream allocation test file
are staged from verified Git objects into an isolated source project. Three
import statements in `GuiItems.kt`, `BaseFastMachine.kt`, and
`StackedAncientPedestal.kt` change from the released core's relocated Dough
package to the original package used by the compiled shared core sources. The
obsolete pre-1.20.5 `PotionData` branch in `ItemExt.kt` is removed by an exact
anchor, preserving its existing modern `basePotionType` comparison for 26.3.
Its attribution to Sefiraat / Networks remains intact. No
recipe, item key, config default, namespace, localization, or machine algorithm
is changed. The runtime `FM_` item prefix is unchanged.

The real compiler also exposed GuizhanLib-KT's `position`/`location` extensions
returning the standalone core's relocated BlockPosition type. In
`FastMachineCache.kt`, anchored changes use the same operations directly:
`BlockPosition(menu.location)` and `pos.toLocation()`. The exact GuizhanLib-KT
0.2.0 bytecode was inspected: its Location extension constructs BlockPosition
with that Location; its reverse extension calls `toLocation()`. No coordinates,
world identity, charge key, or cache equality behavior changes.

Compilation targets Java 25 and Paper 26.3, using the shared Kotlin 2.3.21
compiler. The upstream build's older runtime targets and standalone plugin
packaging tasks are not applied. The original descriptor is retained below
`unified/addons/fastmachines/` solely as provenance, never as a root descriptor.
All child archive tasks are disabled. No external Slimefun, IE2 or FastMachines
implementation JAR is accepted on its compile classpath.

The source-only entrypoint remains upstream's `AbstractAddon` subclass. It is
compiled but never instantiated. Its standalone library loader, metrics startup,
global plugin-task cancellation, and plugin-manager integration checks still
require explicit shared-host lifecycle adaptation before runtime activation.
The four upstream allocation tests exercise ingredient allocation only; they do
not establish native crafting, anti-dupe, persistence, or scheduler safety.

## Dependency review

The existing core/IE2 source build provides GuizhanLib 2.5.0, GuizhanLib-KT 0.2.0,
Kotlin stdlib/reflect 2.3.21, Libby and bStats 3.2.1. Their existing license/source
records remain in `licenses/ie2/` and the pinned core; this milestone introduces
no new eventual runtime library. FastMachines declared bStats 3.1.0 and Kotlin
2.4.10 upstream; the compiler receipt identifies the actual shared inputs.

Optional compile-only providers have transitives disabled, original artifact
SHA-256 pins, and full source-license records in `sources.json` and
`compile-api-inputs.json`:

| Provider | Exact source used for API review | License |
| --- | --- | --- |
| InfinityExpansion | `SlimefunGuguProject/InfinityExpansion@bebf0bd0f9b11bd1a1a4fd9253f0e91bfc4273b3` | GPLv3 |
| SlimeFrame | `VoperAD/SlimeFrame@8af2379a0142c4c7235c74338891e84805145d06` | GPLv3 |
| SlimefunTranslation | Shared IE2 API `GuizhanCraft/SlimefunTranslation@e03b01a7b7fc62ccb36fa2e7ef7d6193d7f28ee8`; upstream declaration `e6da231617cc84d6b1ee54f59d1e6efc2080ece1` | GPLv3 |

The declared Translation artifact returned HTTP 403 at its Maven host and 404
at the checked JitPack paths during this run. The existing shared IE2 API has
identical source for five of the six FastMachines-used API classes. The sixth,
`TranslationConfiguration`, preserves used public signatures but differs in a
return-value comment and an extra item-name registration loop. Only its API is
used here; this is not a runtime behavior substitution or bundled Translation
implementation. Each compared source blob is recorded explicitly.

ASM 9.9.1 is a build tool only (BSD 3-Clause, existing source/license record in
`licenses/networksexp/`). It creates derived compiler views that reverse the
released core's shaded package references, retain provider API class packages
and license resources, and omit other classes, descriptors and nested archives.
Original and derived hashes are recorded. Neither optional JARs nor derived
views enter root configurations or a server artifact. FastMachines has no
direct SlimeHUD source import; the shared IE2 source compile already supplies
its reviewed SlimeHUD API.

All source repositories used for this work remain unchanged. Full runtime
integration still needs a scoped facade, source registration and exact module
ownership, historic data/resources, independent Guide/manual-crafting policy
paths, and actual 26.3+ platform validation.
