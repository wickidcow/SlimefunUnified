import groovy.json.JsonOutput
import groovy.json.JsonSlurper
import java.security.MessageDigest
import java.nio.file.Files
import java.util.zip.ZipEntry
import java.util.zip.ZipFile
import java.util.zip.ZipOutputStream
import javax.xml.parsers.DocumentBuilderFactory
import org.gradle.api.tasks.SourceSetContainer
import org.gradle.api.tasks.bundling.AbstractArchiveTask
import org.jetbrains.kotlin.gradle.tasks.KotlinCompile
import org.objectweb.asm.ClassReader
import org.objectweb.asm.ClassWriter
import org.objectweb.asm.Opcodes
import org.objectweb.asm.commons.ClassRemapper
import org.objectweb.asm.commons.Remapper

buildscript {
    repositories { mavenCentral() }
    dependencies { classpath("org.ow2.asm:asm-commons:9.9.1") }
}

plugins { kotlin("jvm") }

description = "Pinned FastMachines source compilation only; no registration or server artifact"

java {
    toolchain { languageVersion.set(JavaLanguageVersion.of(25)) }
    sourceCompatibility = JavaVersion.VERSION_25
    targetCompatibility = JavaVersion.VERSION_25
}
kotlin {
    jvmToolchain(25)
    compilerOptions {
        javaParameters = true
        jvmTarget = org.jetbrains.kotlin.gradle.dsl.JvmTarget.JVM_25
    }
}

val sharedMain = rootProject.extensions.getByType<SourceSetContainer>().named("main")
val sharedRuntime = rootProject.configurations.getByName("runtimeClasspath")
val paperApiVersion = providers.gradleProperty("paperApiVersion").orElse("26.3.build.+")
check(paperApiVersion.get().matches(Regex("26\\.3\\.build\\.(?:[0-9]+|\\+)"))) {
    "This source milestone requires the reviewed Paper 26.3 API target"
}
val originalApis = configurations.create("fastMachinesOriginalCompileApis") {
    isCanBeConsumed = false
    isCanBeResolved = true
}
val reviewedApiDirectory = providers.gradleProperty("fastMachinesCompileApiDirectory")

repositories {
    providers.gradleProperty("fastMachinesTestRepository").orNull?.let { directory ->
        maven(directory) {
            content {
                includeModule("org.jetbrains.kotlin", "kotlin-test")
                includeModule("org.jetbrains.kotlin", "kotlin-test-junit5")
                includeGroup("org.junit")
                includeGroup("org.junit.jupiter")
                includeGroup("org.junit.platform")
                includeGroup("org.opentest4j")
                includeGroup("org.apiguardian")
            }
        }
    }
    mavenCentral()
    maven("https://repo.papermc.io/repository/maven-public/")
    maven("https://maven.norain.city/snapshots")
    maven("https://jitpack.io")
}

dependencies {
    // Real core + IE2 classes, built by their source producer tasks in this run.
    // No released Slimefun, IE2 or FastMachines implementation JAR is accepted.
    compileOnly(files(sharedMain.map { it.output }))
    compileOnly(files(sharedRuntime))
    compileOnly("io.papermc.paper:paper-api:${paperApiVersion.get()}")
    compileOnly("com.google.code.findbugs:jsr305:3.0.2") { isTransitive = false }

    // Exact upstream optional APIs. These configurations never feed packaging.
    if (reviewedApiDirectory.isPresent) {
        // Offline recovery accepts only the same three exact reviewed binaries.
        // The task below checks the complete filename inventory and every hash.
        add(originalApis.name, files(fileTree(reviewedApiDirectory.get()) { include("*.jar") }))
    } else {
        add(originalApis.name, "com.github.SlimefunGuguProject:InfinityExpansion:bebf0bd0f9") { isTransitive = false }
        add(originalApis.name, "com.github.VoperAD:SlimeFrame:8af2379a01") { isTransitive = false }
        // Six used public APIs preserve their signatures in the shared IE2 API.
        add(originalApis.name, "net.guizhanss:SlimefunTranslation:e03b01a7b7") { isTransitive = false }
    }

    testImplementation(kotlin("test-junit5"))
    testRuntimeOnly("org.junit.platform:junit-platform-launcher")
}

/** Derived, checksum-bound optional API views; never runtime implementations. */
abstract class PrepareFastMachinesCompileApis : DefaultTask() {
    @get:InputFiles
    @get:PathSensitive(PathSensitivity.NAME_ONLY)
    abstract val originalJars: ConfigurableFileCollection
    @get:InputFile
    @get:PathSensitive(PathSensitivity.NONE)
    abstract val inputReceipt: RegularFileProperty
    @get:OutputDirectory
    abstract val outputDirectory: DirectoryProperty

