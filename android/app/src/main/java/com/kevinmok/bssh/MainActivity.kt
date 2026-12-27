package com.kevinmok.bssh

import android.app.Activity
import android.app.Dialog
import android.graphics.Color
import android.graphics.Typeface
import android.graphics.drawable.ColorDrawable
import android.graphics.drawable.GradientDrawable
import android.os.Bundle
import android.util.Log
import android.util.TypedValue
import android.view.Gravity
import android.view.KeyEvent
import android.view.MotionEvent
import android.view.View
import android.view.ViewGroup
import android.view.WindowManager
import android.view.inputmethod.InputMethodManager
import android.widget.FrameLayout
import android.widget.HorizontalScrollView
import android.widget.LinearLayout
import android.widget.TextView
import com.kevinmok.bssh.daemon.DaemonClient
import com.kevinmok.bssh.daemon.DaemonException
import com.kevinmok.bssh.daemon.candidateHosts
import com.kevinmok.bssh.daemon.firstReachable
import com.kevinmok.bssh.terminal.Screen
import com.kevinmok.bssh.terminal.TabWorkspace
import com.kevinmok.bssh.terminal.TerminalController
import com.termux.terminal.TerminalSession
import com.termux.view.TerminalView
import com.termux.view.TerminalViewClient
import java.io.File
import java.io.IOException
import java.util.concurrent.Executors

/** GitHub dark canvas, the app's base colour. */
internal val BACKGROUND_COLOR: Int = 0xFF0D1117.toInt()

/** GitHub's raised surface for the tab bar and status line. */
private val SURFACE_COLOR: Int = 0xFF161B22.toInt()

/** The selected tab's slightly lighter surface. */
private val SELECTED_TAB_COLOR: Int = 0xFF21262D.toInt()

/** GitHub's border colour, used as the 1dp rule and inactive tab outline. */
private val BORDER_COLOR: Int = 0xFF30363D.toInt()

/** GitHub's primary text colour. */
private val FOREGROUND_COLOR: Int = 0xFFF0F6FC.toInt()

/** GitHub's muted text colour. */
private val MUTED_COLOR: Int = 0xFF8B949E.toInt()

/** The app's UI accent, used for the selected tab. */
private val ACCENT_COLOR: Int = 0xFF58A6FF.toInt()

/** A connected dot. */
private val LIVE_COLOR: Int = 0xFF3FB950.toInt()

/** The danger colour on the close action. */
private val DANGER_COLOR: Int = 0xFFF85149.toInt()

private const val LOG_TAG = "BSSH"

/** A paired device's token, exactly as `bssh pair` writes it. */
private val TOKEN_PATTERN: Regex = Regex("[0-9a-f]{64}")

/**
 * One live daemon session per horizontal tab, tmux-style: the tab bar along
 * the top lists every session, tapping a tab reattaches its [TerminalSession]
 * to the single [TerminalView], and "+" opens another daemon session. The
 * shells keep running on the PC while another tab is in front.
 */
class MainActivity : Activity() {

    private lateinit var workspace: TabWorkspace
    private lateinit var tabScroll: HorizontalScrollView
    private lateinit var tabRow: LinearLayout
    private lateinit var terminalView: TerminalView
    private lateinit var emptyView: TextView
    private lateinit var statusView: TextView
    private lateinit var addButton: TextView

    /** The session currently attached to the view; compared from attach threads. */
    @Volatile
    private var activeSession: TerminalSession? = null

    private val clients = HashMap<String, DaemonClient>()

    private val connectExecutor = Executors.newSingleThreadExecutor { runnable ->
        Thread(runnable, "bssh-connect").apply { isDaemon = true }
    }

    @Volatile
    private var connecting = false

    @Volatile
    private var destroyed = false

    /** "local" or "tailnet", fixed by the first reachable host. */
    @Volatile
    private var route: String = ""

    @Volatile
    private var host: String? = null

