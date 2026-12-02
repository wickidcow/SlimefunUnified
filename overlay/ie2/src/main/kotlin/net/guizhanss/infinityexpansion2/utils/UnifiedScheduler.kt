package net.guizhanss.infinityexpansion2.utils

import io.github.thebusybiscuit.slimefun4.implementation.scheduling.PaperScheduler
import org.bukkit.plugin.Plugin

/** One independent set of task handles; closing IE2 never cancels other host tasks.
 * Location/entity ownership still has to be specified by individual gameplay callers.
 */
class UnifiedScheduler(host: Plugin) : AutoCloseable {
    private val delegate = PaperScheduler(host)
    @Volatile private var closed = false

    private fun guarded(task: Runnable) = Runnable { if (!closed) task.run() }
    fun run(task: Runnable) = delegate.run(guarded(task))
    fun run(delayTicks: Long, task: Runnable) = delegate.runLater(guarded(task), delayTicks)
    fun runLater(task: Runnable, delayTicks: Long) = delegate.runLater(guarded(task), delayTicks)
    fun runAsync(task: Runnable) = delegate.runAsync(guarded(task))
    fun repeat(task: Runnable, delayTicks: Long, periodTicks: Long) =
        delegate.runAtFixedRate(guarded(task), delayTicks, periodTicks)

    override fun close() {
        closed = true
        delegate.quiesce()
        delegate.cancelAll()
    }
}
