#!/usr/bin/env python3
"""Stage the exact Supreme implementation for a combined-source compile only.

This is not the runtime assembler: no plugin descriptor or registration hook is
installed. The historical JavaPlugin entry point still requires a host facade.
"""
import argparse
import hashlib
import re
from pathlib import Path

from check_source_collisions import collisions
from prepare_ie2_compile import checked_tree, replace_once
from supreme_host_adapter import adapt_host

PACKAGE = "com/github/relativobr/supreme/"
ASSETS = {
    "config.yml": "dc5e239921aa9a3ae2a8ef1ff4b99d2f5dc72e33",
    "lang/en-US.yml": "d8de6914f30efd58081c37d8a601a47e8bac1505",
    "lang/pt-BR.yml": "8fec704135705ea3bef85b38da2ebf976a435068",
    "lang/zh-CN.yml": "48be6ffebbbcd67a568faaf67add0c7732e7dfd6",
    "plugin.yml": "cdc3c86e6152da54a497365a59753b6991c406e2",
}
LICENSE = "96bd6edad70f1a8984a191843fbc662a82531a72"
SOURCE_COUNT = 125
PREFIX = "io.github.thebusybiscuit.slimefun4.libraries."
MAPPINGS = {
    "dough": "io.github.bakedlibs.dough",
    "paperlib": "io.papermc.lib",
    "guizhanlib": "net.guizhanss.guizhanlib",
    "commons.lang": "org.apache.commons.lang",
    "bstats": "org.bstats",
    "unirest": "kong.unirest",
}


def git_blob(data):
    return hashlib.sha1(b"blob " + str(len(data)).encode("ascii") + b"\0" + data).hexdigest()


def checked_asset(path, expected):
    if path.is_symlink() or not path.is_file():
        raise ValueError(f"Missing regular Supreme asset: {path}")
    data = path.read_bytes()
    if git_blob(data) != expected:
        raise ValueError(f"Supreme asset drift: {path}")
    return data


def adapt_provider(code, *, block):
    """Keep the exact registered proxy, never unregister the shared host."""
    code = replace_once(code, "private static volatile boolean registered;",
                        "private static volatile Object registeredProvider;")
    code = replace_once(code, "public static void register(Supreme plugin)",
                        "public static synchronized void register(Supreme plugin)")
    code = replace_once(code, "public static void unregister(Supreme plugin)",
                        "public static synchronized void unregister(Supreme plugin)")
    code = replace_once(code, "if (registered ||", "if (registeredProvider != null ||")
    code = replace_once(code, "registered = true;",
                        "registeredProvider = " + ("proxy" if block else "provider") + ";")
    code = replace_once(code, """if (registered) {
      plugin.getServer().getServicesManager().unregisterAll(plugin);
      registered = false;
    }""", """if (registeredProvider != null) {
      plugin.getServer().getServicesManager().unregister(registeredProvider);
      registeredProvider = null;
    }""")
    return code


def adapt_java(relative, code):
    for old, new in MAPPINGS.items():
        code = re.sub(r"(?m)^(import\s+(?:static\s+)?)" + re.escape(PREFIX + old) + r"(?=\.)",
                      lambda match: match.group(1) + new, code)
    for filename, block in (("SupremeLegacyMigrationProviderBridge.java", False),
                            ("SupremeLegacyBlockMigrationProviderBridge.java", True)):
        if relative == PACKAGE + "diagnostics/" + filename:
            code = adapt_provider(code, block=block)
    return code


def stage(core, addon, *, shared_host=False):
    source, java = checked_tree(addon, "src/main/java")
    assets, resources = checked_tree(addon, "src/main/resources")
    if len(java) != SOURCE_COUNT or any(
        f.suffix != ".java" or not f.relative_to(source).as_posix().startswith(PACKAGE)
        for f in java
    ):
        raise ValueError("Unexpected Supreme Java source inventory; review the pin")
    if {f.relative_to(assets).as_posix() for f in resources} != set(ASSETS):
        raise ValueError("Unexpected Supreme resource inventory; review the pin")
    if collisions(core, addon):
        raise ValueError("Supreme class path collision")

    plan = []
    asset_root = core / "src/main/resources/unified/addons/supreme"
    for f in resources:
        relative = f.relative_to(assets).as_posix()
        data = checked_asset(f, ASSETS[relative])
        if relative != "plugin.yml":
            plan.append((asset_root / relative, data))
    plan.append((asset_root / "COPYING-GPLv3", checked_asset(addon / "LICENSE", LICENSE)))

    # Validate every destination and transform before making any writes.
    for f in java:
        relative = f.relative_to(source).as_posix()
        code = adapt_java(relative, f.read_text(encoding="utf-8"))
        if shared_host:
            code = adapt_host(relative, code)
        plan.append((core / "src/main/java" / relative, code.encode("utf-8")))
    if shared_host:
        helper = Path(__file__).resolve().parents[1] / "overlay/supreme/SupremeHostFiles.java"
        plan.append((core / "src/main/java" / PACKAGE / helper.name, helper.read_bytes()))
    seen = {f.relative_to(core).as_posix().casefold()
            for f in core.rglob("*") if f.is_file() or f.is_symlink()}
    for target, _ in plan:
        key = target.relative_to(core).as_posix().casefold()
        if key in seen or target.exists() or target.is_symlink():
            raise ValueError(f"Supreme destination collision: {target}")
        for parent in target.parents:
            if parent == core:
                break
            if parent.is_symlink() or (parent.exists() and not parent.is_dir()):
                raise ValueError(f"Unsafe Supreme destination parent: {parent}")
        seen.add(key)

    for target, data in plan:
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("xb") as output:
            output.write(data)
    print(f"Staged {len(java)} Supreme Java sources and {len(plan)-len(java)} module assets.")
    print("Compile only: Supreme is NOT activated, registered or published.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("core", type=Path)
    parser.add_argument("addon", type=Path)
    parser.add_argument("--shared-host", action="store_true")
    args = parser.parse_args()
    stage(args.core.resolve(), args.addon.resolve(), shared_host=args.shared_host)
