# Networks populated-storage CI checkpoint — 2026-12-02

This change automates the existing strict Paper 26.3 populated-storage probe for
each candidate built by the experimental JAR workflow. It does not alter the
Networks implementation, native scenarios, source pins, manifest counts or full
runtime qualification.

## Exact candidate and compiler inputs

The new `paper-networks-storage-roundtrip` job depends on `prototype-core` and
downloads `SlimefunUnified-EXPERIMENTAL-NOT-PRODUCTION` from the **same workflow
run**. Checkout and the native `--revision` both use `github.sha`, including the
actual merge checkout for pull-request runs. The wrapper hashes the downloaded
product and passes that exact digest to the existing native harness. An optional
`--jar-sha256` independently pins a locally supplied hosted artifact.

The six Networks provided APIs currently match the MobDrops observer inventory:
Paper API 26.3 build 273, Adventure API/key 5.2.0, annotations 26.1.0, jsr305 3.0.2,
and Guava 33.6.0-jre. The wrapper requires exact name/hash agreement between
`test-probes/networks/paper-api-lock.json` and the existing
`test-probes/mobdrops/compile-inputs.json`, then reuses
`run_mobdrops_native_ci.obtain_inputs`. There is no second downloader or relaxed
transport/checksum policy. URLs remain the reviewed HTTPS Paper/Maven Central
URLs in that inventory. Any divergence fails before download. The native
compiler independently checks the six actual JARs against its own lock again.

The test-only observer is compiled separately and copied only into a fresh,
isolated server directory. Existing product checks still reject a helper class,
nested dependency JAR, excluded source or unbound Networks runtime receipt in
the distribution. No helper or API is added to the product artifact.

## Execution and evidence

`scripts/run_networks_storage_native_ci.py` creates a new evidence directory,
writes `ci-inputs.json`, and invokes the unmodified
`native_networks_storage_smoke.py` with a new `native/` evidence subdirectory.
The original receipt, server logs, observer compiler receipt and fixture remain
under that directory; the wrapper never edits or synthesizes native proof.
Preparation failures receive only a separate runner receipt, not a false native
result. Nonzero native exit status remains nonzero.

The native subprocess has a maximum 900-second budget. On timeout the wrapper
interrupts the Python harness so its existing `finally`/`Server.stop` path can
preserve evidence and stop Paper. After a 100-second cleanup grace period, its
owned process group is killed if necessary. Timeout remains failure even if the
interrupted child returns zero. The job has a 40-minute outer limit to leave
room for the existing bounded API downloads, native budget and upload step.
The evidence upload uses `if: always()` with 14-day retention.

The existing strict scenarios remain unchanged: real drawer/source-inventory
transfer, 97 stored items across three identities, refusal and reentrancy
checks, all 27 physical inventory slots, actual item metadata/template equality,
read-only raw SQLite inspection, and a clean same-world restart with both
Networks player-policy flags false.

## Verification

- Fourteen new runner tests pass, including changed/duplicate/missing API inputs,
  official URL rejection, exact artifact/revision forwarding, original failure
  evidence preservation, fresh output paths, CLI/package imports, timeout
  cleanup of a real temporary child process and descendant, and same-run workflow
  wiring.
- Five existing download tests and nine existing strict storage-receipt tests
  pass without changing their implementation.
- `git diff --check` passes.

A separate local invocation ran against the independently
downloaded hosted artifact from workflow run `46960232624`, artifact
`15647982946`, actual product checkout
`051d886b84671873466eb7b0c7a8b68d751e65ea`, JAR SHA-256
`4b6e74b52a9e8d26a0a81bbf291a733e8bd61ace6be7bdc70f7b1e291d283eae`.
The wrapper verified the six cached API inputs and the actual observer compiled
with Java 25. The strict native run **FAILED** on PaperVersionFetcher network
timeouts/errors during boot, stopped its server, and did not proceed to a
passing restart. The wrapper propagated exit status 1. Its original receipt,
compiler output and boot log are preserved under
`build/storage-ci-hosted-051d-attempt-1/native/`; the separate runner record is
`build/storage-ci-hosted-051d-attempt-1/ci-inputs.json`. The failure was not
filtered or converted into a passing result. The new CI job must obtain its
own same-run result. This checkpoint does not claim that a later product source
change was tested by that hosted artifact.

Full runtime qualification remains false. This narrow probe does not establish
complete gameplay, migration, automation, comprehensive anti-dupe, crash or
forced-timeout recovery, or Purpur/Folia scheduler safety.

## Publication reconciliation and dependency recovery

The publication candidate is based on MobDrops PR #83 head
`360325bfc2c239f82a760cb99ed86d0c995f871f`, which includes merged Networks main
`65250954240fcd73f7cc337648799edfc1e8690a`. Its six experimental integrations
and zero full qualifications are unchanged. The native job must run on the
new candidate, and the stacked branch must be reconciled with main before merge.

The local failed wrapper receipt and input/exit record are now durable at
`test-probes/networks/evidence/storage-ci-20261202-failed/`, copied byte for byte.
Their SHA-256 values are respectively
`9100bb11362f05504da2de3021e6482a0d73079d8d0527b267e14165b0e24a29` and
`f6e4fc0635de96d2c47fae5654c41b58e7b3a2c67117527599ed0c2ee01fc330`.
Neither file is used as a passing receipt.

Repeated current-head compiler jobs separately failed on Paper repository HTTP
530 and Maven Central HTTP 429 responses before source compilation. A later
read of the same official Paper POM returned HTTP 200. Failed jobs were eligible
for a bounded rerun; their results are never treated as native evidence.

The assembly, IE2, Networks and MobDrops compiler jobs now use setup-java's
documented Gradle dependency cache, keyed by exact source-pin files, reviewed
overlay Gradle inputs and optional-API hash inventories. Native jobs do not
restore a Gradle cache. There is no cache-hit condition that skips source,
compiler, checksum, archive, policy or native gates. All stages still execute
their current candidate checks, and existing bounded HTTP retry behavior is
unchanged. This reduces repeated dependency downloads across compiler jobs
without changing official repositories or accepting unavailable artifacts.

The four workflow files parsed successfully and every cache-key glob matched
tracked inputs. Setup reference:
https://github.com/actions/setup-java/blob/v4/README.md#caching-packages-dependencies

Before publication, all 14 MobDrops checks completed successfully at
`360325bfc2c239f82a760cb99ed86d0c995f871f`, including its original PR assembly
and three native jobs in run `46964506233` and the recovered push jobs in
`46964491892`. Main's separate Networks source run `46963286467` also passed
its single failed-job rerun. MobDrops #83 merged as
`55d5c5177730e00bc7156f079566deed73897ddf`; this candidate incorporates that
main and targets it directly. The prior HTTP failure attempts remain available
and were not converted into passing evidence. Current counts stay six
experimental integrations, zero fully runtime-qualified and 37 eligible
integrations pending. This new storage job still requires its own exact-head
hosted native result before merge.
