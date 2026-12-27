package com.kevinmok.bssh.terminal

import com.kevinmok.bssh.daemon.ServerEvent
import com.termux.terminal.TerminalSession
import java.util.concurrent.Executor
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

/** A controller that touches neither a socket nor a view. */
private class SilentOps : TerminalOps {
    override fun newSession(rows: Int, cols: Int): String = "s1"
    override fun attach(
        session: String,
        client: String,
        since: Long,
        onEvent: (ServerEvent) -> Unit,
        onEnd: (Throwable?) -> Unit,
    ) = Unit
    override fun sendInput(session: String, client: String, seq: Long, bytes: ByteArray): Long = seq
    override fun resize(session: String, rows: Int, cols: Int) = Unit
    override fun close() = Unit
}

class TabWorkspaceTest {

    private val directExecutor = Executor { command -> command.run() }

    private fun controller(): TerminalController =
        TerminalController(SilentOps(), object : Screen {
            override fun redraw(session: TerminalSession) = Unit
        }, inputExecutor = directExecutor)

    private fun workspace(vararg ids: String): TabWorkspace {
        val workspace = TabWorkspace()
        for (id in ids) {
            workspace.add(id, "fish", controller())
        }
        return workspace
    }

    @Test
    fun addingATabSelectsIt() {
        val workspace = TabWorkspace()

        workspace.add("s1", "fish", controller())
        workspace.add("s2", "bash", controller())

        assertEquals(2, workspace.size)
        assertEquals(1, workspace.active)
        assertEquals("s2", workspace.activeTab()!!.sessionId)
        assertEquals(listOf("s1", "s2"), workspace.tabs().map { it.sessionId })
    }

    @Test
    fun selectingIgnoresOutOfRangeIndexes() {
        val workspace = workspace("s1", "s2")

        assertTrue(workspace.select(0))
        assertEquals(0, workspace.active)
        assertFalse(workspace.select(0))
        assertFalse(workspace.select(2))
        assertFalse(workspace.select(-1))
        assertEquals(0, workspace.active)
    }

    @Test
    fun removingTheActiveTabSelectsItsNeighbour() {
        val workspace = workspace("s1", "s2", "s3")

        val removed = workspace.remove(1)

        assertEquals("s2", removed!!.sessionId)
        assertEquals(2, workspace.size)
        assertEquals(1, workspace.active)
        assertEquals("s3", workspace.activeTab()!!.sessionId)
    }

    @Test
    fun removingTheLastTabSelectsThePreviousOne() {
        val workspace = workspace("s1", "s2")

        workspace.remove(1)

        assertEquals(0, workspace.active)
        assertEquals("s1", workspace.activeTab()!!.sessionId)
    }

    @Test
    fun removingABeforeTheActiveTabShiftsTheActiveIndex() {
        val workspace = workspace("s1", "s2", "s3")
        workspace.select(2)

        workspace.remove(0)

        assertEquals(2, workspace.size)
        assertEquals(1, workspace.active)
        assertEquals("s3", workspace.activeTab()!!.sessionId)
    }

    @Test
    fun removingAfterTheActiveTabKeepsTheActiveTab() {
        val workspace = workspace("s1", "s2", "s3")
        workspace.select(0)

        workspace.remove(2)

        assertEquals(0, workspace.active)
        assertEquals("s1", workspace.activeTab()!!.sessionId)
    }

    @Test
    fun removingEveryTabLeavesNothingSelected() {
        val workspace = workspace("s1")

        workspace.remove(0)

        assertEquals(0, workspace.size)
        assertEquals(-1, workspace.active)
        assertNull(workspace.activeTab())
    }

    @Test
    fun endingASessionMarksItsTabWithoutChangingSelection() {
        val workspace = workspace("s1", "s2")
        workspace.select(0)

        assertTrue(workspace.markEnded("s2"))
        assertFalse(workspace.tab(0).ended)
        assertTrue(workspace.tab(1).ended)
        assertEquals(0, workspace.active)
        assertFalse(workspace.markEnded("missing"))
    }
}
