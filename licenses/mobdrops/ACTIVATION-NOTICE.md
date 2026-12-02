# MobDrops shared-host activation

This candidate activates the existing source adaptation of MobDrops 1.0.4,
`wickidcow/SF_MobDrops@8943594f006a443ce8a77113f76709c871d03697`.
MobDrops was created by Daniel Walsh / WalshyDev and is maintained here from
wickidcow's pinned source. The original complete MIT license, source inventory
and earlier adaptation notice are preserved beside this notice.

The actual seven Java sources and immutable snapshot store compile in the
shared root source set. The activation bridge invokes that real facade,
retains its scoped cleanup hook before startup, verifies its historical
`SFMobDrops` identity and binds the existing `mobdrops` policy namespace.
The catalog uses the human-facing name MobDrops and preserves author credit.
No standalone plugin wrapper, nested addon JAR or additional runtime dependency
is included. The archived original descriptor is named `upstream-plugin.yml`;
the shared Slimefun descriptor remains the only plugin descriptor.

The historical `plugins/SFMobDrops/config.yml`, all four command labels and
their `sfmobdrops:` forms, OP-default permission, valid drop schemas, immutable
snapshot publication and source facade diagnostics remain unchanged. The
module owns its exact listeners, commands and any permission it creates.
Guide/manual-crafting policy flags do not stop death drops or unload rules.
MobDrops registers drop listeners and definitions, not new Slimefun item IDs.

Source, compiler and packaging receipts describe their own observations.
Activation wiring or a compiled archive does not establish native listener
registration, gameplay behavior, clean restart, Purpur/Folia compatibility or
production readiness. Native evidence remains a separate gate.

Native Paper 26.3 validation found that the Brigadier-backed command map does
not permit iterator removal. The shared facade now snapshots command labels
and removes only labels still referring to its own command through the map's
supported conditional remove operation. Dispatch closes immediately; cleanup
is separately marked complete only after owned aliases, listeners, permission,
snapshot and singleton state are released, allowing a failed cleanup to retry.
No drop matching, probability, namespace, stored config or item identity changed.