    private fun digest(file: File) = MessageDigest.getInstance("SHA-256").digest(file.readBytes())
        .joinToString("") { "%02x".format(it) }

    @TaskAction
    fun prepare() {
        val review = JsonSlurper().parse(inputReceipt.get().asFile) as Map<*, *>
        val expected = review["files"] as Map<*, *>
        val mappings = review["mappings"] as Map<*, *>
        val jars = originalJars.files.sortedBy { it.name }
        check(jars.map { it.name }.toSet() == expected.keys) { "Unreviewed compile API inventory" }
        jars.forEach { jar ->
            check(digest(jar) == (expected[jar.name] as Map<*, *>)["sha256"]) {
                "Compile API bytes changed: ${jar.name}"
            }
        }
        val directory = outputDirectory.get().asFile
        check(!Files.isSymbolicLink(directory.toPath()))
        directory.mkdirs()
        directory.listFiles()?.forEach { check(it.delete()) { "Cannot clear stale compile API: $it" } }
        val receipts = jars.map { jar ->
            val item = expected[jar.name] as Map<*, *>
            val prefixes = (item["retained_class_prefixes"] as List<*>).map { it.toString() }
            val names = mutableSetOf<String>()
            val mappedTypes = sortedSetOf<String>()
            val removed = mutableListOf<String>()
            val retained = mutableListOf<String>()
            val derived = File(directory, jar.name)
            val remapper = object : Remapper(Opcodes.ASM9) {
                override fun map(internalName: String): String {
                    if (!internalName.startsWith("io/github/thebusybiscuit/slimefun4/libraries/")) return internalName
                    val entry = mappings.entries.singleOrNull {
                        internalName == it.key || internalName.startsWith(it.key.toString() + "/")
                    }
                    check(entry != null) { "Unreviewed shaded core API: $internalName in ${jar.name}" }
                    mappedTypes.add(internalName)
                    return entry.value.toString() + internalName.removePrefix(entry.key.toString())
                }
            }
            ZipFile(jar).use { zip ->
                ZipOutputStream(derived.outputStream().buffered()).use { output ->
                    zip.entries().asSequence().filterNot { it.isDirectory }.sortedBy { it.name }.forEach { entry ->
                        check(names.add(entry.name)) { "Duplicate optional API ZIP entry: ${jar.name}:${entry.name}" }
                        check(!entry.name.lowercase().contains("magicexpansion")) { "Excluded source in API input" }
                        check(!entry.name.startsWith("io/github/thebusybiscuit/slimefun4/")) {
                            "Optional API embeds released core: ${jar.name}:${entry.name}"
                        }
                        val isClass = entry.name.endsWith(".class")
                        val isLicense = entry.name.lowercase().let {
                            it.contains("license") || it.contains("copying") || it.contains("notice")
                        }
                        // Strip descriptors, nested JARs, bundled third-party implementation
                        // classes and signatures. Preserve every upstream license resource.
                        if ((!isClass || prefixes.none { entry.name.startsWith(it) }) && !isLicense) {
                            removed.add(entry.name)
                        } else {
                            val data = zip.getInputStream(entry).use { it.readBytes() }
                            val bytes = if (isClass) {
                                val writer = ClassWriter(0)
                                ClassReader(data).accept(ClassRemapper(writer, remapper), 0)
                                retained.add(entry.name)
                                writer.toByteArray()
                            } else data
                            output.putNextEntry(ZipEntry(entry.name).apply { time = 0L })
                            output.write(bytes)
                            output.closeEntry()
                        }
                    }
                }
            }
            check(retained.isNotEmpty()) { "No actual provider API classes retained from ${jar.name}" }
            mapOf("file" to jar.name, "coordinate" to item["coordinate"],
                "original_sha256" to digest(jar), "derived_sha256" to digest(derived),
                "mapped_types" to mappedTypes, "retained_classes" to retained,
                "excluded_entries" to removed, "usage" to "compile only; never packaged or loaded")
        }
        File(directory, "api-receipt.json").writeText(JsonOutput.prettyPrint(JsonOutput.toJson(receipts)) + "\n")
    }
}

val prepareApis = tasks.register<PrepareFastMachinesCompileApis>("prepareFastMachinesCompileApis") {
    originalJars.from(originalApis)
    inputReceipt.set(layout.projectDirectory.file("provenance/licenses/compile-api-inputs.json"))
    outputDirectory.set(layout.buildDirectory.dir("compile-api"))
}
val derivedApis = files(prepareApis.flatMap { it.outputDirectory }).asFileTree.matching { include("*.jar") }
dependencies { compileOnly(derivedApis) }

