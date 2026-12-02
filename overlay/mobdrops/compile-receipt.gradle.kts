import groovy.json.JsonOutput
import groovy.json.JsonSlurper
import java.security.MessageDigest
import java.util.zip.ZipFile
import org.gradle.api.tasks.SourceSetContainer
import org.gradle.api.tasks.compile.JavaCompile

// Applied only by the isolated compiler probe; never packages a server artifact.
val mobdropsMain = extensions.getByType<SourceSetContainer>().named("main")
val mobdropsClasspath = configurations.named("compileClasspath")
val mobdropsReceipt = layout.buildDirectory.file("reports/mobdrops/compile-receipt.json")
fun mobdropsSha(file: File): String = MessageDigest.getInstance("SHA-256").digest(file.readBytes())
    .joinToString("") { "%02x".format(it) }

fun verifyMobDropsInputs() {
        val source = JsonSlurper().parse(file(".unified-mobdrops/source-receipt.json")) as Map<*, *>
        check(source["commit"] == "8943594f006a443ce8a77113f76709c871d03697")
        (source["staged_files"] as List<*>).forEach { raw ->
            val entry = raw as Map<*, *>
            val input = file(entry["path"].toString())
            check(input.isFile && mobdropsSha(input) == entry["sha256"]) {
                "Staged MobDrops source changed: ${entry["path"]}"
            }
        }
        mobdropsClasspath.get().files.filter { it.extension == "jar" }.forEach { jar ->
            ZipFile(jar).use { zip ->
                check(zip.getEntry("dev/walshy/sfmobdrops/SfMobDrops.class") == null) {
                    "Standalone MobDrops JAR cannot be a source compiler input"
                }
                check(zip.getEntry("io/github/thebusybiscuit/slimefun4/implementation/Slimefun.class") == null) {
                    "A released core JAR cannot replace actual shared source outputs"
                }
            }
        }
}

// A JavaCompile action is skipped on a cache hit. This no-output verification
// task always runs, even when javac's unchanged classes are restored or reused.
val mobdropsVerifyInputs = tasks.register<Exec>("verifyMobDropsStagedInputs") {
    inputs.file(file(".unified-mobdrops/source-receipt.json"))
    inputs.files(fileTree("src/main/java/dev/walshy/sfmobdrops"))
    inputs.files(fileTree("src/main/resources/unified/addons/mobdrops"))
    inputs.files(fileTree(".unified-mobdrops"))
    inputs.file(file("src/main/java/com/wickidcow/slimefununified/mobdrops/DropSnapshotStore.java"))
    workingDir(projectDir)
    commandLine("python3", ".unified-mobdrops/verify-staged-source.py", ".", "--invalidate-receipt")
    doLast {
        verifyMobDropsInputs()
    }
}
tasks.named<JavaCompile>("compileJava") { dependsOn(mobdropsVerifyInputs) }

val mobdropsTestCompile = tasks.register<JavaCompile>("compileMobDropsConfigSelfTest") {
    dependsOn(tasks.named("compileJava"))
    source(fileTree(".unified-mobdrops/tests") { include("**/*.java") })
    classpath = mobdropsMain.get().output + mobdropsClasspath.get()
    destinationDirectory.set(layout.buildDirectory.dir("classes/java/mobdropsConfigTest"))
    options.release.set(25)
    options.encoding = "UTF-8"
}
val mobdropsTest = tasks.register<JavaExec>("mobDropsConfigSelfTest") {
    dependsOn(mobdropsTestCompile)
    classpath = files(mobdropsTestCompile.flatMap { it.destinationDirectory }) +
        mobdropsMain.get().output + mobdropsClasspath.get()
    mainClass.set("dev.walshy.sfmobdrops.MobDropsConfigSelfTest")
}
tasks.register("writeMobDropsCompileReceipt") {
    dependsOn(mobdropsTest, mobdropsVerifyInputs)
    doLast {
        // Recheck after compilation/tests as well as before cache reuse.
        verifyMobDropsInputs()
        val names = listOf("Config", "Constants", "Guis", "MobDropsCommand", "SfMobDrops", "drops/Drop", "drops/MobDrop")
        val compiled = names.map { name -> file("build/classes/java/main/dev/walshy/sfmobdrops/$name.class") }
        check(compiled.all { it.isFile }) { "Every pinned MobDrops Java source must genuinely compile" }
        val receipt = mapOf(
            "schema" to 1, "module" to "mobdrops",
            "source_pin" to "8943594f006a443ce8a77113f76709c871d03697",
            "compile_status" to "passed", "configuration_snapshot_tests" to "passed", "java_release" to 25,
            "runtime_registered" to false, "artifact_built" to false,
            "source_receipt_sha256" to mobdropsSha(file(".unified-mobdrops/source-receipt.json")),
            "compiled_classes" to compiled.map { mapOf("path" to it.relativeTo(projectDir).path, "sha256" to mobdropsSha(it)) },
            "compile_jars" to mobdropsClasspath.get().files.filter { it.extension == "jar" }.sortedBy { it.name }
                .map { mapOf("file" to it.name, "sha256" to mobdropsSha(it)) }
        )
        mobdropsReceipt.get().asFile.apply {
            parentFile.mkdirs()
            writeText(JsonOutput.prettyPrint(JsonOutput.toJson(receipt)) + "\n")
        }
    }
}
