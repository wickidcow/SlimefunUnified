#!/usr/bin/env python3
"""Stage exact IE2 sources in a disposable core for a non-distributable mixed compile."""
import argparse
import hashlib
from pathlib import Path
import re
import shutil


def checked_tree(root, relative):
    path = root
    for component in Path(relative).parts:
        path = path / component
        if path.is_symlink():
            raise ValueError(f"Symlink at source boundary: {path}")
    if not path.is_dir():
        raise ValueError(f"Missing source tree: {path}")
    files = []
    for entry in path.rglob("*"):
        if entry.is_symlink():
            raise ValueError(f"Symlink in source tree: {entry}")
        if entry.is_file():
            files.append(entry)
        elif not entry.is_dir():
            raise ValueError(f"Non-regular source entry: {entry}")
    return path, sorted(files)


def replace_once(text, old, new):
    if text.count(old) != 1:
        raise ValueError(f"Pinned Gradle anchor drift: {old!r}")
    return text.replace(old, new, 1)


# Pinned Legacy is Java-only but carries one dormant, incomplete Kotlin file.
# Preserve it outside the compiler source roots in the disposable checkout.
DORMANT_KOTLIN = "src/main/kotlin/net/guizhanss/fastmachines/implementation/items/machines/base/BaseFastMachine.kt"
DORMANT_BLOB = "bafc021d6318435766a15c0126f19d76485a869e"


def dormant_source(core):
    root = core / "src/main/kotlin"
    if not root.exists():
        return None
    _, files = checked_tree(core, "src/main/kotlin")
    if not files:
        return None
    if [f.relative_to(core).as_posix() for f in files] != [DORMANT_KOTLIN]:
        raise ValueError("Unreviewed preexisting core Kotlin source; review pin")
    source = files[0]
    data = source.read_bytes()
    blob = hashlib.sha1(b"blob " + str(len(data)).encode("ascii") + b"\0" + data).hexdigest()
    if blob != DORMANT_BLOB:
        raise ValueError("Pinned dormant FastMachines blob changed; review required")
    target = core / ".unified-probe-dormant" / DORMANT_KOTLIN
    if target.exists():
        raise ValueError(f"Refusing dormant source overwrite: {target}")
    return source, target


