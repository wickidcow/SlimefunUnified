# Networks shared-host runtime candidate

This candidate source-compiles Networks 1.0.68 from
`wickidcow/SF_NetworksExp@9757e25a9e7f63588c7d94813dd02323bf3054d9` into the
one Slimefun Unified artifact. Networks retains its `SlimefunAddon` identity,
original packages, credits, item IDs, `networks`/`networks-changed` persistent
keys, and `plugins/Networks` data directory. The shared Bukkit host supplies
only platform handles. The module's policy ID remains `networks`; its source
and provenance directory is `networksexp`.

The original Networks authors are Sefiraat, balugaq, ytdd9527, and wickidcow.
The historical source-compilation review and further contributor credits remain
in `NOTICE.md`. The exact original GPLv3 license text is in `COPYING-GPLv3.txt`.
The complete source revision and adapted-file hashes appear in the packaged
source receipt. Upstream source headers and resource bytes remain intact.

This artifact also bundles Sefiraat's SefiLib 0.2.6 (GPLv3), original binary
SHA-256 `2f3c4d7c530504321462ccc4c710040b8db22a4564ed9c164248484fdee426c3`,
from source commit `b440dded163990b7b51d5cc4839ce45262867a79`.
It is non-transitive; the existing shared Dough, bStats and
MorePersistentDataTypes libraries are reused. Their complete notices remain
in the shared core/IE2 license entries.

The child compiler's checksum-pinned inverse-relocated optional API views are
build inputs only. They are not bundled implementations or runtime inputs.
Only the child's actual compiled classes/resources and the original SefiLib
runtime library enter Shadow. Optional providers remain separate plugins.

The runtime overlay adapts the standalone entrypoint to module-owned startup,
tasks/listeners/services and shutdown, scoped resources, exact embedded IE2
ownership, the original reflective IE1 transport path, and shared player
Guide/manual crafting policy. It does not change stored amounts, item IDs or
data formats. The source/compile receipts are not proof of registration,
gameplay correctness, forced-crash durability or Folia region-thread safety.
