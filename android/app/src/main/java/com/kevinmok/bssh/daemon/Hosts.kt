package com.kevinmok.bssh.daemon

import java.io.IOException
import java.net.InetSocketAddress
import java.net.Socket

/**
 * Routes the app can use, in preference order: the loopback address first,
 * then the PC's tailnet address. A phone on Wi-Fi reaches the daemon through
 * `adb reverse` on loopback; the same app on mobile data reaches it on the
 * tailnet. Both may name the same host, which collapses to one entry.
 */
fun candidateHosts(local: String, tailnet: String?): List<String> {
    val hosts = ArrayList<String>(2)
    val first = local.trim()
    if (first.isNotEmpty()) hosts.add(first)
    val second = tailnet?.trim().orEmpty()
    if (second.isNotEmpty() && second != first) hosts.add(second)
    return hosts
}

/** True when [host]:[port] accepts a TCP connection within [timeoutMs]. */
fun portOpen(host: String, port: Int, timeoutMs: Int): Boolean {
    return try {
        Socket().use { socket ->
            socket.connect(InetSocketAddress(host, port), timeoutMs)
            true
        }
    } catch (_: IOException) {
        false
    }
}

/**
 * The first candidate whose port answers, or null when none does. [probe] is
 * injectable so the order and fallback are testable without sockets.
 */
fun firstReachable(
    hosts: List<String>,
    port: Int,
    timeoutMs: Int = 1_500,
    probe: (String, Int, Int) -> Boolean = ::portOpen,
): String? = hosts.firstOrNull { probe(it, port, timeoutMs) }
