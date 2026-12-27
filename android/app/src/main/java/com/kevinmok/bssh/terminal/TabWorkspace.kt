package com.kevinmok.bssh.terminal

/**
 * The ordered daemon sessions shown as horizontal tabs, plus the selected
 * index. Pure state, so tmux-style selection and close rules stay testable
 * without Android: a new tab becomes active, closing the active tab selects
 * the next one (or the previous when it was last), and closing a tab before
 * the active one keeps the same session selected.
 */
class TabWorkspace {

    /** One daemon session and the controller that renders it. */
    class Tab(
        val sessionId: String,
        val title: String,
        val controller: TerminalController,
        val ended: Boolean = false,
    )

    private val items = ArrayList<Tab>()

    /** The active index, or -1 when no tab is open. */
    var active: Int = -1
        private set

    val size: Int get() = items.size

    fun tab(index: Int): Tab = items[index]

    fun tabs(): List<Tab> = items.toList()

    fun activeTab(): Tab? = items.getOrNull(active)

    /** Append a tab and select it, the way tmux switches to a new window. */
    fun add(sessionId: String, title: String, controller: TerminalController): Int {
        items.add(Tab(sessionId, title, controller))
        active = items.lastIndex
        return active
    }

    /** Select [index]; out-of-range indexes are ignored. True when it moved. */
    fun select(index: Int): Boolean {
        if (index !in items.indices || index == active) return false
        active = index
        return true
    }

    /**
     * Remove [index] and choose the next tab, or the previous one when it was
     * last. Returns the removed tab, or null when [index] is out of range.
     */
    fun remove(index: Int): Tab? {
        if (index !in items.indices) return null
        val removed = items.removeAt(index)
        active = when {
            items.isEmpty() -> -1
            index < active -> active - 1
            index == active -> minOf(index, items.lastIndex)
            else -> active
        }
        return removed
    }

    /** Mark a session's tab ended; true when a live tab was found. */
    fun markEnded(sessionId: String): Boolean {
        val index = items.indexOfFirst { it.sessionId == sessionId && !it.ended }
        if (index == -1) return false
        val tab = items[index]
        items[index] = Tab(tab.sessionId, tab.title, tab.controller, ended = true)
        return true
    }
}
