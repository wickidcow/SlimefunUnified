package net.guizhanss.fastmachines.unified

// SlimefunUnified module ownership. This scope never owns the shared plugin.
internal class FastMachinesLifecycle(private val requireOwner: () -> Unit) : AutoCloseable {
    enum class State { NEW, STARTING, RUNNING, CLOSED }

    @Volatile var state = State.NEW
        private set
    private val resources = mutableListOf<OwnedResource>()
    private var closing = false

    private inner class OwnedResource(private val resource: AutoCloseable) : AutoCloseable {
        private var released = false
        private var closing = false
        override fun close() {
            requireOwner()
            if (released || closing) return
            closing = true
            try {
                resource.close()
                // Failed cleanup stays owned, so the next close can retry it.
                released = true
                resources.remove(this)
            } finally {
                closing = false
            }
        }
    }

    fun own(resource: AutoCloseable): AutoCloseable {
        requireOwner()
        check(state != State.CLOSED) { "FastMachines is closed" }
        return OwnedResource(resource).also { resources.add(it) }
    }

    fun requireOpen() {
        requireOwner()
        check(state == State.STARTING || state == State.RUNNING) { "FastMachines is not active" }
    }

    fun runIfOpen(work: Runnable) {
        requireOwner()
        if (state == State.STARTING || state == State.RUNNING) work.run()
    }

    fun start(initialize: () -> Unit) {
        requireOwner()
        check(state == State.NEW) { "FastMachines lifecycle cannot be restarted" }
        state = State.STARTING
        try {
            initialize()
            check(state == State.STARTING) { "FastMachines closed during startup" }
            state = State.RUNNING
        } catch (failure: Throwable) {
            try { close() } catch (cleanup: Throwable) {
                if (cleanup !== failure) failure.addSuppressed(cleanup)
            }
            throw failure
        }
    }

    override fun close() {
        requireOwner()
        // Callbacks stop immediately, even when an owner needs another cleanup attempt.
        state = State.CLOSED
        if (closing) return
        closing = true
        var failure: Throwable? = null
        try {
            // Successful owners remove themselves. Keep only failed owners for retry.
            for (resource in resources.toList().asReversed()) {
                try { resource.close() } catch (error: Throwable) {
                    if (failure == null) failure = error else if (failure !== error) failure.addSuppressed(error)
                }
            }
        } finally {
            closing = false
        }
        failure?.let { throw it }
    }
}