val stagedInputs = fileTree(layout.projectDirectory) {
    exclude("build/**", ".gradle/**", "source-receipt.json")
}
val verifySources = tasks.register<Exec>("verifyFastMachinesStagedSources") {
    // No outputs: always run, including when the compiler itself is up to date.
    inputs.files(stagedInputs)
    inputs.file(layout.projectDirectory.file("source-receipt.json"))
    workingDir(layout.projectDirectory)
    commandLine("python3", "verify-staged-source.py", ".", "--invalidate-receipt")
}

abstract class VerifyFastMachinesCompileClasspath : DefaultTask() {
    @get:InputFiles
    @get:PathSensitive(PathSensitivity.NAME_ONLY)
    abstract val compileInputs: ConfigurableFileCollection

    @TaskAction
    fun verify() {
        compileInputs.files.filter { it.extension == "jar" }.forEach { jar ->
            ZipFile(jar).use { zip ->
                for (entry in listOf(
                    "io/github/thebusybiscuit/slimefun4/implementation/Slimefun.class",
                    "net/guizhanss/infinityexpansion2/InfinityExpansion2.class",
                    "net/guizhanss/fastmachines/FastMachines.class"
                )) check(zip.getEntry(entry) == null) { "Released implementation on source classpath: ${jar.name}:$entry" }
                check(zip.entries().asSequence().none { it.name.lowercase().contains("magicexpansion") }) {
                    "Excluded module on source classpath: ${jar.name}"
                }
            }
        }
    }
}
val verifyClasspath = tasks.register<VerifyFastMachinesCompileClasspath>("verifyFastMachinesCompileClasspath") {
    dependsOn(prepareApis)
    compileInputs.from(configurations.compileClasspath)
}
tasks.named<KotlinCompile>("compileKotlin") {
    dependsOn(rootProject.tasks.named("compileJava"), rootProject.tasks.named("compileKotlin"),
        prepareApis, verifySources, verifyClasspath)
}
tasks.test {
    useJUnitPlatform()
    dependsOn(verifySources)
}
tasks.withType<AbstractArchiveTask>().configureEach { enabled = false }

abstract class WriteFastMachinesCompileReceipt : DefaultTask() {
    @get:InputFiles
    @get:PathSensitive(PathSensitivity.NAME_ONLY)
    abstract val compileInputs: ConfigurableFileCollection
    @get:InputFiles
    @get:PathSensitive(PathSensitivity.NAME_ONLY)
    abstract val testInputs: ConfigurableFileCollection
    @get:InputFiles
    @get:PathSensitive(PathSensitivity.RELATIVE)
    abstract val stagedSources: ConfigurableFileCollection
    @get:InputFiles
    @get:PathSensitive(PathSensitivity.RELATIVE)
    abstract val compiledClasses: ConfigurableFileCollection
    @get:InputFile
    @get:PathSensitive(PathSensitivity.NONE)
    abstract val sourceReceipt: RegularFileProperty
    @get:InputFile
    @get:PathSensitive(PathSensitivity.NONE)
    abstract val apiReceipt: RegularFileProperty
    @get:InputFile
    @get:PathSensitive(PathSensitivity.NONE)
    abstract val testResult: RegularFileProperty
    @get:InputFile
    @get:PathSensitive(PathSensitivity.NONE)
    abstract val sharedCoreClass: RegularFileProperty
    @get:InputFile
    @get:PathSensitive(PathSensitivity.NONE)
    abstract val sharedIE2Class: RegularFileProperty
    @get:OutputFile
    abstract val outputFile: RegularFileProperty

    private fun digest(file: File) = MessageDigest.getInstance("SHA-256").digest(file.readBytes())
        .joinToString("") { "%02x".format(it) }

