import org.gradle.jvm.tasks.Jar
import java.security.MessageDigest
import org.gradle.api.tasks.SourceSetContainer

// No child configuration is a runtime input. Optional provider views stay javac-only.
dependencies {
    add("runtimeOnly", "dev.sefiraat:SefiLib:0.2.6") { isTransitive = false }
}

abstract class VerifyNetworksRuntimeLibrary : DefaultTask() {
    @get:InputFiles
    @get:PathSensitive(PathSensitivity.NAME_ONLY)
    abstract val libraries: ConfigurableFileCollection

    @TaskAction
    fun verify() {
        val sefi = libraries.files.filter { it.name == "SefiLib-0.2.6.jar" }
        check(sefi.size == 1) { "Expected exactly one original SefiLib runtime JAR" }
        val sha = MessageDigest.getInstance("SHA-256").digest(sefi.single().readBytes())
            .joinToString("") { "%02x".format(it) }
        check(sha == "2f3c4d7c530504321462ccc4c710040b8db22a4564ed9c164248484fdee426c3") {
            "SefiLib runtime bytes differ from the source/license review"
        }
    }
}
val verifyNetworksLibrary = tasks.register<VerifyNetworksRuntimeLibrary>("verifyNetworksRuntimeLibrary") {
    libraries.from(configurations.named("runtimeClasspath"))
}
evaluationDependsOn(":unifiedNetworksCompile")
val networks = project(":unifiedNetworksCompile")
val networksMain = networks.extensions.getByType<SourceSetContainer>().named("main")
tasks.named<Jar>("shadowJar") {
    dependsOn(verifyNetworksLibrary, networks.tasks.named("classes"), networks.tasks.named("writeNetworksCompileReceipt"))
    from(networksMain.map { it.output })
    from(networks.layout.projectDirectory.file("source-receipt.json")) {
        into("unified/addons/networksexp")
    }
    from(networks.layout.buildDirectory.file("reports/networksexp/compile-receipt.json")) {
        into("unified/addons/networksexp")
    }
}
