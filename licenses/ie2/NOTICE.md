# InfinityExpansion2 shared-runtime dependency notices

This experimental SlimefunUnified build compiles InfinityExpansion2 source directly
into the host. It contains no standalone addon JAR. Actual dependency bytes and
the complete Kotlin inventory are recorded in unified/runtime-libraries.json.
The adjacent sources.json records each license's immutable URL and original Git
blob SHA; the artifact verifier checks the original bytes. Preserve these notices.

| Component | Version/source | License and attribution |
| --- | --- | --- |
| InfinityExpansion2 | 5ef7e82dc745f0e27bfc33717ab55e012e9ce567 / 2.0.23 | GPLv3; ybw0014, Mooy1, wickidcow and contributors; module COPYING-GPLv3 |
| GuizhanLib Java | 2.5.0; edd5ecd84c822118279c06c3f12597d53d751264 | GPLv3; ybw0014; guizhanlib-GPLv3.txt |
| GuizhanLib Kotlin | 0.2.0; 67a8ca45134d191021e93c2a132f0f8d14ab2502 | GPLv3; ybw0014; guizhanlib-kt-GPLv3.txt |
| sf4k-derived builders | attribution retained in IE2 and GuizhanLib Kotlin | Apache-2.0; Seggan; sf4k-Apache-2.0.txt |
| Kotlin stdlib and reflect | 2.3.21; fea1ad8c18995b80d1ca0e3917056104613d23db | Apache-2.0 and incorporated notices; JetBrains and contributors; kotlin-* files |
| MorePersistentDataTypes | 2.4.0 | Apache-2.0; Copyright 2022 Alexander Majka (mfnalex) / JEFF Media GbR; full Apache text in kotlin-LICENSE.txt |
| Embedded PaperLib | 1.0.8; 5dbbdef14bb4aa174dfc03b609ade1a8040431ef | MIT; Copyright 2018–2020 PaperMC; PaperLib-MIT.txt |
| Embedded Libby | 1.3.1; 78a536ee2a7d2c1831c168788d242e6d53670f21 | MIT; Copyright 2019 Matthew Harris; Libby-MIT.txt |
| Embedded JSR305 | 3.0.2 | Apache-2.0; FindBugs/JSR305 contributors; kotlin-LICENSE.txt |
| JetBrains annotations | resolved version in runtime receipt | Apache-2.0; JetBrains; kotlin-LICENSE.txt |
| SlimefunTranslation MessageFactory adaptation | e03b01a7b7fc62ccb36fa2e7ef7d6193d7f28ee8 | GPLv3; ybw0014; attribution in UnifiedMessages.kt; guizhanlib-GPLv3.txt |

SlimefunTranslation and SlimeHUD are compile-only APIs, not bundled implementations.
The IE2 message helper is a documented source adaptation using the original addon
identity. Unified's staging scripts and overlay/ie2 contain lifecycle, resource,
config, namespace, task ownership, policy and optional-provider modifications.
Standalone source repositories, workflows and releases remain unchanged.

Kotlin remains unrelocated and unminimized for reflective item construction.
Its incorporated GWT, Guava, ThreeTenBP, Boost and protobuf notices accompany the
Apache license. GuizhanLib aggregate embeds the minecraft/updater modules; their
duplicate core dependency inputs are removed before shading.

Corresponding source: the exact revisions above and the SlimefunUnified commit
producing this build. GuizhanLib Kotlin's aggregate sources JAR is incomplete;
use its pinned source repository or versioned guizhanlib-kt-common,
guizhanlib-kt-minecraft and guizhanlib-kt-slimefun source artifacts.

Dependency/source provenance is separate from Paper/Purpur/Folia 26.3+ gameplay
qualification. No stable or production-readiness claim is made.
