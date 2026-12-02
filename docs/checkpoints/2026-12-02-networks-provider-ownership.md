# Networks shared-host ownership preparation — 2026-12-02

Independent narrow follow-up to merged #78 on main 9ddb9da03cf7d6ab852e6c22d54a14bb33c03054. This branch
owns only the Networks compile-stage Doctor and primary key overlays; it
does not activate Networks, change the manifest, or edit Supreme #79,
MobDrops work, or IE2 native testing #77.

The exact Networks pin remains 9757e25a9e7f63588c7d94813dd02323bf3054d9.
Its standalone descriptor uses name Networks, so primary PDC keys derived
from its Plugin identity historically use the networks namespace. The
overlay makes this explicit instead of deriving it from the eventual
Slimefun host. Existing networks-changed fallback keys remain untouched.
The Doctor bridge now keeps the exact successfully registered proxies per
Networks facade identity, binds registrations to getJavaPlugin(), and
unregisters only those proxies. Repeated registration of an already-owned
provider set is guarded; repeated unregister is harmless. All three
upstream Doctor invocation handlers and migration checks are unchanged.

Both source adaptations require exact unique anchors and both paths must
be present in the pinned input. The staged-source receipt records them and
the adapted bytes remain covered by the existing hash verifier. Two new
fixture tests cover ownership, namespace, preservation and anchor drift.
The existing Networks source compilation workflow must run on the new
head; no older green check qualifies it. No local Java 25/network build is
available in this execution environment.

Next: convert entrypoint to a separate SlimefunAddon facade, adapt
localization recipe namespaces and module data/resource paths, track
scheduler/listener/command ownership, and resolve embedded IE2 storage
discovery by exact addon identity. Preserve database shutdown order and
native gates. Counts remain 4/43 integrated experimental and 0 fully
runtime-qualified; Networks remains pending.
