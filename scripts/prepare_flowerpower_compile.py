#!/usr/bin/env python3
"""Stage and verify actual pinned FlowerPower sources, without activation."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess

PROJECT = Path(__file__).resolve().parents[1]
PIN = "d8c3f2c8ec66b7c08e0ceb8b23f710f020b5c36f"
PACKAGE = "io/ncbpfluffybear/flowerpower/"
JAVA = "src/main/java/"
ROOT = "src/main/resources/unified/addons/flowerpower/"
RECEIPT = ".unified-flowerpower/source-receipt.json"
KEY_FILES = {
    "FlowerPowerItems.java", "items/AttributeCharms.java", "items/ExperienceTome.java",
    "items/RecallCharm.java", "multiblocks/MagicBasin.java", "setup/ResearchSetup.java",
}

def git(root, *args):
    return subprocess.check_output(["git", "-C", str(root), *args])

def blob(data):
    return hashlib.sha1(b"blob " + str(len(data)).encode("ascii") + b"\0" + data).hexdigest()

def digest(data):
    return hashlib.sha256(data).hexdigest()

def safe(root, relative):
    path = Path(relative)
    if path.is_absolute() or ".." in path.parts:
        raise ValueError("Unsafe path: " + relative)
    target = root / path
    if any(p.is_symlink() for p in (target, *target.parents)):
        raise ValueError("Symlink at staging boundary: " + str(target))
    return target

def once(code, before, after):
    if code.count(before) != 1:
        raise ValueError("FlowerPower adaptation anchor drift: " + before)
    return code.replace(before, after, 1)

def adapt_java(path, code, facade):
    relative = path.removeprefix(JAVA)
    if relative == PACKAGE + "FlowerPowerPlugin.java":
        return path, facade
    for generic in ("utils", "listeners"):
        if relative.startswith(generic + "/"):
            code = once(code, "package " + generic + ";",
                        "package io.ncbpfluffybear.flowerpower." + generic + ";")
            path = JAVA + PACKAGE + relative
        code = code.replace("import " + generic + ".", "import io.ncbpfluffybear.flowerpower." + generic + ".")
    if relative.removeprefix(PACKAGE) in KEY_FILES:
        code = once(code, "new NamespacedKey(FlowerPowerPlugin.getInstance(),", "FlowerPowerPlugin.key(")
    if relative == "utils/Utils.java":
        code = once(code,
            "Bukkit.getServer().getPluginManager().registerEvents(listener, FlowerPowerPlugin.getInstance());",
            "FlowerPowerPlugin.getInstance().registerEvents(listener);")
        code = once(code, "Bukkit.getScheduler().runTaskLater(Slimefun.instance(), r, delay)",
                    "FlowerPowerPlugin.getInstance().runSync(r, delay)")
    code = code.replace("io.github.thebusybiscuit.slimefun4.libraries.dough.", "io.github.bakedlibs.dough.")
    if "new NamespacedKey(FlowerPowerPlugin.getInstance()" in code or re.search(r"(?m)^(?:package|import) (?:utils|listeners)[.;]", code):
        raise ValueError("Unadapted shared-host ownership: " + relative)
    return path, code

def stage(core, addon, project=PROJECT):
    for root in (core, addon, project):
        safe(root, ".")
    core, addon, project = (Path(p).resolve() for p in (core, addon, project))
    roots = (core, addon, project)
    if len(set(roots)) != 3 or any(a in b.parents for a in roots for b in roots if a != b):
        raise ValueError("Use separate disposable core and upstream checkouts")
    review = json.loads(safe(project, "licenses/flowerpower/sources.json").read_text())
    if review["commit"] != PIN or review["repository"] != "wickidcow/SF_FlowerPower" or safe(project, "upstream/flowerpower.sha").read_text().strip() != PIN:
        raise ValueError("FlowerPower reviewed source pin mismatch")
    core_pin = safe(project, "upstream/legacy-core.sha").read_text().strip()
    if git(core, "rev-parse", "HEAD").decode().strip() != core_pin or git(addon, "rev-parse", "HEAD").decode().strip() != PIN:
        raise ValueError("Checkout pin mismatch")
    if not (core / "src/main/kotlin/net/guizhanss/infinityexpansion2/InfinityExpansion2.kt").is_file():
        raise ValueError("Prepare real core and IE2 compiler inputs first")
    found = {}
    for record in git(addon, "ls-tree", "-rz", "--full-tree", "HEAD").split(b"\0"):
        if not record:
            continue
        header, name = record.split(b"\t", 1)
        mode, kind, sha = header.decode("ascii").split()
        name = name.decode("utf-8")
        if name.startswith("src/main/") or name in {"LICENSE.txt", "pom.xml"}:
            if mode not in {"100644", "100755"} or kind != "blob":
                raise ValueError("Unexpected source type: " + name)
            data = safe(addon, name).read_bytes()
            if blob(data) != sha:
                raise ValueError("Source byte drift: " + name)
            found[name] = (sha, data)
    if {k: v[0] for k, v in found.items()} != review["source_blobs"]:
        raise ValueError("Reviewed source inventory drift")
    facade = safe(project, "overlay/flowerpower/FlowerPowerPlugin.java").read_text()
    planned = {}
    records = []
    existing = {p.relative_to(core).as_posix().casefold(): p for p in core.rglob("*")}
    seen = set()
    def plan(name, data):
        target = safe(core, name)
        if name.casefold() in existing or name.casefold() in seen:
            raise ValueError("Source collision: " + name)
        for parent in target.parents:
            if parent == core:
                break
            actual = existing.get(parent.relative_to(core).as_posix().casefold())
            if actual is not None and (actual != parent or not actual.is_dir()):
                raise ValueError("Parent collision: " + str(parent))
        seen.add(name.casefold())
        planned[name] = data
    classes = []
    for name, (sha, data) in sorted(found.items()):
        if name.startswith(JAVA) and name.endswith(".java"):
            target, code = adapt_java(name, data.decode("utf-8"), facade)
            data_out = code.encode("utf-8")
            classes.append(target.removeprefix(JAVA).removesuffix(".java") + ".class")
        elif name == "src/main/resources/config.yml":
            target, data_out = ROOT + "config.yml", data
        elif name == "LICENSE.txt":
            if data != safe(project, "licenses/flowerpower/COPYING-GPLv3.txt").read_bytes():
                raise ValueError("License text mismatch")
            target, data_out = ROOT + "COPYING-GPLv3.txt", data
        elif name in {"src/main/resources/plugin.yml", "pom.xml"}:
            target, data_out = ".unified-flowerpower/upstream/" + name, data
        else:
            raise ValueError("Unexpected source: " + name)
        plan(target, data_out)
        records.append({"upstream": name, "blob": sha, "target": target,
                        "sha256": digest(data_out), "adapted": data != data_out})
    if len(classes) != review["java_files"] or len(classes) != 20:
        raise ValueError("Java inventory mismatch")
    plan(ROOT + "NOTICE.md", safe(project, "licenses/flowerpower/NOTICE.md").read_bytes())
    plan(ROOT + "source.sha", (PIN + "\n").encode("ascii"))
    receipt = {"source_pin": PIN, "core_pin": core_pin, "java_sources": len(classes),
               "classes": classes, "files": records, "runtime_registered": False,
               "artifact_built": False, "compile_status": "not-run"}
    receipt["staged_files"] = {k: digest(v) for k, v in planned.items()}
    plan(RECEIPT, (json.dumps(receipt, indent=2, sort_keys=True) + "\n").encode())
    for name, data in planned.items():
        target = safe(core, name)
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("xb") as out:
            out.write(data)
    print(f"Staged {len(classes)} FlowerPower Java sources; runtime registration not attempted.")

def verify_compiled(core):
    receipt = json.loads(safe(core, RECEIPT).read_text())
    if receipt["source_pin"] != PIN or len(receipt["classes"]) != 20:
        raise ValueError("Invalid compilation receipt inputs")
    for name, sha in receipt["staged_files"].items():
        if digest(safe(core, name).read_bytes()) != sha:
            raise ValueError("Staged source changed: " + name)
    compiled = {}
    for name in receipt["classes"]:
        data = safe(core, "build/classes/java/main/" + name).read_bytes()
        if data[:4] != b"\xca\xfe\xba\xbe" or int.from_bytes(data[6:8], "big") != 69:
            raise ValueError("Expected Java 25 class: " + name)
        compiled[name] = digest(data)
    receipt["compile_status"] = "passed"
    receipt["java_release"] = 25
    receipt["compiled_classes"] = compiled
    with safe(core, ".unified-flowerpower/compile-receipt.json").open("x") as out:
        json.dump(receipt, out, indent=2, sort_keys=True)

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("core", type=Path)
    parser.add_argument("addon", type=Path, nargs="?")
    parser.add_argument("--verify-compiled", action="store_true")
    args = parser.parse_args()
    if args.verify_compiled:
        verify_compiled(args.core.resolve())
    elif args.addon is None:
        parser.error("addon checkout required")
    else:
        stage(args.core, args.addon)
