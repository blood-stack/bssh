# Android horizontal session tabs

## Purpose and observable outcome

The Android client shows every daemon session as a horizontal tab in one
tmux-style strip, so several shells on the PC stay usable from the phone at
the same time. Tapping a tab brings its terminal to the front, `+` starts
another daemon session, and closing a tab ends that PC shell after a
confirmation. Tabs keep running while another one is in front.

## Decisions

- **One `TerminalSession` per tab, one `TerminalView`.** Switching tabs
  reattaches the chosen `TerminalSession`, so each tab keeps its scrollback
  and emulator state; the daemon streams output for hidden tabs too.
- **One `DaemonClient` per tab.** `TerminalController.disconnect()` closes the
  client, which closes every attachment; a shared client would let one tab
  close another's stream. One client per tab keeps close independent.
- **The active tab ends the shell on the PC.** Closing a tab is not a bare
  detach: it sends `session.close` (SIGHUP) and then disconnects. A confirmation
  dialog makes the destructive part explicit.
- **An ended tab keeps its final output.** `TerminalController.handleEnd` now
  stops the stream but keeps the `TerminalSession`, so the emulator still
  renders the last screen instead of showing the other tab's content.
- **Dark tmux surface.** GitHub dark palette: `#0d1117` canvas, `#161b22`
  tab bar and status line, `#30363d` borders, `#58a6ff` selected outline,
  `#3fb950` live dot, monospace labels (`1:fish`), muted `#8b949e` for inactive
  chips, and a 1dp rule between the bar and the terminal.
- **Gesture map.** Tap selects; the active chip's `×` closes it; long-press
  any chip closes it; `+` opens a session and is dimmed while one is starting.
- **Orientation changes keep the sessions.** The activity declares the common
  `configChanges`, so rotating does not rebuild the workspace and lose tabs.

## Work

- Add `TabWorkspace` (pure Kotlin) with add/select/remove/end rules and
  `TabWorkspaceTest`.
- Rewrite `MainActivity` around a tab strip, a status line and one terminal
  area; keep the existing route probe and token handling.
- Preserve final output in `TerminalController.handleEnd` and cover it with a
  test.
- Replace the README screenshot and describe the tabs.

## Verification

```bash
cd android && ./gradlew :app:testDebugUnitTest :app:assembleDebug
cd android && ./gradlew :app:lintDebug
grep -ho 'tests="[0-9]*"' android/app/build/test-results/testDebugUnitTest/*.xml | awk -F'"' '{s+=$2} END {print s}'
```

Evidence on 2026-12-26:

- `:app:testDebugUnitTest :app:assembleDebug` passed; 62 tests, 0 failures.
- `:app:lintDebug` passed.
- Headless `Medium_Phone_API_36.1` emulator, demo daemon on a spare port via
  `adb reverse tcp:2718 tcp:2719`: taps on `+` created tabs 2 and 3, tapping
  tab 1 restored its own prompt and scrollback, the blue outline and green
  dots rendered, and the status line read `session s4 · bash · live · local`.
  The capture replaced `assets/bssh-android-terminal.png`.

## Files

- `android/app/src/main/java/com/kevinmok/bssh/MainActivity.kt`
- `android/app/src/main/java/com/kevinmok/bssh/terminal/TabWorkspace.kt`
- `android/app/src/main/java/com/kevinmok/bssh/terminal/TerminalController.kt`
- `android/app/src/test/java/com/kevinmok/bssh/terminal/TabWorkspaceTest.kt`
- `android/app/src/test/java/com/kevinmok/bssh/terminal/TerminalControllerTest.kt`
- `android/app/src/main/res/values/strings.xml`
- `android/app/src/main/AndroidManifest.xml`
- `README.md`, `assets/bssh-android-terminal.png`

## Risks

- The app does not yet list and reattach existing daemon sessions, so a cold
  start still opens a fresh session; tmux-style reopen is follow-up work.
- Closing a tab is destructive by design (SIGHUP); the dialog is the guard.
- Each tab costs one socket per tab plus one for input exchanges, matching the
  existing client's one-request-per-connection protocol.
