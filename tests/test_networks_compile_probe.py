import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import prepare_networks_compile as probe
from verify_networks_stage import verify_stage


class NetworksSourceBoundaryTest(unittest.TestCase):
    """Exercise failure before writes and real byte preservation using Git fixtures."""

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.core = self.root / "core"
        self.addon = self.root / "networks"
        self.project = self.root / "project"
        self.license = (probe.PROJECT / "licenses/networksexp/COPYING-GPLv3.txt").read_bytes()
        self.source_path = "src/main/java/io/github/sefiraat/networks/Networks.java"
        self.original = (
            "// Original author: Sefiraat; upstream header retained.\n"
            "package io.github.sefiraat.networks;\n"
            "import io.github.thebusybiscuit.slimefun4.libraries.dough.config.Config;\n"
            "import io.github.thebusybiscuit.slimefun4.libraries.paperlib.PaperLib;\n"
            'class Networks { String key = "networks:stored"; }\n'
        ).encode()
        self.write(self.addon / self.source_path, self.original)
        self.write(self.addon / "src/main/java/com/balugaq/netex/Example.java", b"package com.balugaq.netex;\n")
        self.write(self.addon / "src/main/java/com/ytdd9527/networksexpansion/Example.java", b"package com.ytdd9527.networksexpansion;\n")
        resources = {
            "config.yml": b"# User defaults\nnetwork-key: networks:stored\n",
            "plugin.yml": b"name: Networks\nmain: io.github.sefiraat.networks.Networks\n",
            "lang/en-US.yml": "title: Networks — Legacy\n".encode(),
            "wiki.json": b'{"NTW_ID":"example"}\n',
            "textures/layer/terminal.png": b"\x89PNG\r\n\x1a\n\x00\xffopaque-bytes",
        }
        for path, data in resources.items():
            self.write(self.addon / "src/main/resources" / path, data)
        for name, data in {
            "LICENSE": self.license,
            "README.md": b"Original upstream contributors and source links.\n",
            "build.gradle.kts": b"// Original standalone build, retained as provenance.\n",
            "settings.gradle.kts": b'rootProject.name = "NetworksExpansion"\n',
            "compatibility/item-ids-2.1.111.txt": b"NTW_ID\n",
        }.items():
            self.write(self.addon / name, data)
        self.addon_pin = self.commit(self.addon)
        tree = probe.git(self.addon, "rev-parse", "HEAD^{tree}").decode().strip()

        self.write(self.core / "settings.gradle.kts", probe.CORE_SETTINGS.encode())
        self.write(self.core / "build.gradle.kts", b'''plugins { kotlin("jvm") version "2.3.21" }
sourceCompatibility = JavaVersion.VERSION_25
implementation("net.guizhanss:guizhanlib-all:2.5.0")
implementation("com.jeff-media:MorePersistentDataTypes:2.4.0")
''')
        self.write(self.core / "src/main/java/shared/Core.java", b"package shared; class Core {}\n")
        self.write(self.core / "src/main/kotlin/net/guizhanss/infinityexpansion2/InfinityExpansion2.kt", b"// Existing shared-host IE2 facade.\n")
        self.write(self.core / "src/main/resources/plugin.yml", b"name: Slimefun\n")
        self.write(self.core / "src/main/resources/config.yml", b"core-setting: keep\n")
        self.write(self.core / "src/main/resources/wiki.json", b'{"core":"keep"}\n')
        core_pin = self.commit(self.core)

        review = {"networks": {
            "repository": "wickidcow/SF_NetworksExp", "commit": self.addon_pin,
            "tree": tree, "java_files": 3, "resources": sorted(resources),
            "adapted_import_counts": {"dough": 1, "paperlib": 1},
            "license_git_blob": probe.git_blob(self.license),
        }}
        self.write(self.project / "upstream/networksexp.sha", (self.addon_pin + "\n").encode())
        self.write(self.project / "upstream/legacy-core.sha", (core_pin + "\n").encode())
        self.write(self.project / "licenses/networksexp/sources.json", json.dumps(review).encode())
        self.write(self.project / "licenses/networksexp/COPYING-GPLv3.txt", self.license)
        self.write(self.project / "licenses/networksexp/NOTICE.md", b"Fixture attribution.\n")
        self.write(self.project / "licenses/networksexp/compile-api-inputs.json", b"{}\n")
        self.write(self.project / "overlay/networksexp/compile.gradle.kts", (probe.PROJECT / "overlay/networksexp/compile.gradle.kts").read_bytes())
        self.write(self.project / "scripts/verify_networks_stage.py", (probe.PROJECT / "scripts/verify_networks_stage.py").read_bytes())

    def write(self, path, data):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)

    def commit(self, root):
        if not (root / ".git").exists():
            subprocess.run(["git", "init", "-q", str(root)], check=True, capture_output=True)
        probe.git(root, "add", ".")
        probe.git(root, "-c", "user.name=Source fixture", "-c", "user.email=fixture@example.invalid",
                  "commit", "-q", "-m", "Pinned test fixture")
        return probe.git(root, "rev-parse", "HEAD").decode().strip()

    def snapshot(self, root):
        return {p.relative_to(root).as_posix(): p.read_bytes() for p in root.rglob("*")
                if p.is_file() and not p.is_symlink() and ".git" not in p.relative_to(root).parts}

    def assert_rejected_without_writes(self, message):
        before = self.snapshot(self.core)
        with self.assertRaisesRegex(ValueError, message):
            probe.stage(self.core, self.addon, self.project)
        self.assertEqual(self.snapshot(self.core), before)

    def test_pinned_stage_preserves_shared_code_headers_identity_and_binary_resources(self):
        before = self.snapshot(self.core)
        source_before = self.snapshot(self.addon)
        probe.stage(self.core, self.addon, self.project)
        child = self.core / probe.CHILD_DIR
        for path, data in before.items():
            if path != "settings.gradle.kts":
                self.assertEqual((self.core / path).read_bytes(), data, path)
        self.assertEqual(self.snapshot(self.addon), source_before)
        expected = self.original.replace(
            b"io.github.thebusybiscuit.slimefun4.libraries.dough", b"io.github.bakedlibs.dough"
        ).replace(b"io.github.thebusybiscuit.slimefun4.libraries.paperlib", b"io.papermc.lib")
        self.assertEqual((child / self.source_path).read_bytes(), expected)
        for resource in (self.addon / "src/main/resources").rglob("*"):
            if resource.is_file():
                target = child / probe.ASSET_ROOT / resource.relative_to(self.addon / "src/main/resources")
                self.assertEqual(target.read_bytes(), resource.read_bytes())
        self.assertFalse((self.core / self.source_path).exists())
        receipt = json.loads((child / "source-receipt.json").read_bytes())
        verify_stage(child)
        self.assertFalse(receipt["runtime_registered"])
        self.assertFalse(receipt["artifact_built"])
        self.assertEqual(receipt["compile_status"], "not-run")
        for item in receipt["files"]:
            self.assertEqual(hashlib.sha256((child / item["staged_path"]).read_bytes()).hexdigest(), item["staged_sha256"])

    def test_wrong_head_rejects_before_target_changes(self):
        self.write(self.addon / "README.md", b"A different source commit.\n")
        self.commit(self.addon)
        self.assert_rejected_without_writes("exact reviewed pin")

    def test_modified_tracked_source_at_correct_head_rejects_before_writes(self):
        self.write(self.addon / self.source_path, self.original + b"// uncommitted change\n")
        self.assert_rejected_without_writes("Pinned source bytes changed")

    def test_ignored_extra_source_is_rejected(self):
        self.write(self.addon / ".git/info/exclude", b"src/main/java/Injected.java\n")
        self.write(self.addon / "src/main/java/Injected.java", b"class Injected {}\n")
        self.assert_rejected_without_writes("Untracked or missing")

    def test_source_symlink_is_rejected(self):
        source = self.addon / self.source_path
        source.unlink()
        outside = self.root / "outside.java"
        outside.write_bytes(self.original)
        source.symlink_to(outside)
        self.assert_rejected_without_writes("Symlink")

    def test_target_symlink_does_not_write_outside_disposable_core(self):
        outside = self.root / "outside"
        outside.mkdir()
        (self.core / probe.CHILD_DIR).symlink_to(outside, target_is_directory=True)
        self.assert_rejected_without_writes("Symlink")
        self.assertEqual(list(outside.iterdir()), [])

    def test_case_insensitive_core_source_collision_is_rejected(self):
        self.write(self.core / "src/main/java/IO/GITHUB/SEFIRAAT/NETWORKS/NETWORKS.JAVA", b"existing source")
        self.assert_rejected_without_writes("source collision")

    def test_license_text_mismatch_is_rejected_before_any_write(self):
        self.write(self.project / "licenses/networksexp/COPYING-GPLv3.txt", b"truncated license")
        self.assert_rejected_without_writes("license text changed")

    def test_existing_child_and_settings_are_not_overwritten(self):
        probe.stage(self.core, self.addon, self.project)
        self.assert_rejected_without_writes("settings anchor drift")

    def test_unreviewed_import_prefix_does_not_pass_through(self):
        with self.assertRaisesRegex(ValueError, "Unreviewed released-core library import"):
            probe.adapt_imports(b"import io.github.thebusybiscuit.slimefun4.libraries.unknown.Api;\n")

    def test_retained_probe_refuses_changed_non_entrypoint_source_and_invalidates_old_receipt(self):
        probe.stage(self.core, self.addon, self.project)
        child = self.core / probe.CHILD_DIR
        old_receipt = child / "build/reports/networksexp/compile-receipt.json"
        self.write(old_receipt, b'{"compile_status":"passed"}\n')
        changed = child / "src/main/java/com/balugaq/netex/Example.java"
        changed.write_bytes(changed.read_bytes() + b"// post-staging source change\n")
        with self.assertRaisesRegex(ValueError, "differs from reviewed bytes"):
            verify_stage(child, invalidate_receipt=True)
        self.assertFalse(old_receipt.exists())

    def test_retained_probe_refuses_new_unreceipted_source(self):
        probe.stage(self.core, self.addon, self.project)
        child = self.core / probe.CHILD_DIR
        self.write(child / "src/main/java/Injected.java", b"class Injected {}\n")
        with self.assertRaisesRegex(ValueError, "Unreceipted"):
            verify_stage(child)


if __name__ == "__main__":
    unittest.main()
