# IE2 storage CI checkpoint — 2026-12-02

Initial publication base: main `1a5cd060f709a404ddeaec581418eb9e9e5d3d48`.
Reconciled with [scheduler PR #91](https://github.com/wickidcow/SlimefunUnified/pull/91)
after its 19 exact-head checks passed; publication now targets main
`00b01d17a077da4454345fe6742c565eedfff590`. The original native artifact and
tested revision below remain unchanged.
The independent observer implementation began on main
`765c7d6cf0688094cb9eb303139c59fb529de56c`; its original compile receipt is
preserved. Native results are recorded separately under `test-probes/ie2-storage`.

The experimental assembly workflow now contains a separate
`paper-ie2-storage-roundtrip` job. It checks out the actual `github.sha`, downloads
only the product from that same workflow run, computes its exact digest, and
passes both identities to the strict IE2 observer. No older successful artifact
or source revision is substituted. The helper remains outside the product JAR.

`scripts/run_ie2_storage_native_ci.py` requires IE2's six provided API hashes to
agree with the reviewed downloader inventory before fetching anything. It reuses
the already tested process-group runner: a 900-second limit, an interrupt to
allow normal stop/evidence capture, then a bounded descendant kill if needed.
Input and exit evidence is separate from the untouched native receipt. Earlier
evidence directories cannot be overwritten. CI always uploads native evidence,
including failed attempts, and does not tolerate a failing native exit. The
40-minute outer job budget allows the six uncached API downloads, bounded native
execution, cleanup grace and evidence upload to finish without truncating them.

Local checks: seven new CI boundary tests, ten observer/evidence receipt tests and the
14 existing bounded-runner tests passed. Hosted results must be checked on the
actual publication head before merge. CI wiring alone is not native evidence.

Counts remain **6 integrated experimental / 0 fully runtime-validated / 37
eligible integrations pending**. The eligible target remains 43; the excluded
addon is not imported or counted. Paper/Purpur/Folia full qualification, player,
migration, complete anti-dupe and scheduler gates remain open.

The preserved native Paper result passed on actual main `1a5cd060f709a404ddeaec581418eb9e9e5d3d48`,
using product SHA-256 `06a3b7937f1cd0b4788ee1b2c05670d871e3febc7ec0c527693284a63c596b59`.
The original receipt SHA-256 is `76fefe6d80e76994b868575091a91a72f740ce0ea910cbda72dc62b68a2ebdd2`.
Root independently replayed both raw protocol responses, compared every saved
item tag, checked strict logs and SQLite receipts, and verified all 46 indexed
evidence files. Three earlier failed attempts remain failures. This proof is
not relabeled as the later publication head; hosted CI must test its own product.