    /** Output arrived on an attach thread; repaint only when its tab is in front. */
    private val screen = object : Screen {
        override fun redraw(session: TerminalSession) {
            if (session === activeSession) {
                terminalView.post {
                    if (session === activeSession) terminalView.onScreenUpdated()
                }
            }
        }
    }

    /** Keys go to the view's default handling; only its hooks are supplied. */
    private val terminalClient = object : TerminalViewClient {
        override fun onScale(scale: Float): Float = scale

        override fun onSingleTapUp(e: MotionEvent) = Unit

        override fun shouldBackButtonBeMappedToEscape(): Boolean = false

        override fun shouldEnforceCharBasedInput(): Boolean = true

        override fun shouldUseCtrlSpaceWorkaround(): Boolean = false

        override fun isTerminalViewSelected(): Boolean = true

        override fun copyModeChanged(copyMode: Boolean) = Unit

        override fun onKeyDown(keyCode: Int, e: KeyEvent, session: TerminalSession): Boolean = false

        override fun onKeyUp(keyCode: Int, e: KeyEvent): Boolean = false

        override fun onLongPress(event: MotionEvent): Boolean = false

        override fun readControlKey(): Boolean = false

        override fun readAltKey(): Boolean = false

        override fun readShiftKey(): Boolean = false

        override fun readFnKey(): Boolean = false

        override fun onCodePoint(codePoint: Int, ctrlDown: Boolean, session: TerminalSession): Boolean = false

        override fun onEmulatorSet() = Unit

        override fun logError(tag: String, message: String) {
            Log.e(tag, message)
        }

        override fun logWarn(tag: String, message: String) {
            Log.w(tag, message)
        }

        override fun logInfo(tag: String, message: String) {
            Log.i(tag, message)
        }

        override fun logDebug(tag: String, message: String) {
            Log.d(tag, message)
        }

        override fun logVerbose(tag: String, message: String) {
            Log.v(tag, message)
        }

        override fun logStackTraceWithMessage(tag: String, message: String, e: Exception) {
            Log.e(tag, message, e)
        }

        override fun logStackTrace(tag: String, e: Exception) {
            Log.e(tag, "stack trace", e)
        }
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        window.setSoftInputMode(WindowManager.LayoutParams.SOFT_INPUT_ADJUST_RESIZE)
        workspace = TabWorkspace()

        val root = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            fitsSystemWindows = true
            setBackgroundColor(BACKGROUND_COLOR)
        }

