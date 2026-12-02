import groovy.json.JsonOutput
import groovy.json.JsonSlurper
import java.security.MessageDigest
import java.util.zip.ZipFile
import java.util.zip.ZipEntry
import java.util.zip.ZipOutputStream
import org.gradle.api.artifacts.component.ModuleComponentIdentifier
import org.gradle.api.tasks.SourceSetContainer
import org.gradle.api.tasks.bundling.AbstractArchiveTask
import org.objectweb.asm.ClassReader
import org.objectweb.asm.ClassWriter
import org.objectweb.asm.Opcodes
import org.objectweb.asm.commons.ClassRemapper
import org.objectweb.asm.commons.Remapper

buildscript {
    repositories { mavenCentral() }
    dependencies { classpath("org.ow2.asm:asm-commons:9.9.1") }
}

plugins { java }

description = "Pinned Networks source compilation only; never a server artifact"

java {
    toolchain { languageVersion.set(JavaLanguageVersion.of(25)) }
    sourceCompatibility = JavaVersion.VERSION_25
    targetCompatibility = JavaVersion.VERSION_25
}

val paperApiVersion = providers.gradleProperty("paperApiVersion").orElse("26.3.build.+")
val sharedMain = rootProject.extensions.getByType<SourceSetContainer>().named("main")
// Kotlin's root runtime uses annotations 13.0, which has no TYPE_USE target.
// Opaque runtime files cannot be version-evicted by this child's Paper graph.
val sharedRuntime = rootProject.configurations.getByName("runtimeClasspath").incoming.artifactView {
    componentFilter { id ->
        id !is ModuleComponentIdentifier || id.group != "org.jetbrains" || id.module != "annotations"
    }
}.files
val originalApis = configurations.create("networksOriginalCompileApis") {
    isCanBeConsumed = false
    isCanBeResolved = true
}

repositories {
    mavenCentral()
    maven("https://repo.papermc.io/repository/maven-public/")
    maven("https://jitpack.io")
    maven("https://repo.bg-software.com/repository/api/")
    maven("https://nexus.neetgames.com/repository/maven-public/")
    exclusiveContent {
        forRepository { maven("https://api.modrinth.com/maven") }
        filter { includeModule("maven.modrinth", "Bt25s2nb") }
    }
    // This synthetic coordinate names an existing, checksum-pinned GitHub
    // release asset. Never ask unrelated Maven hosts to resolve it: their
    // authentication or transport failures can prevent the correct lookup.
    exclusiveContent {
        forRepository {
            ivy {
                url = uri("https://github.com/wickidcow/SF_JustEnoughGuide/releases/download")
                patternLayout { artifact("v[revision]/[artifact][revision].jar") }
                metadataSources { artifact() }
            }
        }
        filter { includeModule("com.github.wickidcow.release", "SF_JustEnoughGuide") }
    }
}

