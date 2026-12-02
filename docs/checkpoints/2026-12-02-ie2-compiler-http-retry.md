# IE2 compiler dependency recovery — December 2, 2026

Main `b86224331f0270d7cd691193877ae02075440e2e` had a real IE2 compile
workflow failure before compilation: run `46968931062`, job `143777736235`,
could not resolve Kotlin's 2.3.21 Gradle plugin BOM after Maven Central returned
HTTP 429. The original failure remains in the run's first attempt. One manual
failed-job rerun was requested; other successful jobs were not rerun.
That second attempt passed the actual pinned compiler without source changes:
https://github.com/wickidcow/SlimefunUnified/actions/runs/46968931062/attempts/2.

The IE2 source-only wrapper still invoked Gradle directly. It now calls the
existing reviewed `gradle_http_retry.py`, using a
dedicated persistent attempt-log directory. The exact source pins, compiler
command, Paper 26.3 selector, Java 25 target, exclusion checks and temporary
checkout cleanup are unchanged. Only recognized GET/HEAD dependency failures
with HTTP 429/500/502/503/504 can receive at most three attempts. Compiler,
test, checksum, mixed, unknown and HTTP 530 failures remain failures. No TLS,
repository, checksum or validation requirement is relaxed.

The IE2 workflow always uploads raw attempt logs, including failures. Its path
filters now include the shared retry helper and both relevant regression suites.
Two wrapper tests verify exact command forwarding and persistent logs after
checkout cleanup, and that an actual nonzero simulated compiler exit remains
nonzero without retry. They use disposable orchestration commands, not real
compiler or gameplay evidence. The existing retry suite independently exercises
classification, bounds and refusal cases. Hosted CI must run the actual pinned
mixed-source compiler at the published head.

No addon implementation, module activation, manifest count, native evidence or
standalone repository is changed. Counts remain six experimental integrations,
zero fully runtime-qualified and 37 eligible integrations pending. The separate
Purpur and FastMachines runtime-adapter branches remain independently owned.

Publication reconciles main `e9225f94594f108375d237230f2ba3e6d8be37d1`,
including the completed FastMachines source-only milestone. The two wrapper
tests and all 23 retry tests passed locally on that combined source tree.
These orchestration results do not replace hosted compilation or native tests.

The refreshed main also exposed a separate test race before native execution:
Networks storage run `46971562050`, job `143789854211`, checked that a killed
descendant's `/proc/<pid>/status` existed, but Linux reaped it before the next
read. The test now reads once and accepts only `FileNotFoundError` as the fully
reaped case. A readable live process still fails; other I/O errors still fail.
The production timeout/interrupt/process-group cleanup and strict native receipt
gates are unchanged. The original failed attempt remains in GitHub:
https://github.com/wickidcow/SlimefunUnified/actions/runs/46971562050/job/143789854211.