        val tabBar = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = Gravity.CENTER_VERTICAL
            setBackgroundColor(SURFACE_COLOR)
            setPadding(dp(4), 0, dp(4), 0)
        }
        tabRow = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = Gravity.CENTER_VERTICAL
        }
        tabScroll = HorizontalScrollView(this).apply {
            isHorizontalScrollBarEnabled = false
            isFillViewport = false
            addView(tabRow)
        }
        tabBar.addView(
            tabScroll,
            LinearLayout.LayoutParams(0, dp(48), 1f),
        )
        addButton = text("+", 20f, FOREGROUND_COLOR, mono = true).apply {
            gravity = Gravity.CENTER
            contentDescription = getString(R.string.new_tab)
            setOnClickListener { startSession() }
            background = rounded(SELECTED_TAB_COLOR, dp(8), BORDER_COLOR)
        }
        tabBar.addView(
            addButton,
            LinearLayout.LayoutParams(dp(40), dp(34)).apply { marginEnd = dp(4) },
        )

        terminalView = TerminalView(this, null).apply {
            setBackgroundColor(BACKGROUND_COLOR)
            setTextSize((12 * resources.displayMetrics.density).toInt())
            setTerminalViewClient(terminalClient)
            isFocusable = true
            isFocusableInTouchMode = true
        }
        emptyView = text(getString(R.string.no_sessions), 13f, MUTED_COLOR, mono = true).apply {
            gravity = Gravity.CENTER
            visibility = View.GONE
        }
        val terminalArea = FrameLayout(this).apply {
            addView(terminalView, ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT)
            addView(emptyView, ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT)
        }

        statusView = text("Connecting...", 11f, MUTED_COLOR, mono = true).apply {
            maxLines = 1
            setPadding(dp(12), dp(5), dp(12), dp(5))
            setBackgroundColor(SURFACE_COLOR)
        }

        root.addView(tabBar, LinearLayout.LayoutParams.MATCH_PARENT, dp(48))
        root.addView(divider(), LinearLayout.LayoutParams.MATCH_PARENT, dp(1))
        root.addView(terminalArea, LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, 0, 1f).apply {
            topMargin = dp(6)
        })
        root.addView(divider(), LinearLayout.LayoutParams.MATCH_PARENT, dp(1))
        root.addView(statusView, LinearLayout.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT)
        setContentView(root)

        renderTabs()
        startSession()
    }

    override fun onDestroy() {
        destroyed = true
        dismissDialog()
        for (tab in workspace.tabs()) {
            runCatching { tab.controller.disconnect() }
        }
        for (client in clients.values) {
            runCatching { client.close() }
        }
        clients.clear()
        workspace = TabWorkspace()
        connectExecutor.shutdownNow()
        super.onDestroy()
    }

    /** Resolve the route once, then open another daemon session for a new tab. */
    private fun startSession() {
        if (connecting || destroyed) return
        connecting = true
        statusView.text = getString(R.string.starting_session)
        renderTabs()

        connectExecutor.execute {
            try {
                val target = resolveHost()
                val newClient = DaemonClient(target, BuildConfig.BSSH_PORT, deviceToken())
                lateinit var controller: TerminalController
                controller = TerminalController(newClient, screen, onEnd = { error ->
                    if (!destroyed) runOnUiThread { onSessionEnd(controller, error) }
                })
                val id = controller.connect()
                val program = runCatching {
                    newClient.list().firstOrNull { it.id == id }?.program?.substringAfterLast('/')
                }.getOrNull()
                runOnUiThread {
                    if (destroyed) {
                        runCatching { controller.disconnect() }
                        release(newClient, id)
                        return@runOnUiThread
                    }
                    host = target
                    route = if (target == BuildConfig.BSSH_HOST) "local" else "tailnet"
                    clients[id] = newClient
                    val title = program?.takeIf { it.isNotBlank() } ?: getString(R.string.default_tab_title)
                    workspace.add(id, title, controller)
                    applyActive(showKeyboard = true)
                    showKeyboard()
                }
            } catch (t: Throwable) {
                showConnectError(t)
            } finally {
                connecting = false
                runOnUiThread { if (!destroyed) renderTabs() }
            }
        }
    }

    private fun resolveHost(): String {
        host?.let { return it }
        val hosts = candidateHosts(BuildConfig.BSSH_HOST, BuildConfig.BSSH_TAILNET_HOST)
        return firstReachable(hosts, BuildConfig.BSSH_PORT) ?: hosts.firstOrNull() ?: BuildConfig.BSSH_HOST
    }

    /** Attach the active tab's terminal, or show the empty state when none is open. */
    private fun applyActive(showKeyboard: Boolean) {
        val tab = workspace.activeTab()
        if (tab == null) {
            activeSession = null
            terminalView.visibility = View.INVISIBLE
            emptyView.visibility = View.VISIBLE
            statusView.text = getString(R.string.no_sessions)
        } else {
            emptyView.visibility = View.GONE
            terminalView.visibility = View.VISIBLE
            activeSession = tab.controller.session
            activeSession?.let {
                terminalView.attachSession(it)
                terminalView.onScreenUpdated()
            }
            statusView.text = statusText(tab)
            terminalView.requestFocus()
            if (showKeyboard) showKeyboard()
        }
        renderTabs()
    }

    /** Select a tab and bring its terminal to the front, tmux-style. */
    private fun selectTab(index: Int) {
        if (!workspace.select(index)) return
        applyActive(showKeyboard = false)
    }

    /** Rebuild the horizontal tab strip from [workspace]. */
    private fun renderTabs() {
        tabRow.removeAllViews()
        var activeChip: View? = null
        for (index in 0 until workspace.size) {
            val chip = tabChip(index)
            tabRow.addView(chip, LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.WRAP_CONTENT,
                dp(32),
            ).apply { marginStart = dp(4) })
            if (index == workspace.active) activeChip = chip
        }
        if (workspace.size == 0) {
            tabRow.addView(text(getString(R.string.no_tabs), 12f, MUTED_COLOR, mono = true).apply {
                setPadding(dp(8), 0, dp(8), 0)
                gravity = Gravity.CENTER_VERTICAL
            }, LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.WRAP_CONTENT,
                dp(32),
            ))
        }
        // The "+" arrow dims while a session is starting, so one press can
        // never open two sessions.
        addButton.isEnabled = !connecting
        addButton.alpha = if (connecting) 0.4f else 1f
        activeChip?.let { chip ->
            tabScroll.post {
                if (chip.parent == tabRow) {
                    tabScroll.smoothScrollTo((chip.left - dp(8)).coerceAtLeast(0), 0)
                }
            }
        }
    }

    private fun tabChip(index: Int): View {
        val tab = workspace.tab(index)
        val active = index == workspace.active
        val chip = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = Gravity.CENTER_VERTICAL
            setPadding(dp(9), 0, if (active) dp(2) else dp(9), 0)
            background = if (active) {
                rounded(SELECTED_TAB_COLOR, dp(8), ACCENT_COLOR)
            } else {
                rounded(SURFACE_COLOR, dp(8), BORDER_COLOR)
            }
            contentDescription = getString(R.string.tab_description, index + 1, tab.title)
            setOnClickListener { selectTab(index) }
            setOnLongClickListener {
                confirmClose(index)
                true
            }
        }
        val dotColor = when {
            tab.ended -> MUTED_COLOR
            tab.controller.connected -> LIVE_COLOR
            else -> MUTED_COLOR
        }
        chip.addView(text("●", 9f, dotColor, mono = true).apply {
            setPadding(0, 0, dp(4), 0)
            gravity = Gravity.CENTER_VERTICAL
        })
        chip.addView(text("${index + 1}:${tab.title}", 12f, if (active) FOREGROUND_COLOR else MUTED_COLOR, mono = true).apply {
            maxLines = 1
            ellipsize = android.text.TextUtils.TruncateAt.END
            gravity = Gravity.CENTER_VERTICAL
        })
        if (active) {
            chip.addView(text("×", 15f, MUTED_COLOR, mono = true).apply {
                gravity = Gravity.CENTER
                setPadding(dp(6), 0, dp(4), 0)
                contentDescription = getString(R.string.close_tab)
                setOnClickListener { confirmClose(index) }
            })
        }
        return chip
    }

    /** Ask before a close, because closing the tab ends the PC shell. */
    private fun confirmClose(index: Int) {
        if (index !in 0 until workspace.size) return
        val tab = workspace.tab(index)
        if (!tab.controller.connected && tab.ended) {
            closeTab(index)
            return
        }

        val card = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(dp(20), dp(18), dp(20), dp(10))
            background = rounded(SURFACE_COLOR, dp(16), BORDER_COLOR)
        }
        card.addView(text(
            getString(R.string.close_tab_title, index + 1, tab.title),
            16f,
            FOREGROUND_COLOR,
        ))
        card.addView(text(getString(R.string.close_tab_message), 13f, MUTED_COLOR).apply {
            setPadding(0, dp(8), 0, dp(14))
        })
        val actions = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = Gravity.END
        }
        actions.addView(text(getString(R.string.cancel), 14f, MUTED_COLOR).apply {
            setPadding(dp(14), dp(10), dp(14), dp(10))
            setOnClickListener { dismissDialog() }
        })
        actions.addView(text(getString(R.string.close_tab), 14f, DANGER_COLOR).apply {
            setPadding(dp(14), dp(10), dp(14), dp(10))
            setOnClickListener {
                dismissDialog()
                closeTab(index)
            }
        })
        card.addView(actions, LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT))

        closeDialog = Dialog(this).apply {
            setContentView(card)
            window?.apply {
                setBackgroundDrawable(ColorDrawable(Color.TRANSPARENT))
                setLayout(dp(300), ViewGroup.LayoutParams.WRAP_CONTENT)
            }
            show()
        }
    }

    private var closeDialog: Dialog? = null

    private fun dismissDialog() {
        closeDialog?.dismiss()
        closeDialog = null
    }

    /** Remove the tab, end its PC shell with SIGHUP, and select the neighbour. */
    private fun closeTab(index: Int) {
        if (index !in 0 until workspace.size) return
        val client = clients[workspace.tab(index).sessionId]
        val removed = workspace.remove(index) ?: return
        clients.remove(removed.sessionId)
        applyActive(showKeyboard = false)
        Thread({
            if (client != null) runCatching { client.closeSession(removed.sessionId, kill = false) }
            runCatching { removed.controller.disconnect() }
        }, "bssh-close").apply { isDaemon = true }.start()
    }

    /** Mark the tab of a session that ended, keeping its final output visible. */
    private fun onSessionEnd(controller: TerminalController, error: Throwable?) {
        if (error != null) Log.w(LOG_TAG, "session ended", error)
        val tab = workspace.tabs().firstOrNull { it.controller === controller } ?: return
        workspace.markEnded(tab.sessionId)
        val active = workspace.activeTab()
        if (active?.sessionId == tab.sessionId) {
            activeSession = controller.session
            if (error is DaemonException && error.code == "unauthorized") {
                statusView.text = getString(R.string.not_paired)
            } else {
                statusView.text = statusText(active)
            }
        }
        renderTabs()
    }

    private fun statusText(tab: TabWorkspace.Tab): String {
        val state = if (tab.ended) getString(R.string.tab_ended) else getString(R.string.tab_live)
        val pieces = listOf("session ${tab.sessionId}", tab.title, state)
        val suffix = route.takeIf { it.isNotEmpty() }
        return (if (suffix != null) pieces + suffix else pieces).joinToString(" · ")
    }

    private fun showConnectError(error: Throwable) {
        if (!destroyed) Log.w(LOG_TAG, "session connect failed", error)
        runOnUiThread {
            if (destroyed) return@runOnUiThread
            statusView.text = if (error is DaemonException && error.code == "unauthorized") {
                getString(R.string.not_paired)
            } else {
                getString(R.string.disconnected)
            }
        }
    }

    private fun release(client: DaemonClient, sessionId: String) {
        runCatching { client.closeSession(sessionId, kill = false) }
        runCatching { client.close() }
    }

    private fun showKeyboard() {
        terminalView.requestFocus()
        getSystemService(InputMethodManager::class.java)
            ?.showSoftInput(terminalView, InputMethodManager.SHOW_IMPLICIT)
    }

    private fun text(value: String, size: Float, color: Int, mono: Boolean = false): TextView =
        TextView(this).apply {
            text = value
            textSize = size
            setTextColor(color)
            if (mono) typeface = Typeface.MONOSPACE
        }

    private fun divider(): View = View(this).apply { setBackgroundColor(BORDER_COLOR) }

    private fun rounded(fill: Int, radius: Int, stroke: Int): GradientDrawable =
        GradientDrawable().apply {
            shape = GradientDrawable.RECTANGLE
            setColor(fill)
            cornerRadius = radius.toFloat()
            setStroke(dp(1), stroke)
        }

    /** The device token from this app's private storage, or null when absent or malformed. */
    private fun deviceToken(): String? {
        val token = try {
            File(filesDir, "device.token").readText().trim()
        } catch (e: IOException) {
            return null
        }
        return if (TOKEN_PATTERN.matches(token)) token else null
    }

    private fun dp(value: Int): Int =
        TypedValue.applyDimension(TypedValue.COMPLEX_UNIT_DIP, value.toFloat(), resources.displayMetrics).toInt()
}