dependencies {
    // Actual compiled core + IE2 sources and the already-reviewed shared runtime
    // libraries. Do not consume a released core or standalone Networks JAR.
    compileOnly(files(sharedMain.map { it.output }))
    compileOnly(files(sharedRuntime))
    compileOnly("io.papermc.paper:paper-api:${paperApiVersion.get()}")
    compileOnly("com.google.code.findbugs:jsr305:3.0.2") { isTransitive = false }
    compileOnly("org.jetbrains:annotations:26.1.0") { isTransitive = false }
    compileOnly("org.projectlombok:lombok:1.18.46") { isTransitive = false }
    annotationProcessor("org.projectlombok:lombok:1.18.46") { isTransitive = false }

    // The only new eventual runtime library. Disable its old Dough/annotation
    // transitives; shared bStats 3.2.1 and MPDT 2.4.0 already come from the root.
    add(originalApis.name, "dev.sefiraat:SefiLib:0.2.6") { isTransitive = false }

    // Optional provider APIs never enter root configurations or output archives.
    add(originalApis.name, "com.github.SlimefunGuguProject:InfinityExpansion:3c5db3650a") { isTransitive = false }
    add(originalApis.name, "com.github.Sefiraat:Netheopoiesis:8d1af6c570") { isTransitive = false }
    // Match the IE2 shared API; all Networks-used 1.2.7 signatures exist in 1.3.0.
    add(originalApis.name, "com.github.schntgaispock:SlimeHUD:1.3.0") { isTransitive = false }
    add(originalApis.name, "com.bgsoftware:WildChestsAPI:2026.2") { isTransitive = false }
    add(originalApis.name, "com.bgsoftware:WildStackerAPI:2026.2") { isTransitive = false }
    add(originalApis.name, "maven.modrinth:Bt25s2nb:d0YeeOKd") { isTransitive = false }
    // Kept in this child: core still compiles against its own 2.1.225 API.
    add(originalApis.name, "com.gmail.nossr50.mcMMO:mcMMO:2.3.000") { isTransitive = false }
    add(originalApis.name, "com.github.balugaq:FluffyMachines:43d7444e4c") { isTransitive = false }
    add(originalApis.name, "com.github.TimetownDev:GuguSlimefunLib:45627c6f8e") { isTransitive = false }
    add(originalApis.name, "com.github.wickidcow.release:SF_JustEnoughGuide:2.1.67") { isTransitive = false }
}

/** Derived javac-only views of real checksum-pinned APIs, never runtime inputs. */
abstract class PrepareNetworksCompileApis : DefaultTask() {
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
        val excludedClassPrefixes = review["exclude_class_prefixes"] as List<*>
        check(excludedClassPrefixes == listOf("org/jetbrains/annotations/"))
        val jars = originalJars.files.sortedBy { it.name }
        check(jars.map { it.name }.toSet() == expected.keys) { "Compile API inventory differs from reviewed inputs" }
        jars.forEach { jar ->
            val item = expected[jar.name] as Map<*, *>
            check(digest(jar) == item["sha256"]) { "Compile API bytes changed: ${jar.name}" }
        }
        val directory = outputDirectory.get().asFile
        directory.mkdirs()
        directory.listFiles()?.forEach { check(it.delete()) { "Cannot clear stale compile API output: $it" } }
        val receipts = jars.map { jar ->
            val names = mutableSetOf<String>()
            val mappedTypes = sortedSetOf<String>()
            val removedSignatures = mutableListOf<String>()
            val removedAnnotations = mutableListOf<String>()
            val derived = File(directory, jar.name)
            val remapper = object : Remapper(Opcodes.ASM9) {
                override fun map(internalName: String): String {
                    if (!internalName.startsWith("io/github/thebusybiscuit/slimefun4/libraries/")) return internalName
                    val entry = mappings.entries.singleOrNull {
                        internalName == it.key || internalName.startsWith(it.key.toString() + "/")
                    }
                    check(entry != null) { "Unreviewed released-core API namespace: $internalName in ${jar.name}" }
                    mappedTypes.add(internalName)
                    return entry.value.toString() + internalName.removePrefix(entry.key.toString())
                }
            }
            ZipFile(jar).use { zip ->
                ZipOutputStream(derived.outputStream().buffered()).use { output ->
                    zip.entries().asSequence().filterNot { it.isDirectory }.sortedBy { it.name }.forEach { entry ->
                        check(names.add(entry.name)) { "Duplicate input API ZIP entry: ${jar.name}:${entry.name}" }
                        // Derived bytes are no longer the signed original artifact. Keep all
                        // original license resources; remove only invalid signatures/indexes.
                        if (entry.name.matches(Regex("META-INF/[^/]+\\.(SF|RSA|DSA|EC)")) || entry.name == "META-INF/INDEX.LIST") {
                            removedSignatures.add(entry.name)
                        } else if (entry.name.endsWith(".class") && excludedClassPrefixes.any { entry.name.startsWith(it.toString()) }) {
                            // Optional fat JARs embed older annotations. Javac gets one
                            // explicit TYPE_USE-capable annotations 26.1.0 dependency.
                            removedAnnotations.add(entry.name)
                        } else {
                            val data = zip.getInputStream(entry).use { it.readBytes() }
                            val bytes = if (entry.name.endsWith(".class")) {
                                val writer = ClassWriter(0)
                                val reader = ClassReader(data)
                                check(!reader.className.startsWith("io/github/thebusybiscuit/slimefun4/libraries/")) {
                                    "Optional API embeds released-core library implementation: ${jar.name}:${entry.name}"
                                }
                                reader.accept(ClassRemapper(writer, remapper), 0)
                                writer.toByteArray()
                            } else data
                            output.putNextEntry(ZipEntry(entry.name).apply { time = 0L })
                            output.write(bytes)
                            output.closeEntry()
                        }
                    }
                }
            }
            mapOf("file" to jar.name, "original_sha256" to digest(jar), "derived_sha256" to digest(derived),
                "mapped_types" to mappedTypes, "removed_signatures" to removedSignatures,
                "removed_annotation_classes" to removedAnnotations,
                "usage" to "child javac only; never runtime or distribution")
        }
        File(directory, "api-receipt.json").writeText(JsonOutput.prettyPrint(JsonOutput.toJson(receipts)) + "\n")
    }
}

