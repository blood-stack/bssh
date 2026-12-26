# Pixel 9 setup

`scripts/pixel9-setup` turns one command into a ready phone: it waits for the
Pixel 9 over adb and then runs every step the loopback route needs.

```bash
scripts/pixel9-setup
```

## What it does

| # | Step | Command behind it |
| --- | --- | --- |
| 0 | Wait for exactly one authorised Pixel 9 | `adb devices`, `adb -s SERIAL shell getprop ro.product.model` |
| 1 | Start the daemon if nothing listens on `127.0.0.1:2718` | `build/bssh daemon > build/bsshd.log 2>&1 &` |
| 2 | Build the debug APK | `android/gradlew -p android :app:assembleDebug` |
| 3 | Install it | `adb -s SERIAL install -r android/app/build/outputs/apk/debug/app-debug.apk` |
| 4 | Map the port back to the PC | `adb -s SERIAL reverse tcp:2718 tcp:2718` |
| 5 | Launch the app | `adb -s SERIAL shell am start -n com.kevinmok.bssh/.MainActivity` |

`adb reverse` is per connection, so it has to be re-run after every unplug;
this script does that, which is why the single command is the normal way in.
The daemon step is skipped when something already answers on the port, and
`--no-daemon` skips it explicitly when you want your own daemon or Tailscale
bind instead.

## Detection

The wait accepts a device only when all of these hold:

- exactly one device is attached (`adb devices`), otherwise the run exits 2
  rather than guessing which phone to install on;
- its state is `device`, not `unauthorized`, so the USB debugging prompt
  has been accepted on the phone;
- its `ro.product.model` contains `Pixel 9` (case-insensitive) unless
  `--any` was passed;
- with `--serial SERIAL`, that serial is the one attached.

Progress prints once per state change and every 15 seconds, for example
`30s: pixel9 is unauthorized; accept the USB debugging prompt on the phone`.
The wait ends after `--timeout` seconds (default 300; `0` waits forever).

## Options

| Flag | Effect |
| --- | --- |
| `--timeout SECS` | Seconds to wait for the phone; `0` waits forever. Default 300. |
| `--serial SERIAL` | Only accept this adb serial. |
| `--any` | Accept any single attached device, not just a Pixel 9. |
| `--no-build` | Skip Gradle and use the existing APK; fails if it is missing. |
| `--no-daemon` | Do not start the daemon; still build, install, reverse, launch. |
| `--dry-run` | Detect the phone and print each command without running it. |
| `--plain` | ASCII output instead of emoji (also `CLI_PLAIN=1`). |
| `--json` | Print one JSON summary line instead of human output. |
| `--quiet` | Suppress progress; failures still print. |

Environment overrides: `ADB` (default `adb`), `BSSH_BIN` (default
`build/bssh`). Exit codes: `0` success, `1` a step failed or the wait timed
out, `2` usage error, more than one device, or a non-Pixel 9.

## Verification

`tests/test-pixel9-setup.py` drives the script through a stub `adb`, because
the real device steps need the phone:

```bash
tests/test-pixel9-setup.py
```

It covers 14 cases: help and usage errors, missing adb, no device timing out,
an unauthorized device becoming ready, two devices, a non-Pixel model with and
without `--any`, `--serial` filtering, plain output being ASCII-only, the step
order, the JSON summary, and the real install/reverse/launch calls against the
stub.

The detection path was also run against the real `adb` on this PC with no
phone attached: it printed `no device attached; plug in the Pixel 9 with USB
debugging on` and exited 1 at the 2-second timeout. The full run then passed
on the Pixel 9: it detected the phone, started the daemon, built and
installed the APK, mapped `tcp:2718` and launched the app, which connected to
session `s1` at the phone's 52x56 size. Gboard behaviour is still checked by
hand with [docs/gboard-check.md](docs/gboard-check.md).

## Troubleshooting

- `FAIL waited 300s for the phone: no device attached` — check the USB cable
  and that USB debugging is on; `adb devices` should list the serial.
- `FAIL ... is unauthorized` — accept the debugging prompt on the phone.
- `FAIL more than one device attached` — unplug the other device or emulator,
  or pass `--serial SERIAL`.
- `FAIL attached device 'X' reports model 'Y', not a Pixel 9` — pass `--any`
  if that is the phone you meant, otherwise check which device is attached.
- `FAIL the daemon did not start; read build/bsshd.log` — the daemon rejected
  its config or the port is held by another process.
- `FAIL no APK at ...` — drop `--no-build`, or run
  `scripts/check-android --build`.
