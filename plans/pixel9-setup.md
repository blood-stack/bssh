# Card: pixel9-setup one-command phone setup

## Goal

One command after plugging in the Pixel 9: wait for it over adb, then start
the daemon if the port is free, build the APK, install it, `adb reverse`
tcp:2718 and launch the app.

## Decisions

- New script `scripts/pixel9-setup`, separate from `scripts/check-android`:
  that helper stays one action per call, this one owns the wait and the order.
- Detection accepts exactly one device in state `device` whose
  `ro.product.model` contains `Pixel 9`; `--any` and `--serial` relax it,
  more than one device exits 2 instead of guessing.
- `adb reverse` is re-applied on every run because it is lost on unplug.
- The daemon starts only when `127.0.0.1:2718` is closed; `--no-daemon`
  keeps a Tailscale or hand-started daemon in charge.
- Exit codes match `scripts/check-android`: 0 ok, 1 a step failed or the
  wait timed out, 2 usage or the wrong device.
- `--json`, `--plain`, `--quiet` and `--dry-run` exist so the script is
  testable and scriptable; `ADB` and `BSSH_BIN` are env overrides for tests.

## Verification

| Check | Command | Result |
| --- | --- | --- |
| Syntax and lint | `bash -n scripts/pixel9-setup`, `shellcheck scripts/pixel9-setup` | pass, no findings |
| Help | `scripts/pixel9-setup --help` | exit 0, usage line names `scripts/pixel9-setup` |
| Bad flag | `scripts/pixel9-setup --bogus` | exit 2, names `--bogus` |
| Unit and stub-adb suite | `python3 tests/test-pixel9-setup.py` | 14 tests pass |
| Real adb, no phone | `scripts/pixel9-setup --plain --timeout 2` | exit 1, `no device attached` |
| Real Pixel 9 run | `scripts/pixel9-setup` | pending: no device attached on 2026-12-26 |

Blocked on hardware: the phone this PC sees is `18d1:4ee1` (MTP, no adb
interface) and `adb devices` is empty, so USB debugging is not on yet.
Re-run the same command once `adb devices` lists the serial.

## Files

- `scripts/pixel9-setup`
- `tests/test-pixel9-setup.py`
- `docs/pixel9-setup.md`
- `README.md` (Android client section, one paragraph and commands)