    @TaskAction
    fun writeReceipt() {
        val source = JsonSlurper().parse(sourceReceipt.get().asFile) as Map<*, *>
        check(source["commit"] == "695ac4e5a8a0b3dcfc114c97b6a4f43c6254d1b6")
        check(source["kotlin_files"] == 72 && source["test_kotlin_files"] == 1)
        val classes = compiledClasses.files.filter { it.extension == "class" }.sortedBy { it.path }
        check(classes.any { it.name == "FastMachines.class" }) { "FastMachines entrypoint was not compiled" }
        check(classes.any { it.name == "FMItems.class" } && classes.any { it.name == "AllocationPlannerKt.class" })
        classes.forEach { file ->
            val bytes = file.readBytes()
            check(bytes.size > 8 && bytes.take(4) == listOf(0xca.toByte(), 0xfe.toByte(), 0xba.toByte(), 0xbe.toByte()))
            check(((bytes[6].toInt() and 255) shl 8) + (bytes[7].toInt() and 255) == 69) {
                "FastMachines class does not target Java 25: $file"
            }
        }
        val factory = DocumentBuilderFactory.newInstance()
        factory.setFeature("http://apache.org/xml/features/disallow-doctype-decl", true)
        val suite = factory.newDocumentBuilder().parse(testResult.get().asFile).documentElement
        check(suite.getAttribute("tests") == "4" && suite.getAttribute("failures") == "0"
            && suite.getAttribute("errors") == "0" && suite.getAttribute("skipped") == "0") {
            "All four actual pinned allocation tests must pass without skips"
        }
        val cases = suite.getElementsByTagName("testcase")
        val names = (0 until cases.length).map {
            (cases.item(it) as org.w3c.dom.Element).getAttribute("name").removeSuffix("()")
        }.toSet()
        check(names == setOf("mixed alternatives are allocated without duplication",
            "alternative stacks combine for one ingredient", "insufficient overlapping items are rejected",
            "multiple crafts produce an exact plan"))
        val classRoot = compiledClasses.files.first { it.name == "FastMachines.class" }.parentFile.parentFile.parentFile.parentFile
        val receipt = mapOf(
            "schema" to 1, "module" to "fastmachines", "source_pin" to source["commit"],
            "source_tree" to source["source_tree"], "shared_source_pins" to source["shared_source_pins"],
            "compile_status" to "passed", "runtime_registered" to false, "artifact_built" to false,
            "runtime_qualified" to false, "java_release" to 25, "kotlin_compiler" to "2.3.21",
            "source_receipt_sha256" to digest(sourceReceipt.get().asFile),
            "compile_api_receipt_sha256" to digest(apiReceipt.get().asFile),
            "compile_api_views" to JsonSlurper().parse(apiReceipt.get().asFile),
            "upstream_allocation_tests" to mapOf("passed" to 4, "failed" to 0, "skipped" to 0,
                "names" to names.sorted(), "xml_sha256" to digest(testResult.get().asFile)),
            "shared_compiled_core_sha256" to digest(sharedCoreClass.get().asFile),
            "shared_compiled_ie2_sha256" to digest(sharedIE2Class.get().asFile),
            "compiled_classes" to classes.map { mapOf("path" to it.relativeTo(classRoot).invariantSeparatorsPath, "sha256" to digest(it)) },
            "compile_jars" to compileInputs.files.filter { it.extension == "jar" }.sortedBy { it.name }
                .map { mapOf("file" to it.name, "sha256" to digest(it)) },
            "test_jars" to testInputs.files.filter { it.extension == "jar" }.sortedBy { it.name }
                .map { mapOf("file" to it.name, "sha256" to digest(it)) }
        )
        outputFile.get().asFile.apply {
            parentFile.mkdirs()
            writeText(JsonOutput.prettyPrint(JsonOutput.toJson(receipt)) + "\n")
        }
    }
}
tasks.register<WriteFastMachinesCompileReceipt>("writeFastMachinesCompileReceipt") {
    dependsOn(tasks.named("compileKotlin"), tasks.test)
    outputs.upToDateWhen { false }
    compileInputs.from(configurations.compileClasspath)
    testInputs.from(configurations.testRuntimeClasspath)
    stagedSources.from(stagedInputs)
    compiledClasses.from(fileTree(layout.buildDirectory.dir("classes/kotlin/main")) { include("**/*.class") })
    sourceReceipt.set(layout.projectDirectory.file("source-receipt.json"))
    apiReceipt.set(prepareApis.flatMap { it.outputDirectory.file("api-receipt.json") })
    testResult.set(layout.buildDirectory.file("test-results/test/TEST-net.guizhanss.fastmachines.core.recipes.RecipeCraftingTest.xml"))
    sharedCoreClass.set(rootProject.layout.buildDirectory.file("classes/java/main/io/github/thebusybiscuit/slimefun4/implementation/Slimefun.class"))
    sharedIE2Class.set(rootProject.layout.buildDirectory.file("classes/kotlin/main/net/guizhanss/infinityexpansion2/InfinityExpansion2.class"))
    outputFile.set(layout.buildDirectory.file("reports/fastmachines/compile-receipt.json"))
}