val prepareApis = tasks.register<PrepareNetworksCompileApis>("prepareNetworksCompileApis") {
    originalJars.from(originalApis)
    inputReceipt.set(layout.projectDirectory.file("provenance/licenses/compile-api-inputs.json"))
    outputDirectory.set(layout.buildDirectory.dir("compile-api"))
}
val derivedApis = files(prepareApis.flatMap { it.outputDirectory }).asFileTree.matching { include("*.jar") }
dependencies { compileOnly(derivedApis) }

val stagedInputs = fileTree(layout.projectDirectory) {
    exclude("build/**", ".gradle/**", "source-receipt.json")
}
val verifySources = tasks.register<Exec>("verifyNetworksStagedSources") {
    inputs.files(stagedInputs)
    inputs.file(layout.projectDirectory.file("source-receipt.json"))
    workingDir(layout.projectDirectory)
    commandLine("python3", "verify-staged-source.py", ".", "--invalidate-receipt")
}

tasks.compileJava {
    // SourceSetOutput keeps producer task dependencies. Explicit ordering also
    // prevents a fresh probe from relying on stale shared Java/Kotlin classes.
    dependsOn(rootProject.tasks.named("compileJava"), rootProject.tasks.named("compileKotlin"), prepareApis, verifySources)
    options.release.set(25)
    options.encoding = "UTF-8"
    options.compilerArgs.addAll(listOf("-Xlint:deprecation", "-Xlint:removal"))
}

tasks.withType<AbstractArchiveTask>().configureEach { enabled = false }

abstract class VerifyNetworksCompileClasspath : DefaultTask() {
    @get:InputFiles
    @get:PathSensitive(PathSensitivity.NAME_ONLY)
    abstract val compileInputs: ConfigurableFileCollection

