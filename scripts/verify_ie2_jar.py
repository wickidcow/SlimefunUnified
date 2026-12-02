"""Validate IE2's source/resource identity and shared runtime packaging."""
import hashlib
import json
import re


def verify_ie2(z, pin):
    names = set(z.namelist())
    root = "net/guizhanss/infinityexpansion2/"
    required = {
        root + "InfinityExpansion2.class", root + "InfinityExpansion2$Companion.class",
        root + "implementation/IEItems.class", root + "implementation/setup/DynamicItemSetup.class",
        root + "core/migration/LegacyMigrationService.class",
        root + "utils/UnifiedAssets.class", root + "utils/UnifiedPrimaryConfig.class",
        root + "utils/UnifiedScheduler.class", root + "utils/UnifiedMessages.class",
        root + "utils/UnifiedGuidePolicy.class",
        root + "utils/UnifiedDiagnostics.class", root + "utils/UnifiedItemLoading.class",
        root + "utils/UnifiedIntegrationListener.class",
        "kotlin/jvm/internal/Intrinsics.class", "kotlin/reflect/jvm/internal/ReflectionFactoryImpl.class",
        "kotlin/reflect/full/KClasses.class",
        "io/github/thebusybiscuit/slimefun4/libraries/guizhanlib/kt/slimefun/items/builder/ItemRegistry.class",
        "io/github/thebusybiscuit/slimefun4/libraries/morepersistentdatatypes/DataType.class",
        "unified/addons/infinityexpansion2/source.sha", "unified/addons/infinityexpansion2/COPYING-GPLv3",
        "unified/addons/infinityexpansion2/config.yml", "unified/addons/infinityexpansion2/lang/en.yml",
        "unified/runtime-libraries.json", "unified/licenses/ie2/sources.json", "unified/licenses/ie2/NOTICE.md",
    }
    missing = required - names
    if missing:
        raise ValueError("Missing IE2/runtime entries: " + repr(sorted(missing)))
    forbidden_prefixes = (
        "net/guizhanss/slimefuntranslation/", "io/github/schntgaispock/slimehud/",
        "net/guizhanss/guizhanlib/", "net/byteflux/libby/", "com/jeff_media/morepersistentdatatypes/",
        "io/papermc/lib/", "org/junit/", "org/mockito/", "org/mockbukkit/",
    )
    forbidden = sorted(n for n in names if n.endswith(".jar") or
                       (n.endswith(".class") and n.startswith(forbidden_prefixes)))
    if forbidden:
        raise ValueError("Nested addon, optional provider, test, or unrelocated runtime: " + repr(forbidden[:10]))
    if sorted(n for n in names if n == "plugin.yml" or n.endswith("/plugin.yml")) != ["plugin.yml"]:
        raise ValueError("IE2 must not add a second standalone plugin descriptor")
    if z.read("unified/addons/infinityexpansion2/source.sha").decode().strip() != pin:
        raise ValueError("IE2 source receipt mismatch")
    entry = z.read(root + "InfinityExpansion2.class")
    if b"slimefun/addon/AbstractAddon" in entry or b"slimefun4/api/SlimefunAddon" not in entry:
        raise ValueError("IE2 must implement SlimefunAddon instead of extending standalone AbstractAddon")
    core = z.read("io/github/thebusybiscuit/slimefun4/implementation/Slimefun.class")
    if b"net/guizhanss/infinityexpansion2/InfinityExpansion2" not in core or b"unified-ie2" not in core:
        raise ValueError("IE2 start/stop lifecycle is absent from the shared host")
    meta = z.read("plugin.yml").decode()
    for token in ("api-version: '26.3'", "infinityexpansion2:", "aliases: [ie, ie2]",
                  "infinityexpansion2.command.doctor:", "infinityexpansion2.command.guide:"):
        if token not in meta:
            raise ValueError("IE2 command/platform metadata missing: " + token)
    namespace = root + "utils/bukkitext/NamespacedKeyExtKt.class"
    if b"infinityexpansion2:" not in z.read(namespace):
        raise ValueError("IE2 historical namespace missing")
    libraries = json.loads(z.read("unified/runtime-libraries.json"))
    expected_services = {}
    for library in ("kotlin-stdlib-2.3.21.jar", "kotlin-reflect-2.3.21.jar"):
        matches = [r for r in libraries if r["file"] == library]
        if len(matches) != 1 or not re.fullmatch(r"[0-9a-f]{64}", matches[0]["sha256"]):
            raise ValueError("Missing exact Kotlin runtime receipt: " + library)
        inventory = matches[0]["kotlin_entries"]
        if not inventory:
            raise ValueError("Empty Kotlin runtime inventory: " + library)
        services = matches[0].get("kotlin_services")
        service_entries = {name for name in inventory if name.startswith("META-INF/services/kotlin.")}
        if not isinstance(services, dict) or set(services) != service_entries:
            raise ValueError("Missing Kotlin service inventory: " + library)
        for service, providers in services.items():
            if not isinstance(providers, list) or not all(isinstance(p, str) and p for p in providers):
                raise ValueError("Malformed Kotlin service providers: " + service)
            expected_services.setdefault(service, set()).update(providers)
        for original in inventory:
            remapped = original.removesuffix(".kotlin_module") + ".shadow.kotlin_module"
            if original not in names and not (original.endswith(".kotlin_module") and remapped in names):
                raise ValueError("Incomplete Kotlin runtime: " + original)
    for service in sorted(n for n in names if n.startswith("META-INF/services/kotlin.")):
        actual = {line.split("#", 1)[0].strip() for line in z.read(service).decode().splitlines()}
        actual.discard("")
        missing_providers = expected_services.get(service, set()) - actual
        if missing_providers:
            raise ValueError("Dropped Kotlin service providers: " + repr(sorted(missing_providers)))
        for provider in actual:
            if provider.replace(".", "/") + ".class" not in names:
                raise ValueError("Missing Kotlin service provider: " + provider)
    for notice in json.loads(z.read("unified/licenses/ie2/sources.json")):
        path = "unified/licenses/ie2/" + notice["file"]
        data = z.read(path)
        blob = hashlib.sha1(b"blob " + str(len(data)).encode("ascii") + b"\0" + data).hexdigest()
        if blob != notice["git_blob_sha"]:
            raise ValueError("Changed dependency license notice: " + path)
