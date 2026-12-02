package net.guizhanss.fastmachines.unified

import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertFailsWith
import kotlin.test.assertSame
import kotlin.test.assertTrue

class FastMachinesLifecycleTest {
    @Test fun `startup failure closes only owned resources and keeps original failure`() {
        val released = mutableListOf<String>()
        val scope = FastMachinesLifecycle {}
        val unrelated = AutoCloseable { released.add("other module") }
        val failure = IllegalArgumentException("registration failed")
        val thrown = assertFailsWith<IllegalArgumentException> {
            scope.start {
                scope.own(AutoCloseable { released.add("timer") })
                scope.own(AutoCloseable { released.add("listener") })
                throw failure
            }
        }
        assertSame(failure, thrown)
        assertEquals(listOf("listener", "timer"), released)
        assertEquals(FastMachinesLifecycle.State.CLOSED, scope.state)
        unrelated.close()
        assertEquals("other module", released.last())
    }

    @Test fun `cleanup continues after failure and preserves startup exception`() {
        val released = mutableListOf<String>()
        val scope = FastMachinesLifecycle {}
        val startup = IllegalArgumentException("startup")
        val cleanup = IllegalStateException("listener unregister")
        var cleanupAttempts = 0
        val thrown = assertFailsWith<IllegalArgumentException> {
            scope.start {
                scope.own(AutoCloseable { released.add("timer") })
                scope.own(AutoCloseable { if (++cleanupAttempts == 1) throw cleanup })
                throw startup
            }
        }
        assertSame(startup, thrown)
        assertEquals(listOf(cleanup), thrown.suppressed.toList())
        assertEquals(listOf("timer"), released)
        scope.close()
        scope.close()
        assertEquals(2, cleanupAttempts)
        assertEquals(listOf("timer"), released)
        assertEquals(listOf(cleanup), thrown.suppressed.toList())
    }

    @Test fun `failed cleanup stays owned while callbacks close and successful owners are not retried`() {
        val scope = FastMachinesLifecycle {}
        var successfulCloses = 0
        var failedCloses = 0
        val failure = IllegalStateException("temporary cleanup failure")
        scope.start {
            scope.own(AutoCloseable { successfulCloses++ })
            scope.own(AutoCloseable { if (++failedCloses == 1) throw failure })
        }
        assertSame(failure, assertFailsWith<IllegalStateException> { scope.close() })
        assertEquals(FastMachinesLifecycle.State.CLOSED, scope.state)
        scope.runIfOpen { error("closed callbacks must not execute") }
        assertFailsWith<IllegalStateException> { scope.own(AutoCloseable {}) }
        assertEquals(1, successfulCloses)
        assertEquals(1, failedCloses)
        scope.close()
        scope.close()
        assertEquals(1, successfulCloses)
        assertEquals(2, failedCloses)
    }

    @Test fun `failed provider detach remains owned until retry succeeds`() {
        val scope = FastMachinesLifecycle {}
        var attempts = 0
        lateinit var listener: AutoCloseable
        scope.start { listener = scope.own(AutoCloseable { if (++attempts == 1) error("detach failed") }) }
        assertFailsWith<IllegalStateException> { listener.close() }
        assertEquals(FastMachinesLifecycle.State.RUNNING, scope.state)
        scope.close()
        listener.close()
        scope.close()
        assertEquals(2, attempts)
    }

    @Test fun `reentrant cleanup closes every owner exactly once`() {
        val scope = FastMachinesLifecycle {}
        val released = mutableListOf<String>()
        scope.start {
            scope.own(AutoCloseable { released.add("timer") })
            scope.own(AutoCloseable { released.add("listener"); scope.close() })
        }
        scope.close()
        scope.close()
        assertEquals(listOf("listener", "timer"), released)
    }

    @Test fun `detaching a provider releases its listener exactly once`() {
        var released = 0
        val scope = FastMachinesLifecycle {}
        lateinit var listener: AutoCloseable
        scope.start { listener = scope.own(AutoCloseable { released++ }) }
        listener.close()
        listener.close()
        scope.close()
        assertEquals(1, released)
    }

    @Test fun `closed scope rejects registration restart and queued callbacks`() {
        val scope = FastMachinesLifecycle {}
        var callbacks = 0
        scope.start {}
        scope.runIfOpen { callbacks++ }
        scope.close()
        scope.runIfOpen { callbacks++ }
        assertEquals(1, callbacks)
        assertFailsWith<IllegalStateException> { scope.requireOpen() }
        assertFailsWith<IllegalStateException> { scope.own(AutoCloseable {}) }
        assertFailsWith<IllegalStateException> { scope.start {} }
    }

    @Test fun `lifecycle changes require the owning server thread`() {
        var owner = true
        val scope = FastMachinesLifecycle { check(owner) { "wrong owner" } }
        scope.start {}
        owner = false
        assertFailsWith<IllegalStateException> { scope.own(AutoCloseable {}) }
        assertFailsWith<IllegalStateException> { scope.runIfOpen { error("must not execute") } }
        assertFailsWith<IllegalStateException> { scope.close() }
        assertEquals(FastMachinesLifecycle.State.RUNNING, scope.state)
        owner = true
        scope.close()
        assertTrue(scope.state == FastMachinesLifecycle.State.CLOSED)
    }

    @Test fun `reentrant close during startup cannot publish a running module`() {
        var released = 0
        val scope = FastMachinesLifecycle {}
        assertFailsWith<IllegalStateException> {
            scope.start {
                scope.own(AutoCloseable { released++ })
                scope.close()
            }
        }
        assertEquals(1, released)
        assertEquals(FastMachinesLifecycle.State.CLOSED, scope.state)
    }
}
