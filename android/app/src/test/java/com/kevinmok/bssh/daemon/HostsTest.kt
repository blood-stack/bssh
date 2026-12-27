package com.kevinmok.bssh.daemon

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

class HostsTest {

    @Test
    fun loopbackComesFirst() {
        assertEquals(listOf("127.0.0.1", "100.64.1.2"), candidateHosts("127.0.0.1", "100.64.1.2"))
    }

    @Test
    fun sameHostCollapsesToOneEntry() {
        assertEquals(listOf("127.0.0.1"), candidateHosts("127.0.0.1", " 127.0.0.1 "))
    }

    @Test
    fun blankTailnetKeepsOnlyLocalRoute() {
        assertEquals(listOf("127.0.0.1"), candidateHosts("127.0.0.1", ""))
    }

    @Test
    fun unusableTailnetPicksNothing() {
        assertNull(firstReachable(candidateHosts("127.0.0.1", ""), 2718, 10) { _, _, _ -> false })
    }

    @Test
    fun tailnetWinsWhenLoopbackIsDown() {
        val hosts = candidateHosts("127.0.0.1", "100.64.1.2")
        val chosen = firstReachable(hosts, 2718, 10) { host, _, _ -> host == "100.64.1.2" }
        assertEquals("100.64.1.2", chosen)
    }
}