    @TaskAction
    fun verify() {
        val jars = compileInputs.files.filter { it.extension == "jar" }
        val ownedClasses = mutableMapOf<String, String>()
        val sharedPrefixes = listOf("io/github/bakedlibs/dough/", "dev/sefiraat/sefilib/",
            "com/jeff_media/morepersistentdatatypes/", "org/jetbrains/annotations/")
        jars.forEach { jar ->
            ZipFile(jar).use { zip ->
                check(zip.getEntry("io/github/thebusybiscuit/slimefun4/implementation/Slimefun.class") == null) {
                    "External core classes on Networks compile classpath: ${jar.name}"
                }
                check(zip.getEntry("io/github/sefiraat/networks/Networks.class") == null) {
                    "Standalone Networks artifact on source compile classpath: ${jar.name}"
                }
                zip.entries().asSequence().filter { it.name.endsWith(".class") }.forEach { entry ->
                    if (sharedPrefixes.any { entry.name.startsWith(it) }) {
                        val previous = ownedClasses.putIfAbsent(entry.name, jar.name)
                        check(previous == null) {
                            "Duplicate shared class ${entry.name}: $previous and ${jar.name}"
                        }
                    }
                }
            }
        }
    }
}
val verifyClasspath = tasks.register<VerifyNetworksCompileClasspath>("verifyNetworksCompileClasspath") {
    dependsOn(prepareApis)
    compileInputs.from(configurations.compileClasspath)
}
tasks.compileJava { dependsOn(verifyClasspath) }

abstract class WriteNetworksCompileReceipt : DefaultTask() {
    @get:InputFiles
    @get:PathSensitive(PathSensitivity.NAME_ONLY)
    abstract val compileInputs: ConfigurableFileCollection
    @get:InputFile
    @get:PathSensitive(PathSensitivity.NONE)
    abstract val sourceReceipt: RegularFileProperty
    @get:InputFiles
    @get:PathSensitive(PathSensitivity.RELATIVE)
    abstract val stagedSourceFiles: ConfigurableFileCollection
    @get:InputFile
    @get:PathSensitive(PathSensitivity.NONE)
    abstract val apiReceipt: RegularFileProperty
    @get:InputFile
    @get:PathSensitive(PathSensitivity.NONE)
    abstract val compiledEntrypoint: RegularFileProperty
    @get:OutputFile
    abstract val outputFile: RegularFileProperty

    private fun digest(file: File) = MessageDigest.getInstance("SHA-256").digest(file.readBytes())
        .joinToString("") { "%02x".format(it) }

    @TaskAction
    fun writeReceipt() {
        val compiled = compiledEntrypoint.get().asFile
        check(compiled.isFile) { "Networks source entrypoint was not compiled" }
        val source = JsonSlurper().parse(sourceReceipt.get().asFile) as Map<*, *>
        check(source["commit"] == "9757e25a9e7f63588c7d94813dd02323bf3054d9")
        val receipt = mapOf(
            "schema" to 1,
            "module" to "networksexp",
            "source_pin" to "9757e25a9e7f63588c7d94813dd02323bf3054d9",
            "compile_status" to "passed",
            "runtime_registered" to false,
            "artifact_built" to false,
            "java_release" to 25,
            "source_receipt_sha256" to digest(sourceReceipt.get().asFile),
            "compile_api_receipt_sha256" to digest(apiReceipt.get().asFile),
            "compile_api_views" to JsonSlurper().parse(apiReceipt.get().asFile),
            "entrypoint_sha256" to digest(compiled),
            "compile_jars" to compileInputs.files
                .filter { it.extension == "jar" }.sortedBy { it.name }
                .map { mapOf("file" to it.name, "sha256" to digest(it)) }
        )
        outputFile.get().asFile.apply {
            parentFile.mkdirs()
            writeText(JsonOutput.prettyPrint(JsonOutput.toJson(receipt)) + "\n")
        }
    }
}
tasks.register<WriteNetworksCompileReceipt>("writeNetworksCompileReceipt") {
    dependsOn(tasks.compileJava)
    compileInputs.from(configurations.compileClasspath)
    sourceReceipt.set(layout.projectDirectory.file("source-receipt.json"))
    stagedSourceFiles.from(stagedInputs)
    apiReceipt.set(prepareApis.flatMap { it.outputDirectory.file("api-receipt.json") })
    compiledEntrypoint.set(layout.buildDirectory.file("classes/java/main/io/github/sefiraat/networks/Networks.class"))
    outputFile.set(layout.buildDirectory.file("reports/networksexp/compile-receipt.json"))
}
