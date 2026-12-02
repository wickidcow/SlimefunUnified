#!/usr/bin/env python3
"""Source-boundary regressions on the actual generated candidate, not gameplay tests."""
from pathlib import Path
import re
import sys
import unittest


CHILD = ".unified-networksexp/src/main/java/"
NET = "io/github/sefiraat/networks/"
FILES = {
    "facade": CHILD + NET + "Networks.java",
    "context": CHILD + NET + "unified/NetworksHostContext.java",
    "doctor": CHILD + NET + "diagnostics/LegacyDoctorBridge.java",
    "table": CHILD + "com/ytdd9527/networksexpansion/implementation/machines/manual/StorageUnitUpgradeTable.java",
    "bridge": "src/main/java/com/wickidcow/slimefununified/runtime/UnifiedNetworks.java",
    "core": "src/main/java/io/github/thebusybiscuit/slimefun4/implementation/Slimefun.java",
}


def ordered(text, tokens, label):
    position = 0
    for token in tokens:
        found = text.find(token, position)
        if found < 0:
            raise ValueError(f"{label}: missing or reordered boundary {token}")
        position = found + len(token)


def validate_sources(files):
    source = {key: re.sub(r"\s+", "", value) for key, value in files.items()}
    facade = source["facade"]
    if "classNetworksextendsio.github.sefiraat.networks.unified.NetworksHostContext{" not in facade:
        raise ValueError("Networks must use the shared-host addon facade")
    if "publicJavaPlugingetJavaPlugin(){returnhost;}" not in facade or "disablePlugin(" in facade:
        raise ValueError("Facade may not impersonate or disable the shared JavaPlugin")
    for owner in (source["doctor"], source["context"]):
        without_owned_listener = owner.replace("HandlerList.unregisterAll(listener)", "")
        if "cancelTasks(" in owner or "unregisterAll(" in without_owned_listener:
            raise ValueError("Shutdown crosses the module task/listener/service ownership boundary")
    if "unregister(provider)" not in source["doctor"]:
        raise ValueError("Doctor cleanup must remove exact retained providers")
    ordered(source["bridge"], ["module=closeable;", 'getMethod("enableModule").invoke(result);',
                               'registerBundledAddon("networks",addon);'], "Startup handle publication")
    shutdown = facade.split("publicvoidclose(){", 1)[1].split("privatevoidfailStartup(", 1)[0]
    if shutdown.count("DataStorage.clearRuntimeCache();") != 1:
        raise ValueError("Persistent shutdown ordering: cache clear must occur once after the drain")
    ordered(shutdown, ["closeProducers();", "NetworkObject.stopSharedTicker();", "ID.saveId();", "saveConfig();",
                       "DataStorage.saveAmountChange();", "DataStorage.checkpointPendingChangesForShutdown();",
                       "queryQueue.shutdown(timeoutMillis);", "if(!databaseWorkerStopped){",
                       "thrownewIllegalStateException(", "DataStorage.checkpointPendingChangesForShutdown();",
                       "if(persistenceFailure){", "thrownewIllegalStateException(", "dataSource.close();",
                       "DataStorage.clearRuntimeCache();", "instance=null;"], "Persistent shutdown ordering")
    ordered(source["core"].split("publicvoidonDisable(){", 1)[1],
            ["if(!com.wickidcow.slimefununified.runtime.UnifiedNetworks.stop())return;", "InfinityExpansion2::stop",
             "databaseManager::shutdown"], "Retained worker/core storage lifetime")
    table = source["table"].split("privatevoidcraft(", 1)[1].split("privatebooleanmatch(", 1)[0]
    ordered(table, ["denyPlayerCraft(p,out)", "commitInputs=java.util.Arrays.stream(inputs)", "stack.clone()",
                   "newNetworkCraftEvent(", "callEvent(event)", "denyPlayerCraft(p,event.getOutput())",
                   "out=event.getOutput();", "out==null||out.getType().isAir()||out.getAmount()<=0",
                   "java.util.Objects.equals(commitInputs[i],menu.getItemInSlot(inputSlots[i]))",
                   "getBoundId(menu.getItemInSlot(inputSlots[4]))!=id", "getBoundId(out)!=id",
                   "itemInSlot=menu.getItemInSlot(outputSlot);", "if(id!=-1&&!outputEmpty)return;",
                   "(long)itemInSlot.getAmount()+out.getAmount()", "DataStorage.isContainerLoaded(id)",
                   "upgrade(data)", "DataStorage.requestStorageData(id)", "if(outputEmpty){",
                   "BlockMenuUtil.consumeItem(menu,slot)"], "Drawer manual-craft commit boundary")
    committing = table.split("DataStorage.isContainerLoaded(id)", 1)[1].split("BlockMenuUtil.consumeItem(menu,slot)", 1)[0]
    if "return;" in committing:
        raise ValueError("Drawer can abort after persistent upgrade but before the accepted craft commits")


class RuntimeSourceBoundaries(unittest.TestCase):
    def reject(self, file, before, after, reason):
        changed = dict(self.files)
        self.assertEqual(changed[file].count(before), 1)
        changed[file] = changed[file].replace(before, after)
        with self.assertRaisesRegex(ValueError, reason):
            validate_sources(changed)

    def test_actual_generated_source_boundaries(self):
        validate_sources(self.files)

    def test_host_wide_service_cleanup_is_rejected(self):
        self.reject("doctor", "Bukkit.getServicesManager().unregister(provider)",
                    "Bukkit.getServicesManager().unregisterAll(plugin.getJavaPlugin())", "ownership")

    def test_returning_the_facade_as_java_plugin_is_rejected(self):
        self.reject("facade", "return host;", "return this;", "impersonate")

    def test_early_worker_context_clear_is_rejected(self):
        self.reject("facade", "        boolean persistenceFailure = false;",
                    "        DataStorage.clearRuntimeCache();\n        boolean persistenceFailure = false;", "ordering")

    def test_missing_module_config_flush_is_rejected(self):
        self.reject("facade", "                saveConfig();", "                // no config flush", "ordering")

    def test_early_authored_output_policy_bypass_is_rejected(self):
        self.reject("table", "com.wickidcow.slimefununified.runtime.UnifiedRuntime.denyPlayerCraft(p, out)",
                    "false", "commit boundary")

    def test_mutable_event_array_cannot_be_the_commit_snapshot(self):
        self.reject("table", ".map(stack -> stack == null ? null : stack.clone()).toArray(ItemStack[]::new)",
                    ".toArray(ItemStack[]::new)", "commit boundary")

    def test_post_event_capacity_bypass_is_rejected(self):
        self.reject("table", "                if (id != -1 && !outputEmpty) return;",
                    "                // output slot not revalidated", "commit boundary")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("Usage: test_networks_runtime_sources.py <actual-staged-core>")
    root = Path(sys.argv[1])
    RuntimeSourceBoundaries.files = {key: (root / path).read_text() for key, path in FILES.items()}
    unittest.main(argv=[sys.argv[0]], verbosity=2)
