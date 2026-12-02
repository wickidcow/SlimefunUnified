# Supreme combined-source compile checkpoint — 2026-12-02

Base main: cb410ae492a1082442a3d5f6d4ca5e27a148576b (IE2 #76 merged). The
Networks source branch is separately owned; do not overwrite its work. Draft
#77 is independently owned and remains untouched. This isolated Supreme branch
is independent preparation while Networks and IE2 platform validation proceed.

Supreme baseline 17693b1eec0ef15f198c86a5803f6e5dbd085074 (1.0.20), GPLv3.
Original authors RelativoBR, Especttra, WilianSantosBR and Mynothauro; original
community and maintenance credits remain in the source and README. POM uses
provided Paper, Slimefun, jsr305 and Lombok (annotation processor); JUnit,
Mockito and MockBukkit are test-only. The pinned core already provides the
first four compile inputs. Supreme contains 125 Java files, an embedded subset
of GuizhanLib, config and three language files. Review embedded-source notices
before distribution; this probe produces no artifact.

The combined compile stages pinned source with the current IE2 mixed source
set, reverses standalone shaded imports, isolates original config/language
resources with checked blob IDs, retains license bytes, rejects path collisions,
and changes both Supreme Doctor provider bridges to unregister their exact
proxy instead of all shared-host services. Neither the standalone descriptor
nor any startup hook is imported. Java 25 / Paper 26.3 only. No older runtime
targets or modifications to upstream repositories.

Exact-head CI must pass before this is considered a successful compile. This
is not a shared-host entrypoint, native registration, or a gameplay pass.
Next: repair any compile failures, replace JavaPlugin entrypoint with a distinct
SlimefunAddon facade and preserve historical data/config/language namespaces,
commands, provider lifetimes and original ID-mode settings. Review namespaced
keys, custom manual crafting, machine checkpoints, migration and scheduler
ownership before assembly and isolated native registration. Do not change the
manifest's integrated count until compiled and registered.

Counts remain 4 integrated experimental / 43 eligible, 0 fully runtime-validated,
39 eligible pending, including Supreme. No stable release.
