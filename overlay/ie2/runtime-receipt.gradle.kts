import groovy.json.JsonOutput
import java.security.MessageDigest
import java.util.zip.ZipFile
import org.gradle.language.jvm.tasks.ProcessResources

/** Record actual dependency bytes and the complete Kotlin entries before Shadow. */
abstract class WriteUnifiedRuntimeReceipt : DefaultTask() {
    @get:InputFiles
    @get:PathSensitive(PathSensitivity.NAME_ONLY)
    abstract val runtimeJars: ConfigurableFileCollection

    @get:OutputFile
    abstract val outputFile: RegularFileProperty

    @TaskAction
    fun writeReceipt() {
        val receipt = runtimeJars.files.sortedBy { it.name }.map { jar ->
            val kotlinEntries = if (jar.name.startsWith("kotlin-stdlib-") || jar.name.startsWith("kotlin-reflect-")) {
                ZipFile(jar).use { zip ->
                    zip.entries().asSequence().map { it.name }
                        .filter { it.startsWith("kotlin/") || it.startsWith("META-INF/services/kotlin.") ||
                            it.endsWith(".kotlin_module") || it.contains("/kotlin/") }
                        .filterNot { it.endsWith("/") || it.endsWith("/module-info.class") }
                        .sorted().toList()
                }
            } else emptyList()
            val kotlinServices = if (kotlinEntries.isEmpty()) emptyMap() else {
                ZipFile(jar).use { zip ->
                    kotlinEntries.filter { it.startsWith("META-INF/services/kotlin.") }
                        .associateWith { name ->
                            zip.getInputStream(zip.getEntry(name)).bufferedReader(Charsets.UTF_8).use { input ->
                                input.readLines().map { it.substringBefore('#').trim() }
                                    .filter { it.isNotEmpty() }.distinct().sorted()
                            }
                        }
                }
            }
            mapOf(
                "file" to jar.name,
                "sha256" to MessageDigest.getInstance("SHA-256").digest(jar.readBytes())
                    .joinToString("") { "%02x".format(it) },
                "kotlin_entries" to kotlinEntries,
                "kotlin_services" to kotlinServices
            )
        }
        outputFile.get().asFile.apply {
            parentFile.mkdirs()
            writeText(JsonOutput.prettyPrint(JsonOutput.toJson(receipt)) + "\n")
        }
    }
}

val receipt = tasks.register<WriteUnifiedRuntimeReceipt>("writeUnifiedRuntimeReceipt") {
    runtimeJars.from(configurations.named("runtimeClasspath"))
    outputFile.set(layout.buildDirectory.file("generated/unified-receipts/unified/runtime-libraries.json"))
}
tasks.named<ProcessResources>("processResources") {
    dependsOn(receipt)
    from(layout.buildDirectory.dir("generated/unified-receipts"))
}
