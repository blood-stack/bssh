# Card: pixel9-setup one-command phone setup

## Goal

One command after plugging in the Pixel 9: wait for it over adb, then install,
map and launch the app — on the loopback route, and on a cable-free Tailscale
route that keeps working after the cable comes out.

## Decisions

- Two data routes, one script. Default is loopback (`adb reverse`, re-applied
  every run because the mapping dies with the adb connection). `--tailscale`
  pairs a token, builds with `-Pbssh.host=<tailnet ip>`, copies the token into
  the app, binds the daemon to the tailnet address and launches. `--no-device`
  then runs that route with no adb at all.
- Two adb transports, orthogonal to the route: USB by default, or
  `--wireless HOST:PORT` which runs `adb connect` and filters detection to that
  serial. Wireless pairing stays a manual one-time `adb pair` because the
  script cannot read the pairing code off the phone.
- Detection accepts exactly one device in state `device` whose
  `ro.product.model` contains `Pixel 9`; `--any` and `--serial` relax it, and
  more than one device exits 2 instead of guessing.
- The daemon starts only when its target address and port are closed; the
  probe is bounded with `timeout 1` so a tailnet address that is not this PC
  cannot hang it. `--no-daemon` keeps a hand-started daemon in charge.
- Token copy is verified by reading `files/device.token` back and comparing it
  with the token file, so a half-written push fails loudly.
- Exit codes: 0 success, 2 usage or bad input (missing APK, non-Pixel, no
  tailnet address), 3 a failed step or timeout, 130 interrupted.
- `set -uo pipefail` without `-e`: every failure path reports itself, and
  errexit would turn those checks into silent exits.
- `--json`, `--plain`, `--quiet` and `--dry-run` exist so the script is
  testable and scriptable; `ADB`, `BSSH_BIN`, `BSSH_APK` and `TAILSCALE_BIN`
  are env overrides for tests.

## Verification

| Check | Command | Result |
| --- | --- | --- |
| Syntax and lint | `bash -n`, `shellcheck scripts/pixel9-setup` | pass, no findings |
| Help | `scripts/pixel9-setup --help` | exit 0, documents both routes and transports |
| Bad flag | `scripts/pixel9-setup --bogus` | exit 2, names `--bogus` |
| Bad `--wireless` | `scripts/pixel9-setup --wireless 127.0.0.1` | exit 2, names the flag |
| `--no-device` alone | `scripts/pixel9-setup --no-device` | exit 2, asks for `--tailscale` |
| Stub suite | `python3 tests/test-pixel9-setup.py` | 25 tests pass |
| Real adb, no phone | `scripts/pixel9-setup --plain --timeout 2` | exit 3, `no device attached` |
| Real loopback run | `scripts/pixel9-setup --plain --no-build` | exit 0: install `Success`, reverse, launch |
| Real tailscale dry run | `scripts/pixel9-setup --plain --dry-run --tailscale` | exit 0, prints `-Pbssh.host=100.x`, `--listen 100.x:2718`, token push, no reverse |

The first real run printed `Pixel 9 ready: daemon on 127.0.0.1:2718, app
launched`, and the state it left behind was checked on the same phone:

| Evidence | Command | Result |
| --- | --- | --- |
| Device in `device` state | `adb devices -l` | one Pixel 9, state `device` |
| Port mapped | `adb reverse --list` | `UsbFfs tcp:2718 tcp:2718` |
| Daemon listening | `ss -ltnp` | `127.0.0.1:2718`, `bssh` pid present |
| App running | `adb shell pidof com.kevinmok.bssh` | a pid |
| App session reachable | `build/bssh list` | `s1` and `s2` alive on `/usr/bin/fish`, the phone's own session included |
| Phone screen | user check | header reads `BSSH session s2 pid=2703381` with a DISCONNECT button and a Fish prompt in `~/linux-config` |

Pending on hardware: the tailscale route from the phone over mobile data
(needs the Tailscale app on the same tailnet) and the wireless adb path (needs
Wireless debugging on the phone). Both are exercised in dry-run and stub form
only.

## Files

- `scripts/pixel9-setup`
- `tests/test-pixel9-setup.py`
- `docs/pixel9-setup.md`
- `README.md` (Android client section, one paragraph and commands)
