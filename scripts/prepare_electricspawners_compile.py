#!/usr/bin/env python3
"""Stage ElectricSpawners implementation for compile-only shared-host verification."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

from check_source_collisions import collisions
from prepare_ie2_compile import checked_tree

PROJECT = Path(__file__).resolve().parents[1]
PACKAGE = "io/github/thebusybiscuit/electricspawners"
PIN = "d28daba4fa77d7c927fc2716207c837602edd9cc"
BLOBS = {
    "src/main/java/io/github/thebusybiscuit/electricspawners/ElectricSpawners.java": "724618fe09680a5c1ee1214136a7189d6008b579",
    "src/main/java/io/github/thebusybiscuit/electricspawners/ElectricSpawner.java": "4134cfa17436e3dbf89c56716d1834aedf256494",
    "src/main/resources/config.yml": "2d0d08304073c845d9dd1f03c1d6c40aad12b13a",
    "src/main/resources/plugin.yml": "762aaf859d4ba6071fca2f8e6debe8c16cd4a4e1",
    "LICENSE": "94a9ed024d3859793618152ea559a168bbcbb5e2",
    "pom.xml": "1cb209c96b6b17a95f84835c256e2388de337a48"
}
ASSET_ROOT = "src/main/resources/unified/addons/electricspawners"
SHADED = "io.github.thebusybiscuit.slimefun4.libraries.dough."


def blob(data):
    return hashlib.sha1(b"blob " + str(len(data)).encode("ascii") + b"\0" + data).hexdigest()


def checked_file(root, relative):
    path = root
    for part in Path(relative).parts:
        path = path / part
        if path.is_symlink():
            raise ValueError(f"Symlink at ElectricSpawners boundary: {path}")
    if not path.is_file():
        raise ValueError(f"Missing pinned ElectricSpawners file: {path}")
    data = path.read_bytes()
    if blob(data) != BLOBS[relative]:
        raise ValueError(f"ElectricSpawners source drift: {relative}")
    return data


def stage(core, addon, project=PROJECT):
    for root in (core, addon):
        if any(p.is_symlink() for p in (root, *root.parents)):
            raise ValueError("Symlinked checkout")
    core, addon = core.resolve(), addon.resolve()
    if core == addon or core in addon.parents or addon in core.parents:
        raise ValueError("Require independent disposable checkouts")
    actual = subprocess.check_output(
        ["git", "-C", str(addon), "rev-parse", "HEAD"], text=True).strip()
    if actual != PIN:
        raise ValueError("Unreviewed ElectricSpawners checkout")
    manifest = json.loads((project / "integration/addons.json").read_text())
    rows = [a for a in manifest["addons"] if a["repository"] == "wickidcow/SF_ElectricSpawners"]
    if len(rows) != 1 or rows[0]["baseline_source_sha"] != PIN:
        raise ValueError("ElectricSpawners pin disagrees with the roster")
    if (project / "upstream/electricspawners.sha").read_text().strip() != PIN:
        raise ValueError("ElectricSpawners pin disagrees with staging")
    for directory in ("src/main/java", "src/main/resources"):
        _, files = checked_tree(addon, directory)
        if {p.relative_to(addon).as_posix() for p in files} != {
                p for p in BLOBS if p.startswith(directory + "/")}:
            raise ValueError("Unreviewed ElectricSpawners inventory")
    if collisions(core, addon):
        raise ValueError("ElectricSpawners Java path collision")
    reviewed = {p: checked_file(addon, p) for p in BLOBS}
    java = f"src/main/java/{PACKAGE}/"
    # The facade is a reviewed derivative of the exact original entrypoint.
    facade = (project / "overlay/electricspawners/ElectricSpawners.java").read_text()
    if "extends JavaPlugin" in facade or "new Metrics(" in facade:
        raise ValueError("Standalone-only bootstrap in facade")
    plan = {
        java + "ElectricSpawners.java": facade.replace(SHADED, "io.github.bakedlibs.dough.").encode(),
        java + "ElectricSpawner.java": reviewed[java + "ElectricSpawner.java"].replace(
            SHADED.encode(), b"io.github.bakedlibs.dough."),
        ASSET_ROOT + "/config.yml": reviewed["src/main/resources/config.yml"],
        ASSET_ROOT + "/COPYING-GPLv3": reviewed["LICENSE"],
    }
    existing = {p.relative_to(core).as_posix().casefold()
                for p in core.rglob("*") if p.is_file() or p.is_symlink()}
    for relative in plan:
        target = core / relative
        if relative.casefold() in existing or target.exists():
            raise ValueError(f"ElectricSpawners destination collision: {relative}")
        for parent in target.parents:
            if parent == core:
                break
            if parent.is_symlink() or (parent.exists() and not parent.is_dir()):
                raise ValueError(f"Unsafe destination parent: {parent}")
    for relative, data in plan.items():
        target = core / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("xb") as output:
            output.write(data)
    print("Staged two pinned ElectricSpawners sources and isolated config/license; no activation.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("core", type=Path)
    parser.add_argument("addon", type=Path)
    args = parser.parse_args()
    stage(args.core, args.addon)
