import groovy.json.JsonOutput
import groovy.json.JsonSlurper
import java.security.MessageDigest
import org.gradle.jvm.tasks.Jar

// The source-only probe deliberately remains unchanged. Its project-backed test
// actions need configuration cache disabled when reused by a runtime assembly.
listOf("verifyMobDropsStagedInputs", "compileMobDropsConfigSelfTest", "mobDropsConfigSelfTest",
       "writeMobDropsCompileReceipt").forEach { name ->
    tasks.named(name) {
        notCompatibleWithConfigurationCache("Pinned MobDrops parser/provenance tasks read the disposable project")
    }
}

val mobdropsRuntimeReceipt = layout.buildDirectory.file("reports/mobdrops/runtime-receipt.json")
val mobdropsRuntimeClasses = listOf(
    "dev/walshy/sfmobdrops/Config.class", "dev/walshy/sfmobdrops/Constants.class",
    "dev/walshy/sfmobdrops/Guis.class", "dev/walshy/sfmobdrops/MobDropsCommand.class",
    "dev/walshy/sfmobdrops/SfMobDrops.class", "dev/walshy/sfmobdrops/SfMobDrops\$HostCommand.class",
    "dev/walshy/sfmobdrops/drops/Drop.class", "dev/walshy/sfmobdrops/drops/MobDrop.class",
    "com/wickidcow/slimefununified/mobdrops/DropSnapshotStore.class",
    "com/wickidcow/slimefununified/runtime/UnifiedMobDrops.class",
)
fun mobdropsRuntimeSha(file: File): String = MessageDigest.getInstance("SHA-256").digest(file.readBytes())
    .joinToString("") { "%02x".format(it) }

val writeMobDropsRuntimeReceipt = tasks.register("writeMobDropsRuntimeReceipt") {
    dependsOn(tasks.named("writeMobDropsCompileReceipt"))
    notCompatibleWithConfigurationCache("Receipts inspect the actual compiled module classes after parser tests")
    doLast {
        val source = file(".unified-mobdrops/source-receipt.json")
        val compile = file("build/reports/mobdrops/compile-receipt.json")
        val sourceRecord = JsonSlurper().parse(source) as Map<*, *>
        val compileRecord = JsonSlurper().parse(compile) as Map<*, *>
        check(sourceRecord["runtime_activation"] == true)
        check(compileRecord["compile_status"] == "passed" && compileRecord["configuration_snapshot_tests"] == "passed")
        check(compileRecord["source_receipt_sha256"] == mobdropsRuntimeSha(source))
        val actual = fileTree("build/classes/java/main/dev/walshy/sfmobdrops") { include("**/*.class") }
            .files.map { it.relativeTo(file("build/classes/java/main")).invariantSeparatorsPath }.toSet()
        check(actual == mobdropsRuntimeClasses.filter { it.startsWith("dev/walshy/sfmobdrops/") }.toSet()) {
            "Unexpected or missing MobDrops implementation classes"
        }
        val entries = mobdropsRuntimeClasses.map { path ->
            val compiled = file("build/classes/java/main/$path")
            check(compiled.isFile) { "Missing genuine MobDrops compiler output: $path" }
            mapOf("path" to path, "sha256" to mobdropsRuntimeSha(compiled))
        }
        val receipt = mapOf(
            "schema" to 1, "module" to "mobdrops",
            "source_pin" to "8943594f006a443ce8a77113f76709c871d03697",
            "status" to "compiled-runtime-candidate", "java_release" to 25,
            "runtime_registered" to false, "artifact_verified" to false,
            "source_receipt_sha256" to mobdropsRuntimeSha(source),
            "compile_receipt_sha256" to mobdropsRuntimeSha(compile),
            "compiled_classes" to entries,
            "new_runtime_dependencies" to emptyList<String>(),
        )
        mobdropsRuntimeReceipt.get().asFile.apply {
            parentFile.mkdirs()
            writeText(JsonOutput.prettyPrint(JsonOutput.toJson(receipt)) + "\n")
        }
    }
}

// MobDrops already belongs to main's actual source output. Only its receipts are
// added here; no standalone addon JAR, extra API graph or runtime library is used.
tasks.named<Jar>("shadowJar") {
    dependsOn(writeMobDropsRuntimeReceipt)
    from(layout.projectDirectory.file(".unified-mobdrops/source-receipt.json")) {
        into("unified/addons/mobdrops")
    }
    from(layout.buildDirectory.file("reports/mobdrops/compile-receipt.json")) {
        into("unified/addons/mobdrops")
    }
    from(mobdropsRuntimeReceipt) { into("unified/addons/mobdrops") }
}