def stage(core, addon):
    # Preflight every source and resource before copying. Source packages remain intact.
    dormant = dormant_source(core)
    planned = []
    seen = set()
    for language in ("java", "kotlin"):
        relative = f"src/main/{language}"
        for source_root, files in [checked_tree(addon, relative)]:
            for source in files:
                if source.suffix != (".java" if language == "java" else ".kt"):
                    raise ValueError(f"Unexpected source file: {source}")
                rel = source.relative_to(source_root)
                if rel.parts[:3] != ("net", "guizhanss", "infinityexpansion2"):
                    raise ValueError(f"Unreviewed IE2 source package: {rel}")
                target = core / relative / rel
                key = target.relative_to(core).as_posix().casefold()
                if key in seen or target.exists():
                    raise ValueError(f"Source collision: {target}")
                seen.add(key)
                planned.append((source, target))
    resources, files = checked_tree(addon, "src/main/resources")
    for source in files:
        rel = source.relative_to(resources)
        if source.suffix not in (".yml", ".json"):
            raise ValueError(f"Unreviewed IE2 resource: {rel}")
        target = core / "src/main/resources/unified/addons/infinityexpansion2" / rel
        key = target.relative_to(core).as_posix().casefold()
        if key in seen or target.exists():
            raise ValueError(f"Resource collision: {target}")
        seen.add(key)
        planned.append((source, target))
    license_file = addon / "LICENSE"
    if license_file.is_symlink() or not license_file.is_file():
        raise ValueError("Missing original IE2 license")
    if "Version 3, 29 June 2007" not in license_file.read_text(encoding="utf-8"):
        raise ValueError("IE2 license changed; review required")
    planned.append((license_file, core / "src/main/resources/unified/addons/infinityexpansion2/COPYING-GPLv3"))

    build = core / "build.gradle.kts"
    text = build.read_text(encoding="utf-8")
    text = replace_once(text, '    java\n    `maven-publish`', '    java\n    kotlin("jvm") version "2.3.21"\n    `maven-publish`')
    text = replace_once(text, "    withSourcesJar()", """    sourceCompatibility = JavaVersion.VERSION_25
    targetCompatibility = JavaVersion.VERSION_25
    withSourcesJar()""")
    # Core's upstream Java 21 bytecode floor is not needed for this 26.3-only probe.
    if text.count("options.release.set(21)") != 2:
        raise ValueError("Pinned Java release anchors changed")
    text = text.replace("options.release.set(21)", "options.release.set(25)")
    text = replace_once(text, "repositories {\n    mavenCentral()", """kotlin {
    jvmToolchain(25)
    // Keep the default mixed Java/Kotlin roots: Kotlin must see the core Java
    // sources before javac runs. The pinned dormant Kotlin file is staged aside.
    compilerOptions {
        javaParameters = true
        jvmTarget = org.jetbrains.kotlin.gradle.dsl.JvmTarget.JVM_25
    }
}

repositories {
    mavenCentral()
    maven("https://central.sonatype.com/repository/maven-snapshots/")
    maven("https://repo.alessiodp.com/releases/")""")
    text = replace_once(text, "dependencies {\n    // Primary compatibility target:", """dependencies {
    implementation(kotlin("stdlib"))
    implementation(kotlin("reflect"))
    implementation("net.guizhanss:guizhanlib-all:2.5.0")
    implementation("net.guizhanss:guizhanlib-kt-all:0.2.0")
    implementation("com.jeff-media:MorePersistentDataTypes:2.4.0")
    compileOnly("net.guizhanss:SlimefunTranslation:e03b01a7b7") { isTransitive = false }
    compileOnly("com.github.schntgaispock:SlimeHUD:1.3.0") { isTransitive = false }
    // Primary compatibility target:""")

    # The standalone sources compile against relocated packages in a released core JAR.
    # In a shared source set these libraries have their original pre-Shadow names.
    prefix = "io.github.thebusybiscuit.slimefun4.libraries."
    mappings = {
        "dough": "io.github.bakedlibs.dough",
        "paperlib": "io.papermc.lib",
        "guizhanlib": "net.guizhanss.guizhanlib",
        "commons.lang": "org.apache.commons.lang",
        "bstats": "org.bstats",
        "unirest": "kong.unirest",
    }
    if dormant:
        source, target = dormant
        target.parent.mkdir(parents=True, exist_ok=True)
        source.rename(target)
    for source, target in planned:
        if target.exists():
            raise ValueError(f"Refusing overwrite: {target}")
        target.parent.mkdir(parents=True, exist_ok=True)
        if source.suffix in (".kt", ".java"):
            code = source.read_text(encoding="utf-8")
            for old, new in mappings.items():
                code = re.sub(r"(?m)^(import\s+)" + re.escape(prefix + old) + r"(?=\.)", lambda m: m.group(1) + new, code)
            if target.relative_to(core).as_posix() == (
                "src/main/kotlin/net/guizhanss/infinityexpansion2/"
                "implementation/items/storage/StorageUnit.kt"
            ):
                # The external Kotlin extension returns the standalone core's
                # relocated Dough class. Use the shared source-set type instead.
                # BlockPosition's constructors are used by the pinned core itself.
                code = replace_once(
                    code,
                    "import net.guizhanss.guizhanlib.kt.slimefun.extensions.position\n",
                    "",
                )
                code += (
                    "\n// Unified mixed-source adapter: identical block-coordinate identity.\n"
                    "private val Block.position: BlockPosition get() = BlockPosition(this)\n"
                    "private val BlockMenu.position: BlockPosition get() = BlockPosition(location)\n"
                )
            target.write_text(code, encoding="utf-8")
        else:
            shutil.copyfile(source, target)
    build.write_text(text, encoding="utf-8")
    print(f"Staged {len(planned)} pinned IE2 source/resource/license files; compile only, not registered.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("core", type=Path)
    parser.add_argument("addon", type=Path)
    args = parser.parse_args()
    stage(args.core.resolve(), args.addon.resolve())
