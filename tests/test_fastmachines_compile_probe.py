import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import prepare_fastmachines_compile as probe
from verify_fastmachines_stage import verify_stage


class FastMachinesSourceBoundaryTest(unittest.TestCase):
    """Exercise failure before writes and real byte preservation using Git fixtures."""

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.core = self.root / "core"
        self.addon = self.root / "fastmachines"
        self.project = self.root / "project"
        self.license = (probe.PROJECT / "licenses/fastmachines/COPYING-GPLv3.txt").read_bytes()
        self.source_path = "src/main/kotlin/net/guizhanss/fastmachines/FastMachines.kt"
        self.original = (
            "// Original author: ybw0014; upstream header retained.\n"
            "package net.guizhanss.fastmachines\n"
            "import io.github.thebusybiscuit.slimefun4.libraries.dough.config.Config;\n"
            'class FastMachines { val key = "fastmachines:stored" }\n'
        ).encode()
        self.write(self.addon / self.source_path, self.original)
        self.write(self.addon / "src/main/kotlin/net/guizhanss/fastmachines/Example.kt", b"package net.guizhanss.fastmachines\n")
        self.write(self.addon / "src/test/kotlin/net/guizhanss/fastmachines/PlannerTest.kt", b"package net.guizhanss.fastmachines\n")
        resources = {
            "config.yml": b"# User defaults\nitem-prefix: FM_\n",
            "plugin.yml": b"name: FastMachines\nmain: net.guizhanss.fastmachines.FastMachines\n",
            "lang/en-US.yml": "title: FastMachines — source fixture\n".encode(),
            "wiki.json": b'{"FM_FAST_CORE":"example"}\n',
            "textures/layer/terminal.png": b"\x89PNG\r\n\x1a\n\x00\xffopaque-bytes",
        }
        for path, data in resources.items():
            self.write(self.addon / "src/main/resources" / path, data)
        for name, data in {
            "LICENSE": self.license,
            "README.md": b"Original upstream contributors and source links.\n",
            "build.gradle.kts": b"// Original standalone build, retained as provenance.\n",
            "settings.gradle.kts": b'rootProject.name = "FastMachines"\n',
            "gradle.properties": b"projectVersion=1.0.4\n",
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

        review = {"fastmachines": {
            "repository": "wickidcow/SF_FastMachines", "commit": self.addon_pin,
            "tree": tree, "kotlin_files": 2, "test_kotlin_files": 1, "resources": sorted(resources),
            "adapted_import_counts": {"dough": 1},
            "removed_legacy_potion_branches": 0,
            "shared_position_adapters": 0,
            "license_git_blob": probe.git_blob(self.license),
        }, "shared_inputs": {"core": core_pin, "infinityexpansion2": "a" * 40, "java_release": 25, "kotlin_compiler": "2.3.21"}, "optional_api_sources": []}
        self.write(self.project / "upstream/fastmachines.sha", (self.addon_pin + "\n").encode())
        self.write(self.project / "upstream/legacy-core.sha", (core_pin + "\n").encode())
        self.write(self.project / "upstream/infinityexpansion2.sha", ("a" * 40 + "\n").encode())
        self.write(self.project / "licenses/fastmachines/sources.json", json.dumps(review).encode())
        self.write(self.project / "licenses/fastmachines/COPYING-GPLv3.txt", self.license)
        self.write(self.project / "licenses/fastmachines/NOTICE.md", b"Fixture attribution.\n")
        for name in ("InfinityExpansion-GPLv3.txt", "SlimeFrame-GPLv3.txt", "SlimefunTranslation-GPLv3.txt"):
            self.write(self.project / "licenses/fastmachines" / name, b"Optional API fixture license.\n")
        self.write(self.project / "licenses/fastmachines/compile-api-inputs.json", b"{}\n")
        self.write(self.project / "overlay/fastmachines/compile.gradle.kts", (probe.PROJECT / "overlay/fastmachines/compile.gradle.kts").read_bytes())
        self.write(self.project / "scripts/verify_fastmachines_stage.py", (probe.PROJECT / "scripts/verify_fastmachines_stage.py").read_bytes())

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
        )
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
        self.write(self.addon / ".git/info/exclude", b"src/main/kotlin/Injected.kt\n")
        self.write(self.addon / "src/main/kotlin/Injected.kt", b"class Injected {}\n")
        self.assert_rejected_without_writes("Untracked or missing")

    def test_source_symlink_is_rejected(self):
        source = self.addon / self.source_path
        source.unlink()
        outside = self.root / "outside.kt"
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
        self.write(self.core / "src/main/kotlin/NET/GUIZHANSS/FASTMACHINES/FASTMACHINES.KT", b"existing source")
        self.assert_rejected_without_writes("source collision")

    def test_license_text_mismatch_is_rejected_before_any_write(self):
        self.write(self.project / "licenses/fastmachines/COPYING-GPLv3.txt", b"truncated license")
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
        old_receipt = child / "build/reports/fastmachines/compile-receipt.json"
        self.write(old_receipt, b'{"compile_status":"passed"}\n')
        changed = child / "src/main/kotlin/net/guizhanss/fastmachines/Example.kt"
        changed.write_bytes(changed.read_bytes() + b"// post-staging source change\n")
        with self.assertRaisesRegex(ValueError, "differs from reviewed bytes"):
            verify_stage(child, invalidate_receipt=True)
        self.assertFalse(old_receipt.exists())

    def test_retained_probe_refuses_new_unreceipted_source(self):
        probe.stage(self.core, self.addon, self.project)
        child = self.core / probe.CHILD_DIR
        self.write(child / "src/main/kotlin/Injected.kt", b"class Injected {}\n")
        with self.assertRaisesRegex(ValueError, "Unreceipted"):
            verify_stage(child)

    def test_shared_dormant_or_java_fastmachines_implementation_is_not_reused(self):
        self.write(self.core / "src/main/java/net/guizhanss/fastmachines/Other.java", b"class Other {}\n")
        self.assert_rejected_without_writes("source collision")

    def test_modified_test_source_is_rejected_at_exact_pin(self):
        self.write(self.addon / "src/test/kotlin/net/guizhanss/fastmachines/PlannerTest.kt", b"// tests removed\n")
        self.assert_rejected_without_writes("Pinned source bytes changed")

    def test_shared_source_pin_mismatch_is_rejected(self):
        self.write(self.project / "upstream/infinityexpansion2.sha", ("b" * 40 + "\n").encode())
        self.assert_rejected_without_writes("shared source/toolchain pins")

    def test_retained_probe_rejects_added_resource(self):
        probe.stage(self.core, self.addon, self.project)
        child = self.core / probe.CHILD_DIR
        self.write(child / probe.ASSET_ROOT / "unexpected.yml", b"new-resource: true\n")
        with self.assertRaisesRegex(ValueError, "Unreceipted"):
            verify_stage(child)

    def test_retained_probe_rejects_symlink_and_settings_drift(self):
        probe.stage(self.core, self.addon, self.project)
        child = self.core / probe.CHILD_DIR
        link = child / "injected.txt"
        link.symlink_to(self.addon / "README.md")
        with self.assertRaisesRegex(ValueError, "Symlink"):
            verify_stage(child)
        link.unlink()
        with (self.core / "settings.gradle.kts").open("ab") as output:
            output.write(b'include(":unreviewed")\n')
        with self.assertRaisesRegex(ValueError, "Shared root settings changed"):
            verify_stage(child)

    def test_retained_probe_rejects_symlink_build_boundary(self):
        probe.stage(self.core, self.addon, self.project)
        child = self.core / probe.CHILD_DIR
        (child / "build").symlink_to(self.root, target_is_directory=True)
        with self.assertRaisesRegex(ValueError, "Symlink at staged build boundary"):
            verify_stage(child)

    def test_source_receipt_cannot_claim_runtime_integration(self):
        probe.stage(self.core, self.addon, self.project)
        child = self.core / probe.CHILD_DIR
        path = child / "source-receipt.json"
        receipt = json.loads(path.read_bytes())
        receipt["runtime_registered"] = True
        path.write_text(json.dumps(receipt))
        with self.assertRaisesRegex(ValueError, "Invalid source-only"):
            verify_stage(child)

    def test_26_3_potion_comparison_preserves_modern_semantics_and_header(self):
        old = b'''// Original attribution preserved.
import net.guizhanss.guizhanlib.minecraft.utils.MinecraftVersionUtil
    if (this is PotionMeta && other is PotionMeta) {
        if (MinecraftVersionUtil.isAtLeast(1, 20, 5)) {
            if (this.basePotionType != other.basePotionType) return true
        } else {
            if (this.basePotionData != other.basePotionData) return true
        }
        if (this.customEffects != other.customEffects) return true
    }
'''
        path = "src/main/kotlin/net/guizhanss/fastmachines/utils/items/ItemExt.kt"
        adapted, count = probe.adapt_platform(path, old)
        self.assertEqual(count, 1)
        self.assertEqual(adapted, b'''// Original attribution preserved.
    if (this is PotionMeta && other is PotionMeta) {
        if (this.basePotionType != other.basePotionType) return true
        if (this.customEffects != other.customEffects) return true
    }
''')
        with self.assertRaisesRegex(ValueError, "potion compatibility anchor drift"):
            probe.adapt_platform(path, adapted)

    def test_position_adapter_keeps_exact_block_and_world_location_operations(self):
        old = b'''// Original FastMachines cache behavior.
import net.guizhanss.guizhanlib.kt.slimefun.extensions.position
import net.guizhanss.guizhanlib.kt.slimefun.extensions.location
private val pos = menu.location.position
val charge = machine.getCharge(pos.location)
machine.setCharge(pos.location, charge - energy)
val world = pos.world
'''
        path = "src/main/kotlin/net/guizhanss/fastmachines/implementation/items/machines/base/FastMachineCache.kt"
        adapted, count = probe.adapt_position(path, old)
        self.assertEqual(count, 1)
        self.assertEqual(adapted, b'''// Original FastMachines cache behavior.
import io.github.bakedlibs.dough.blocks.BlockPosition
private val pos = BlockPosition(menu.location)
val charge = machine.getCharge(pos.toLocation())
machine.setCharge(pos.toLocation(), charge - energy)
val world = pos.world
''')
        with self.assertRaisesRegex(ValueError, "shared position anchor drift"):
            probe.adapt_position(path, adapted)


if __name__ == "__main__":
    unittest.main()
