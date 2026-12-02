import org.gradle.api.tasks.SourceSetContainer
import org.gradle.api.tasks.compile.JavaCompile
import org.gradle.jvm.toolchain.JavaLanguageVersion
import org.gradle.jvm.toolchain.JavaToolchainService

// Isolated real-JVM tests. Never inherit the upstream MockBukkit/older Paper test graph.
val schedulerMain = extensions.getByType<SourceSetContainer>().named("main")
val schedulerToolchains = extensions.getByType<JavaToolchainService>()
val schedulerInputs = layout.projectDirectory.dir("unified/scheduling")
val schedulerReports = layout.buildDirectory.dir("reports/unified-scheduler")
val schedulerTestsClasses = layout.buildDirectory.dir("classes/unified-scheduler-tests")
val schedulerOriginalClasses = layout.buildDirectory.dir("classes/unified-scheduler-original-control")
val schedulerSourceReceipt = layout.projectDirectory.file("src/main/resources/unified/scheduler-cancellation-source.json")

val verifySchedulerSource = tasks.register<Exec>("verifyUnifiedSchedulerSource") {
    inputs.dir(schedulerInputs)
    inputs.file(schedulerSourceReceipt)
    inputs.file(layout.projectDirectory.file("src/main/java/io/github/thebusybiscuit/slimefun4/implementation/scheduling/PaperScheduler.java"))
    workingDir(layout.projectDirectory)
    commandLine("python3", schedulerInputs.file("verify-source.py").asFile, ".", "--invalidate-receipt")
}
tasks.named("compileJava") { dependsOn(verifySchedulerSource) }
tasks.named("compileKotlin") { dependsOn(verifySchedulerSource) }

val compileSchedulerTests = tasks.register<JavaCompile>("compileUnifiedSchedulerTests") {
    dependsOn(tasks.named("compileJava"), tasks.named("compileKotlin"), verifySchedulerSource)
    source(schedulerInputs.dir("tests"))
    classpath = files(schedulerMain.map { it.output }, schedulerMain.map { it.compileClasspath })
    destinationDirectory.set(schedulerTestsClasses)
    javaCompiler.set(schedulerToolchains.compilerFor { languageVersion.set(JavaLanguageVersion.of(25)) })
    options.release.set(25)
    options.encoding = "UTF-8"
    options.compilerArgs.add("-proc:none")
}
val compileOriginalScheduler = tasks.register<JavaCompile>("compileOriginalSchedulerControl") {
    dependsOn(tasks.named("compileJava"), tasks.named("compileKotlin"), verifySchedulerSource)
    source(schedulerInputs.dir("original"))
    classpath = files(schedulerMain.map { it.output }, schedulerMain.map { it.compileClasspath })
    destinationDirectory.set(schedulerOriginalClasses)
    javaCompiler.set(schedulerToolchains.compilerFor { languageVersion.set(JavaLanguageVersion.of(25)) })
    options.release.set(25)
    options.encoding = "UTF-8"
    options.compilerArgs.add("-proc:none")
}

val originalSchedulerControl = tasks.register<JavaExec>("testOriginalSchedulerCancellationControl") {
    dependsOn(compileSchedulerTests, compileOriginalScheduler)
    classpath = files(schedulerOriginalClasses, schedulerTestsClasses,
        schedulerMain.map { it.output }, schedulerMain.map { it.compileClasspath })
    mainClass.set("com.wickidcow.slimefununified.scheduling.SchedulerCancellationSelfTest")
    javaLauncher.set(schedulerToolchains.launcherFor { languageVersion.set(JavaLanguageVersion.of(25)) })
    args(schedulerReports.get().file("original-control-tests.json").asFile,
        schedulerSourceReceipt.asFile, "original-control", layout.projectDirectory.asFile)
    inputs.file(schedulerSourceReceipt)
    outputs.file(schedulerReports.map { it.file("original-control-tests.json") })
    outputs.upToDateWhen { false }
    timeout.set(java.time.Duration.ofSeconds(90))
    maxHeapSize = "256m"
    jvmArgs("-XX:-UsePerfData")
}
val schedulerCancellationTest = tasks.register<JavaExec>("testUnifiedSchedulerCancellation") {
    dependsOn(compileSchedulerTests, originalSchedulerControl)
    classpath = files(schedulerTestsClasses, schedulerMain.map { it.output }, schedulerMain.map { it.compileClasspath })
    mainClass.set("com.wickidcow.slimefununified.scheduling.SchedulerCancellationSelfTest")
    javaLauncher.set(schedulerToolchains.launcherFor { languageVersion.set(JavaLanguageVersion.of(25)) })
    args(schedulerReports.get().file("cancellation-tests.json").asFile,
        schedulerSourceReceipt.asFile, "patched", layout.projectDirectory.asFile)
    inputs.file(schedulerSourceReceipt)
    inputs.file(schedulerReports.map { it.file("original-control-tests.json") })
    outputs.file(schedulerReports.map { it.file("cancellation-tests.json") })
    outputs.upToDateWhen { false }
    timeout.set(java.time.Duration.ofSeconds(90))
    maxHeapSize = "256m"
    jvmArgs("-XX:-UsePerfData")
}
// Every actual combined artifact must pass the current patched production class tests.
tasks.named("shadowJar") { dependsOn(schedulerCancellationTest) }
