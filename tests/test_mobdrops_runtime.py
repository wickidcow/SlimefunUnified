"""Atomic MobDrops staging gates; actual parser behavior is tested by the Java probe."""
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import prepare_mobdrops_runtime as stage
import verify_mobdrops_stage as verify


# These minimal anchor fixtures test fail-closed transformations. They are not
# mock gameplay/compiler evidence; the isolated probe compiles the real pin.
CONFIG_ANCHORS = '''import org.bukkit.plugin.java.JavaPlugin;
    private final JavaPlugin instance;

    public Config(JavaPlugin instance) {
        this.instance = instance;
    }
    public Set<MobDrop> loadConfig() {
        instance.getConfig().getList("drops");
        instance.getLogger().warning("legacy schema");
        if (chance < 0.0D || chance > 100.0D) {}
        return mobDrops;
    }
    private void logSkipMsg(@Nonnull String reason) {
        instance.getLogger().warning(reason);
    }
'''
COMMAND_ANCHORS = '''            SfMobDrops.getInstance().reloadConfig();
            SfMobDrops.getInstance().loadDrops();
            sender.sendMessage(Component.text("Reloaded config!", NamedTextColor.DARK_GREEN));'''


class MobDropsStageTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.core = self.root / "core"
        self.addon = self.root / "addon"
        self.project = self.root / "project"
        self.core.mkdir()
        self.addon.mkdir()
        self.project.mkdir()
        self.write(self.core, "build.gradle.kts", b"sourceCompatibility = JavaVersion.VERSION_25\n")
        self.write(self.core, "src/main/kotlin/net/guizhanss/infinityexpansion2/InfinityExpansion2.kt", b"// staged fixture\n")
        for relative in (
            "upstream/mobdrops.sha", "upstream/legacy-core.sha", "licenses/mobdrops/COPYING-MIT.txt",
            "licenses/mobdrops/NOTICE.md", stage.SNAPSHOT,
            "scripts/verify_mobdrops_stage.py",
            "overlay/mobdrops/src/main/java/dev/walshy/sfmobdrops/SfMobDrops.java",
            "overlay/mobdrops/compile-receipt.gradle.kts",
            "overlay/mobdrops/tests/dev/walshy/sfmobdrops/MobDropsConfigSelfTest.java",
        ):
            self.write(self.project, relative, (ROOT / relative).read_bytes())
        files = {
            stage.PACKAGE + "SfMobDrops.java": b"// upstream entrypoint fixture\n",
            stage.PACKAGE + "Config.java": CONFIG_ANCHORS.encode(),
            stage.PACKAGE + "MobDropsCommand.java": COMMAND_ANCHORS.encode(),
            "src/main/resources/config.yml": b"drops: []\n",
            "src/main/resources/plugin.yml": b"name: SFMobDrops\n",
            "LICENSE": (ROOT / "licenses/mobdrops/COPYING-MIT.txt").read_bytes(),
            "pom.xml": b"<project/>\n",
            "README.md": b"Original MobDrops credits\n",
        }
        for name in ("Constants", "Guis", "drops/Drop", "drops/MobDrop"):
            files[stage.PACKAGE + name + ".java"] = ("// unchanged " + name + "\n").encode()
        self.entries = {path: (stage.git_blob(data), data) for path, data in files.items()}
        review = json.loads((ROOT / "licenses/mobdrops/sources.json").read_bytes())
        review["mobdrops"]["source_blobs"] = {path: blob for path, (blob, _) in self.entries.items()}
        self.write(self.project, "licenses/mobdrops/sources.json", json.dumps(review).encode())
        self.git_patch = patch.object(stage, "git", return_value=(ROOT / "upstream/legacy-core.sha").read_bytes())
        self.snapshot_patch = patch.object(stage, "snapshot", return_value=self.entries)
        self.git_patch.start()
        self.snapshot_patch.start()
        self.addCleanup(self.git_patch.stop)
        self.addCleanup(self.snapshot_patch.stop)

    @staticmethod
    def write(root, relative, data):
        path = root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)

    def run_stage(self):
        stage.stage(self.core, self.addon, self.project)

    def test_stage_preserves_original_config_license_and_four_java_sources(self):
        self.run_stage()
        receipt = json.loads((self.core / stage.RECEIPT).read_bytes())
        adapted = {r["upstream_path"] for r in receipt["files"] if r["adapted"]}
        self.assertEqual(adapted, {stage.PACKAGE + n + ".java" for n in ("SfMobDrops", "Config", "MobDropsCommand")})
        self.assertEqual((self.core / stage.ASSET_ROOT / "config.yml").read_bytes(), b"drops: []\n")
        self.assertEqual((self.core / stage.ASSET_ROOT / "COPYING-MIT").read_bytes(), self.entries["LICENSE"][1])
        self.assertFalse((self.core / "src/main/resources/plugin.yml").exists())
        self.assertFalse(receipt["runtime_registered"])
        self.assertFalse(receipt["artifact_built"])
        self.assertEqual(receipt["compile_status"], "not-run")
        self.assertEqual(receipt["java_files"], 7)
        self.assertEqual((self.core / stage.SNAPSHOT).read_bytes(), (ROOT / stage.SNAPSHOT).read_bytes())

    def test_existing_casefold_source_is_never_overwritten(self):
        self.write(self.core, stage.PACKAGE + "config.java", b"existing module\n")
        with self.assertRaisesRegex(ValueError, "overwrite"):
            self.run_stage()
        self.assertFalse((self.core / stage.RECEIPT).exists())
        self.assertFalse((self.core / stage.ASSET_ROOT).exists())
        self.assertEqual((self.core / stage.PACKAGE / "config.java").read_bytes(), b"existing module\n")

    def test_destination_directory_collision_fails_before_writes(self):
        (self.core / stage.PACKAGE / "Guis.java").mkdir(parents=True)
        with self.assertRaisesRegex(ValueError, "overwrite"):
            self.run_stage()
        self.assertFalse((self.core / stage.PACKAGE / "Config.java").exists())

    def test_non_directory_or_casefold_parent_collision_fails_before_writes(self):
        for directory in (False, True):
            with self.subTest(directory=directory):
                parent = self.core / "src/main/java/dev"
                parent.parent.mkdir(parents=True, exist_ok=True)
                if directory:
                    parent = parent.with_name("Dev")
                    parent.mkdir()
                else:
                    parent.write_text("not a directory")
                try:
                    with self.assertRaisesRegex(ValueError, "parent collision"):
                        self.run_stage()
                    self.assertFalse((self.core / stage.ASSET_ROOT).exists())
                finally:
                    parent.rmdir() if directory else parent.unlink()

    def test_drifted_anchor_fails_before_any_destination_write(self):
        path = stage.PACKAGE + "Config.java"
        data = self.entries[path][1].replace(b"instance.getLogger()", b"newLogger()")
        self.entries[path] = (stage.git_blob(data), data)
        with self.assertRaisesRegex(ValueError, "logger anchor drift"):
            self.run_stage()
        self.assertFalse((self.core / stage.PACKAGE).exists())

    def test_license_mismatch_fails_before_any_destination_write(self):
        self.write(self.project, "licenses/mobdrops/COPYING-MIT.txt", b"shortened license")
        with self.assertRaisesRegex(ValueError, "MIT license"):
            self.run_stage()
        self.assertFalse((self.core / stage.PACKAGE).exists())

    def test_symlinked_target_parent_is_rejected_without_external_write(self):
        external = self.root / "external"
        external.mkdir()
        target = self.core / "src/main/java/dev"
        target.parent.mkdir(parents=True)
        target.symlink_to(external, target_is_directory=True)
        with self.assertRaisesRegex(ValueError, "Symlink"):
            self.run_stage()
        self.assertEqual(list(external.iterdir()), [])

    def test_existing_identical_snapshot_is_reused(self):
        self.write(self.core, stage.SNAPSHOT, (ROOT / stage.SNAPSHOT).read_bytes())
        self.run_stage()
        self.assertEqual((self.core / stage.SNAPSHOT).read_bytes(), (ROOT / stage.SNAPSHOT).read_bytes())
        receipt = json.loads((self.core / stage.RECEIPT).read_bytes())
        self.assertIn(stage.SNAPSHOT, {entry["path"] for entry in receipt["staged_files"]})
        verify.verify_stage(self.core)
        with (self.core / stage.SNAPSHOT).open("a") as output:
            output.write("// changed after staging\n")
        with self.assertRaisesRegex(ValueError, "differs from reviewed bytes"):
            verify.verify_stage(self.core)

    def test_verifier_rejects_extra_java_and_resource_inputs(self):
        self.run_stage()
        verify.verify_stage(self.core)
        for relative in (stage.PACKAGE + "Unexpected.java", stage.ASSET_ROOT + "/plugin.yml"):
            with self.subTest(relative=relative):
                path = self.core / relative
                path.write_text("unreceipted input")
                try:
                    with self.assertRaisesRegex(ValueError, "Unreceipted"):
                        verify.verify_stage(self.core)
                finally:
                    path.unlink()

    def test_verifier_rejects_changed_resource_even_without_source_change(self):
        self.run_stage()
        (self.core / stage.ASSET_ROOT / "COPYING-MIT").write_text("truncated")
        with self.assertRaisesRegex(ValueError, "differs from reviewed bytes"):
            verify.verify_stage(self.core)

    def test_verifier_rejects_symlink_and_invalidates_prior_compile_receipt(self):
        self.run_stage()
        prior = self.core / verify.COMPILE_RECEIPT
        prior.parent.mkdir(parents=True)
        prior.write_text('{"compile_status":"passed"}')
        (self.core / stage.ASSET_ROOT / "foreign").symlink_to(self.root, target_is_directory=True)
        with self.assertRaisesRegex(ValueError, "Symlink"):
            verify.verify_stage(self.core, invalidate_receipt=True)
        self.assertFalse(prior.exists())

    def test_second_stage_is_rejected(self):
        self.run_stage()
        with self.assertRaisesRegex(ValueError, "already staged"):
            self.run_stage()

    def test_adapters_preserve_existing_headers_and_fail_on_doubled_anchors(self):
        header = b"// original source header\n"
        adapted = stage.adapt_config(header + CONFIG_ANCHORS.encode())
        self.assertTrue(adapted.startswith(header))
        self.assertIn(b"!Double.isFinite(chance)", adapted)
        self.assertIn(b"if (invalidEntries)", adapted)
        with self.assertRaisesRegex(ValueError, "anchor drift"):
            stage.adapt_command((COMMAND_ANCHORS + COMMAND_ANCHORS).encode())


if __name__ == "__main__":
    unittest.main()
