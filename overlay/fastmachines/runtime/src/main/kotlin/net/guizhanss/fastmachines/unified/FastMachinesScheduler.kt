package net.guizhanss.fastmachines.unified

import io.github.thebusybiscuit.slimefun4.implementation.scheduling.PaperScheduler
import org.bukkit.plugin.Plugin

/** Independent task handles. Inventory callers still require native region-safety validation. */
internal class FastMachinesScheduler(host: Plugin, private val lifecycle: FastMachinesLifecycle) {
    private val delegate = PaperScheduler(host)

    init {
        lifecycle.own(AutoCloseable {
            delegate.quiesce()
            delegate.cancelAll()
        })
    }

    fun run(work: Runnable) = lifecycle.requireOpen().let {
        delegate.run { lifecycle.runIfOpen(work) }
    }

    fun repeat(work: Runnable, delayTicks: Long, periodTicks: Long) = lifecycle.requireOpen().let {
        delegate.runAtFixedRate({ lifecycle.runIfOpen(work) }, delayTicks, periodTicks)
    }
}
