import contextlib
import io
import json
from pathlib import Path
import struct
import sys
import tempfile
import unittest
from unittest import mock
import xml.etree.ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import prepare_fastmachines_runtime as stage
import verify_fastmachines_runtime as proof


class FastMachinesRuntimeAdaptationTest(unittest.TestCase):
    def test_listener_redirect_keeps_event_behavior_and_original_comment(self):
        source = b'''// Original source header.
plugin.server.pluginManager.registerEvents(this, plugin)
if (BlockStorage.check(event.block) is NotACauldron) { event.isCancelled = true }
'''
        result = stage.adapt(stage.PACKAGE + "implementation/listeners/CauldronListener.kt", source)
        self.assertEqual(result, source.replace(b"plugin.server.pluginManager.registerEvents(this, plugin)",
                                                b"plugin.registerListener(this)"))
        with self.assertRaisesRegex(ValueError, "anchor drift"):
            stage.adapt(stage.PACKAGE + "implementation/listeners/CauldronListener.kt", source * 2)

    def test_tick_body_period_and_inventory_logic_are_not_rewritten(self):
        source = b'''import org.bukkit.Bukkit
Bukkit.getScheduler().runTaskTimer(FastMachines.instance, Runnable {
    val period = FastMachines.configService.fmTickRate.value.toLong()
    cache.tick()
}, period, period)
'''
        result = stage.adapt(stage.PACKAGE + "implementation/tasks/FastMachineTickingTask.kt", source)
        self.assertEqual(result, source.replace(b"import org.bukkit.Bukkit\n", b"").replace(
            b"Bukkit.getScheduler().runTaskTimer(FastMachines.instance, Runnable {",
            b"FastMachines.scheduler().repeat(Runnable {"))

    def test_historical_key_namespace_is_explicit_and_suffix_unchanged(self):
        source = b'''import net.guizhanss.fastmachines.FastMachines
internal fun fmKey(key: String) = NamespacedKey(FastMachines.instance, key)
val DISPLAY_ITEM = fmKey("display_item")
'''
        result = stage.adapt(stage.PACKAGE + "utils/constants/Keys.kt", source)
        self.assertIn(b'NamespacedKey.fromString("fastmachines:$key")', result)
        self.assertIn(b'val DISPLAY_ITEM = fmKey("display_item")', result)
        self.assertNotIn(b"FastMachines.instance", result)

    def test_config_fields_defaults_and_bounds_stay_original(self):
        source = b'''import net.guizhanss.guizhanlib.kt.slimefun.config.addonConfig
private val config = addonConfig(plugin, "config.yml") {
    fmTickRate = int("fast-machines.tick-rate", 10, 5, 600)
    fmUseEnergy = boolean("fast-machines.use-energy", true)
}
'''
        result = stage.adapt(stage.PACKAGE + "core/services/ConfigService.kt", source)
        self.assertEqual(result.split(b"{", 1)[1], source.split(b"{", 1)[1])
        self.assertIn(b"FastMachinesPrimaryConfig(plugin.dataFolder)", result)

    def test_translation_metadata_work_is_serialized_with_module_cleanup(self):
        source = b'''plugin.server.pluginManager.registerEvents(this, plugin)
FastMachines.scheduler().runAsync { FastMachines.integrationService.loadTranslations() }
'''
        result = stage.adapt(stage.PACKAGE + "implementation/listeners/TranslationListener.kt", source)
        self.assertIn(b"scheduler().run {", result)
        self.assertNotIn(b"runAsync", result)
        self.assertIn(b"plugin.registerListener(this)", result)

    def test_verifier_does_not_create_unreceipted_python_cache(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "verify-staged-source.py").write_text("def verify_stage(root):\n    return None\n")
            (root / "source-receipt.json").write_text("{}")
            with self.assertRaises(KeyError):
                proof.verify(root)
            self.assertEqual({path.name for path in root.iterdir()}, {"verify-staged-source.py", "source-receipt.json"})

    def test_changed_staged_input_invalidates_older_runtime_success_before_rejection(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            verifier = Path(proof.__file__).with_name("verify_fastmachines_stage.py").read_bytes()
            (root / "verify-staged-source.py").write_bytes(verifier)
            (root / "Example.kt").write_bytes(b"// changed after compilation\n")
            (root / "source-receipt.json").write_text(json.dumps({"staged_files": [
                {"path": "verify-staged-source.py", "sha256": proof.sha256(verifier)},
                {"path": "Example.kt", "sha256": proof.sha256(b"// originally compiled\n")},
            ]}))
            previous = root / proof.RECEIPT
            previous.parent.mkdir(parents=True)
            previous.write_text('{"compile_status":"passed"}')
            with self.assertRaisesRegex(ValueError, "Staged input differs"):
                proof.verify(root, invalidate=True)
            self.assertFalse(previous.exists())

    def test_receipt_invalidation_refuses_symlink_without_touching_destination(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            destination = root / "other-receipt.json"
            destination.write_bytes(b"keep other receipt")
            previous = root / proof.RECEIPT
            previous.parent.mkdir(parents=True)
            previous.symlink_to(destination)
            with self.assertRaisesRegex(ValueError, "Symlink in runtime input"):
                proof.verify(root, invalidate=True)
            self.assertEqual(destination.read_bytes(), b"keep other receipt")
            self.assertTrue(previous.is_symlink())


def class_bytes(name, parent="java/lang/Object", major=69):
    """Minimal class header fixture for the bytecode ownership gate, never executed."""
    strings = (name, parent, "io/github/thebusybiscuit/slimefun4/api/SlimefunAddon", "java/lang/AutoCloseable")
    constants = b""
    for index, text in enumerate(strings):
        raw = text.encode()
        constants += b"\x01" + struct.pack(">H", len(raw)) + raw
        constants += b"\x07" + struct.pack(">H", index * 2 + 1)
    return b"\xca\xfe\xba\xbe" + struct.pack(">HHH", 0, major, 9) + constants + struct.pack(">HHHHHHHHH", 0x31, 2, 4, 2, 6, 8, 0, 0, 0)


class FastMachinesRuntimeCompilerReceiptTest(unittest.TestCase):
    """Temporary post-compiler fixtures test rejection; no fixture is native evidence."""

    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.source = {"shared_source_pins": {"core": "a" * 40, "infinityexpansion2": "b" * 40}}
        self.write("source-receipt.json", json.dumps(self.source).encode())
        for path in proof.SENTINELS:
            self.write("build/classes/kotlin/main/" + path, class_bytes(path.removesuffix(".class")))
        suite = ET.Element("testsuite", name=proof.LIFECYCLE_CLASS, tests=str(len(proof.LIFECYCLE_TESTS)), failures="0", errors="0", skipped="0")
        for name in sorted(proof.LIFECYCLE_TESTS):
            ET.SubElement(suite, "testcase", name=name, classname=proof.LIFECYCLE_CLASS)
        self.xml_path = "build/test-results/test/TEST-" + proof.LIFECYCLE_CLASS + ".xml"
        self.write(self.xml_path, ET.tostring(suite))
        self.compiler = {
            "source_pin": proof.SOURCE_PIN, "compile_status": "passed", "java_release": 25,
            "source_receipt_sha256": proof.sha256((self.root / "source-receipt.json").read_bytes()),
            "runtime_registered": False, "artifact_built": False, "runtime_qualified": False,
            "upstream_allocation_tests": {"passed": 4, "failed": 0, "skipped": 0},
        }
        self.rebind()
        patch = mock.patch.object(proof, "verify", return_value=self.source)
        patch.start()
        self.addCleanup(patch.stop)

    def write(self, path, data):
        target = self.root / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)

    def rebind(self):
        directory = self.root / "build/classes/kotlin/main"
        self.compiler["compiled_classes"] = [{"path": path.relative_to(directory).as_posix(), "sha256": proof.sha256(path.read_bytes())}
                                               for path in sorted(directory.rglob("*.class"))]
        self.write(proof.COMPILE, json.dumps(self.compiler).encode())

    def test_receipt_keeps_activation_artifact_and_gameplay_false(self):
        with contextlib.redirect_stdout(io.StringIO()):
            proof.write_receipt(self.root)
        receipt = json.loads((self.root / proof.RECEIPT).read_bytes())
        for field in ("activation_enabled", "artifact_built", "runtime_registered", "runtime_qualified"):
            self.assertIs(receipt[field], False)
        self.assertEqual(receipt["lifecycle_tests"]["passed"], 9)

    def test_standalone_plugin_superclass_is_rejected_from_actual_bytes(self):
        self.write("build/classes/kotlin/main/" + proof.PREFIX + "FastMachines.class",
                   class_bytes(proof.PREFIX + "FastMachines", "org/bukkit/plugin/java/JavaPlugin"))
        self.rebind()
        with self.assertRaisesRegex(ValueError, "standalone plugin lifecycle"):
            proof.write_receipt(self.root)

    def test_missing_actual_helper_or_changed_output_rejects(self):
        path = "build/classes/kotlin/main/" + proof.PREFIX + "unified/FastMachinesScheduler.class"
        (self.root / path).unlink()
        self.rebind()
        with self.assertRaisesRegex(ValueError, "class inventory differs"):
            proof.write_receipt(self.root)

    def test_skipped_lifecycle_test_is_not_runtime_adapter_success(self):
        xml = ET.fromstring((self.root / self.xml_path).read_bytes())
        ET.SubElement(xml.find("testcase"), "skipped")
        self.write(self.xml_path, ET.tostring(xml))
        with self.assertRaisesRegex(ValueError, "without skips"):
            proof.write_receipt(self.root)

    def test_wrong_java_target_or_stale_source_hash_rejects(self):
        self.compiler["source_receipt_sha256"] = "f" * 64
        self.rebind()
        with self.assertRaisesRegex(ValueError, "compiler receipt"):
            proof.write_receipt(self.root)
        with self.assertRaisesRegex(ValueError, "Java25"):
            proof.class_identity(class_bytes(proof.PREFIX + "FastMachines", major=65))


if __name__ == "__main__":
    unittest.main()
