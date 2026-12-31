# BSSH

**An Android terminal for a Linux PC: Fish and Bash sessions survive a dropped connection, and the
phone reattaches to the same process.**

[Status](#status) · [Install](#install-and-build) · [PC client](#the-pc-client) ·
[Android](#the-android-client) · [Pair a phone](#pair-a-phone) · [Security](#security) · [Plan](plans/bssh.md)

![Two terminal windows side by side: bssh list reports session s1 with its pid, and an attached Fish session runs in the same pseudoterminal](assets/bssh-list-attach.png)

*A real terminal pair on a loopback daemon: `bssh list` and `bssh pid` report session s1 as
`/usr/bin/fish`, while the attached session in the same PTY keeps its prompt and directory.*

`Pixel 9 (Kotlin) → Tailscale → bsshd (Blood) → PTY → fish or bash`, with a registry so sessions
outlive every client and JSON lines on the wire. The daemon owns every session and a client only
borrows one, so a dropped connection never ends a shell; input frames carry a client id and sequence
number, so a reconnect skips input the daemon already ran. A small Blood daemon owning the
pseudoterminals is what makes this worth reviewing: a future shell written in Blood can replace Fish
without rebuilding the Android client.

## Status

Phase 1 is done, with Fish and Bash passing the compatibility check
([docs/shell-compat.md](docs/shell-compat.md)); Phase 2 adds the Android client, and Phase 3's paired
Pixel 9 route passed on the real phone on 2026-12-26 (`scripts/pixel9-setup`). Still open: the Gboard
checks, a PIN prompt, the Kitty sidebar, Mosh-style roaming and an APK. Each card's commit and
evidence is in `plans/bssh.md` and `plans/bssh-phase3.md`.

## Tech stack

| Layer | What it is here | Why chosen |
| --- | --- | --- |
| [Blood](https://github.com/anomalyco/blood) 0.0.25 | The PC daemon and its tests (`.blood` files) | Native code with structured concurrency and a first-party PTY package; pinned by toolchain because Blood is pre-alpha |
| Blood `pty` package | PTY spawn, resize, signals and exit status | One interface for every shell, so Fish, Bash and a future Blood shell share the same transport |
| Kotlin and the Termux terminal view | The Android client in `android/` | Apache-2.0 emulator view, built from source, so the session layer can talk to the daemon |

## Install and build

Linux x86-64, [Blood 0.0.25](https://github.com/anomalyco/blood) at `~/.blood/bin`, Clang 19, Git,
and Fish or Bash for a session. The Android client also needs JDK 17 and the Android SDK with
platform 36 and build-tools 35 or later; cross-compiled targets and other platforms are unverified.

```bash
git clone https://github.com/Kevin-Mok/bssh.git && cd bssh
export PATH="$HOME/.blood/bin:$PATH" BLOOD_CC="$PWD/scripts/cc" BLOOD_TOOLCHAIN=0.0.25
blood build bssh.main -o build/bssh
cp build/bssh build/bsshd
./build/bssh --version
./build/bsshd --version
```

Both print `0.1.0`, and the same binary serves both roles: invoked as `bsshd` (or with a leading
`daemon` argument) it runs the server, otherwise it is the PC client. `BLOOD_TOOLCHAIN=0.0.25` matters
when the installed Blood is newer than the `package.blood` pin.

## The PC client

`build/bssh` controls the daemon. Global flags come first: `--server ADDR:PORT` picks the daemon
(default `$BSSH_SERVER`, else `127.0.0.1:2718`), and `--version` prints `bssh 0.1.0` and exits 0.

| Command | What it does | Prints |
| --- | --- | --- |
| `daemon [--config PATH] [--listen ADDR:PORT]` | Runs the server in the foreground; `--config` defaults to `$BSSH_CONFIG`, else `~/.config/bssh/config.toml`, and `--listen` overrides the config value. | log lines on stderr |
| `pair --name NAME [--config PATH]` | Pairs a device without a running daemon: writes `NAME.token` under `devices/` beside the config and appends its line to `devices.toml`. | the token file path |
| `new [--shell PROGRAM] [--arg ARG]... [--cwd DIR] [--rows R] [--cols C] [--env K=V]...` | Starts a session; a repeated `--arg` builds the argv, omitted flags fall back to the config shell and defaults. | the session id |
| `list` | Lists every session, live or exited. | id, `pid=`, `alive` or `exited`, program, cwd, `ROWSxCOLS` |
| `pid ID` | Prints the pid of session `ID`. | the pid |
| `attach ID [--since N]` | Raw-mode attach; Ctrl-\ detaches and leaves the session running, `--since` skips chunks up to `N`, and a lost connection retries every second from the last received chunk. | the session's output |
| `expect ID TEXT [--since N] [--timeout SECS]` | Attaches without raw mode and succeeds when `TEXT` appears after `--since` (default 0); timeout defaults to 10 seconds. | `seq=<last output seq>` |
| `send ID TEXT [--newline]` | Writes `TEXT` to the session; `--newline` appends `\r`. | `applied=<seq>` |
| `resize ID ROWS COLS` | Resizes the pseudoterminal. | nothing |
| `signal ID INT\|TERM\|HUP\|QUIT\|KILL` | Sends that signal to the session. | nothing |
| `close ID [--kill]` | Closes the session: hang up by default, kill with `--kill`. | nothing |
| `shutdown` | Hangs up every session and stops the daemon. | nothing |

Exit codes are 0 success, 1 failure (with the daemon's error on stderr) and 2 usage error;
`bssh --help` prints one-line usage and exits 2, and there is no per-subcommand help. On an `expect`
timeout the client exits 1 and prints the last 500 decoded characters. Sessions belong to the daemon,
not the connection: after a Ctrl-\ detach and a fresh attach the same process and directory remain
([second transcript](assets/bssh-reattach-same-pid.png), same pid 459559).

## The Android client

`android/` draws the daemon's output in a vendored Termux terminal view and sends keystrokes back
over the same protocol. Every session is a tab in a tmux-style strip: tapping one brings it to the
front, `+` opens another session on the PC, and the active tab's `×` or a long press closes it after
a confirmation that ends the PC shell. Tabs keep running while another is in front; the status line
shows the active session id, its shell, `live` or `ended`, and the route.

![The BSSH app on an Android emulator with a tab strip and a bash session](assets/bssh-android-terminal.png)

*Captured headless on the cached `Medium_Phone_API_36.1` emulator with a Bash session whose prompt
is `bssh-demo$ `, so no user or host name appears.*

Phase 2 reaches the daemon over loopback: `adb reverse tcp:2718 tcp:2718` maps the phone's
`127.0.0.1:2718` to the PC. For the Tailscale route, build with `-Pbssh.host` set to the PC's address
and copy the paired token to `files/device.token`. The app targets `minSdk 26` with `compileSdk 36`;
`assets/logo.svg` is the launcher mark and `assets/bssh-logo-grid.png` the four candidates it came
from.

```bash
scripts/check-android --build      # android/gradlew -p android :app:assembleDebug
build/bssh daemon &                # the daemon the phone will reach
scripts/check-android --install    # install the debug APK
scripts/check-android --reverse    # adb reverse tcp:2718 tcp:2718
scripts/check-android --launch     # start com.kevinmok.bssh/.MainActivity
scripts/check-android --capture    # screencap to assets/bssh-android-terminal.png
```

`scripts/check-android` takes one action per run, needs exactly one attached device and takes
`--plain` for ASCII. One APK carries both routes: it probes `127.0.0.1` first and falls back to the
PC's tailnet address, so the same install works on Wi-Fi and mobile data.

```bash
scripts/phone-update                      # at home, auto-discovers wireless adb
scripts/phone-update --no-device          # on mobile data, refresh daemons only
scripts/phone-update --serve              # also publish the APK on the tailnet
scripts/pixel9-setup                      # loopback route over adb, waits up to 300s
scripts/pixel9-setup --tailscale          # install and pair for the cable-free route
scripts/pixel9-setup --tailscale --no-device  # later: tailnet daemon, no adb
scripts/pixel9-setup --wireless PHONE_IP:PORT   # wireless adb, address from Wireless debugging
```

The first three lines are [`scripts/phone-update`](docs/phone-update.md), which rebuilds the APK,
installs it over adb, pushes the paired token and leaves both daemons running. `scripts/pixel9-setup`
waits for exactly one authorised Pixel 9, starts the daemon if nothing listens on `127.0.0.1:2718`,
builds, installs, maps the port and launches the app; its loopback route re-runs `adb reverse` each
time, so it needs the cable or wireless adb, while `--tailscale` builds for the tailnet address,
pairs a token, copies it into the app and binds the daemon there. Exit codes are 0 success, 2 usage
or bad input, 3 failed step or timeout; `--serial`, `--any`, `--no-build`, `--no-daemon`, `--config`
and `--name` narrow the run ([docs/pixel9-setup.md](docs/pixel9-setup.md)). Gboard behaviour is
checked by hand with [docs/gboard-check.md](docs/gboard-check.md).

## Pair a phone

Pairing writes a token file on the PC and one line in `devices.toml` beside the config; the phone
sends that token with every request. `tailscale ip -4` keeps the address out of this repository, and
`scripts/pixel9-setup --tailscale` is the tested one-command version of these steps.

```bash
build/bssh pair --name pixel9
build/bssh daemon --listen "$(tailscale ip -4):2718"
(cd android && ./gradlew -Pbssh.host="$(tailscale ip -4)" :app:assembleDebug)
scripts/check-android --install
adb shell "run-as com.kevinmok.bssh sh -c 'mkdir -p files && cat > files/device.token'" < ~/.config/bssh/devices/pixel9.token
build/bssh --server "$(tailscale ip -4):2718" list
```

To revoke the phone, delete its line from `~/.config/bssh/devices.toml`; its next request is refused,
though a session it already has attached stays attached until that connection closes.

## Day-to-day use

```bash
build/bssh daemon &
build/bssh new            # prints the session id, for example s1
build/bssh attach s1      # Ctrl-\ detaches; the shell keeps running
build/bssh list           # the same id, pid and directory appear again
build/bssh shutdown
```

Build work happens one card at a time: `scripts/check FILE MIN_TESTS` type-checks the package, lints
that file and runs its sibling `_tests.blood`, exiting 0 only when at least `MIN_TESTS` pass.

```bash
scripts/check wire.blood 8
scripts/check registry.blood 6
```

`scripts/verify-shells` starts its own daemon and temporary config, drives real Fish and Bash
sessions and prints six PASS lines. `scripts/verify-auth` builds the binary, pairs a device into a
temporary config, and prints five PASS lines: local access, a refused remote caller, a paired remote
caller and a revoked device.

## Configuration

New sessions read `~/.config/bssh/config.toml` on every launch, so a changed shell affects only new
sessions. Arrays stay on one line, any other TOML feature is rejected with its line number, `listen`
is read once at daemon startup, `startup_cwd` empty means `$HOME`, and `[env]` overlays every new
session.

```toml
default_shell = ["/usr/bin/fish"]
listen = "127.0.0.1:2718"
startup_cwd = ""
term = "xterm-256color"
[env]
```

## Protocol

One JSON object per line, bytes as base64, and every frame is defined in `wire.blood`. A request
carries `id` and the response repeats it; a request from another machine also carries `token`, the 64
lowercase hex characters in that device's `.token` file, which the PC client omits because a caller
whose peer address equals the daemon's own address needs none.

## Security

The daemon binds only to an IPv4 loopback address or a Tailscale address (first octet 100, second
64 to 127) and refuses anything else, so it cannot be opened to the wider network by accident. Every
request from another machine must carry a paired device token, compared in constant time; a caller on
this same PC needs none, since local control and shutdown would otherwise lock out. Tailscale's
WireGuard is the only encryption: BSSH uses no cryptography of its own.

Limits worth stating: nothing checks the stored PIN yet, any process on this PC can drive BSSH
without a token, and deleting a device refuses its next request but does not cut a stream it already
has attached.

## License

MIT. See [LICENSE](LICENSE). The vendored Termux terminal libraries keep their own Apache-2.0 notice
in `android/terminal-emulator/README.md`.
