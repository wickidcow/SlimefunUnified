# Networks compiler API repository routing — 2026-12-02

The Networks source-only check on PR #82 at
`33b55ec44cf6b641cf172eb871cd0124f0de68bf` failed after two Paper API HTTP 502
responses. Its last attempt asked unrelated JitPack and BG Software Maven
repositories for the synthetic `com.github.wickidcow.release` JEG coordinate,
and received HTTP 401 / a TLS handshake failure. These failures remain failed.
The subsequent workflow retry failed independently on Paper API HTTP 530;
the bounded retry helper correctly rejected that unrecognized status.

`overlay/networksexp/compile.gradle.kts` now uses Gradle `exclusiveContent`
for the exact `com.github.wickidcow.release:SF_JustEnoughGuide` module. It
resolves only the existing official GitHub release asset. Its version,
checksum, compiler-only isolation, artifact layout and inverse-relocation
checks are unchanged. No credentials, replacement mirror, TLS exception or
additional retry status was introduced.

The actual Java 25 / Gradle 9.8.2 repository block was evaluated in an isolated
project with `--refresh-dependencies`. Gradle checked the official asset URL
and the real task verified SHA-256
`8456be1a05715f38536f217ad2136aff18e38b6e9591a41c9814e89d0576253a`.
The task passed in 48 seconds. All 12 existing Networks source-boundary tests
also passed, including preserved-byte staging and refusal of changed inputs.
This focused check does not replace the complete source compile, assembled
artifact gates or native suites required on the new published candidate.

The change affects only Unified's build. The standalone JEG and Networks
repositories, releases and workflows remain read-only. Integration and full
runtime-qualification counts are unchanged.
