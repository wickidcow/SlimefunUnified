# Networks source compilation provenance

This milestone compiles the Networks source from
`wickidcow/SF_NetworksExp@9757e25a9e7f63588c7d94813dd02323bf3054d9`
(Networks 1.0.68). It does not build or distribute a Networks/Unified server
artifact and does not register Networks in the shared host.

## Networks authors and source

Networks originates with **Sefiraat**. The maintained source preserves the
NetworksExpansion history and credits **SlimefunGuguProject contributors,
ytdd9527, balugaq, yitoudaidai, tinalness, and wickidcow**. See the complete
upstream README retained under the disposable child's `provenance/upstream`.
The original plugin authors are Sefiraat, balugaq, ytdd9527, and wickidcow.

The source is accompanied by its exact GPL version 3 license text in
`COPYING-GPLv3.txt`. Every staged source/resource file receives its original Git
blob ID and original/staged SHA-256 values in `source-receipt.json`. Upstream
headers and resource bytes are preserved. Unified's only source modification
in this milestone maps 78 Dough and 8 PaperLib imports from released-core
relocations to the original library packages used during compilation.
No gameplay code, item ID, persistent key, namespace, recipe, or data path is
changed. The standalone build/settings files and 289-ID historical baseline
are retained as provenance, not executed as the shared build.

## SefiLib 0.2.6

**Sefiraat's SefiLib**, `dev.sefiraat:SefiLib:0.2.6`, is the one additional
library Networks will require at eventual runtime. At this milestone it is
compile-only and non-transitive. Its published POM identifies GPL-3.0; its
exact source commit is `b440dded163990b7b51d5cc4839ce45262867a79`.
All 44 published Java source files were compared to that commit after newline
normalization. The same complete GPLv3 text covers its license notice; keep
this separate component attribution even though the license bytes match
Networks' license.

The binary has 53 SefiLib classes and does not embed another library or a
LICENSE/NOTICE file. The compile gate verifies the exact binary SHA-256 from
`sources.json`. Do not use SefiLib's moving master branch as 0.2.6 provenance.
Its transitive Dough 1.2.0 and fat FindBugs annotations 3.0.1u2 dependencies are
disabled; this probe uses the shared Dough and explicit JSR305 instead.

## Existing shared and optional dependencies

bStats 3.2.1 (MIT) and MorePersistentDataTypes 2.4.0 (Apache-2.0) already belong
to the core/IE2 dependency set. The child uses those existing files and adds
no duplicate copy or relocation. Their original notices remain part of the
existing shared packaging work. The Networks compile project itself disables
all archive tasks, so this milestone is not a new distribution of them.

Optional provider APIs remain non-transitive compile-only inputs. The child
keeps Networks' mcMMO 2.3.000 and Lombok 1.18.46 out of the root graph; it uses
SlimeHUD 1.3.0 to match IE2. The compile receipt records all actual JAR digests.
An eventual shared artifact still needs its own duplicate/service/resource,
runtime linkage, license packaging, lifecycle and platform gates. This source
compilation receipt makes none of those runtime claims.
