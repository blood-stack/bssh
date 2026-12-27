# Pixel 9 setup

`scripts/pixel9-setup` turns one command into a ready phone: it waits for the
Pixel 9 over adb and then runs every step its route needs.

```bash
scripts/pixel9-setup            # loopback route, waits up to 300s
scripts/pixel9-setup --tailscale  # cable-free data route after this run
```

## Routes

| Route | Phone reaches the PC over | Needs adb | Works after unplug |
| --- | --- | --- | --- |
| default (loopback) | `adb reverse tcp:2718 tcp:2718` | yes, every run | no |
| `--tailscale` | the PC's tailnet address, with the paired device token | once, to install and copy the token | yes, on mobile data |

`adb reverse` is per connection, so the loopback route is re-established on
every run and dies when the cable comes out. The Tailscale route is the one
BSSH was designed for: the daemon binds the tailnet address, the app is built
with `-Pbssh.host=<tailnet ip>`, and every request carries the token written
to `files/device.token`.

## What it does

Loopback:

| # | Step | Command behind it |
| --- | --- | --- |
| 0 | Wait for exactly one authorised Pixel 9 | `adb devices`, `adb -s SERIAL shell getprop ro.product.model` |
| 1 | Start the daemon if nothing listens on `127.0.0.1:2718` | `build/bssh daemon > build/bsshd.log 2>&1 &` |
| 2 | Build the APK for loopback | `android/gradlew -p android -Pbssh.host=127.0.0.1 :app:assembleDebug` |
| 3 | Install it | `adb -s SERIAL install -r <apk>` |
| 4 | Map the port back to the PC | `adb -s SERIAL reverse tcp:2718 tcp:2718` |
| 5 | Launch the app | `adb -s SERIAL shell am start -n com.kevinmok.bssh/.MainActivity` |

`--tailscale`:

| # | Step | Command behind it |
| --- | --- | --- |
| 0 | Wait for one authorised Pixel 9 | same detection |
| 1 | Pair a device token if absent | `build/bssh pair --name pixel9 --config <config>` |
| 2 | Build the APK for the tailnet | `android/gradlew -p android -Pbssh.host=<tailnet ip> :app:assembleDebug` |
| 3 | Install it | `adb -s SERIAL install -r <apk>` |
| 4 | Copy the token into the app | `adb shell "run-as com.kevinmok.bssh sh -c 'cat > files/device.token'" < token`, then read it back and compare |
| 5 | Start the daemon on the tailnet | `build/bssh daemon --config <config> --listen <tailnet ip>:2718` |
| 6 | Launch the app | `adb -s SERIAL shell am start -n com.kevinmok.bssh/.MainActivity` |

There is no `adb reverse` on this route.

## Cable-free use

Wireless adb, on the same Wi-Fi, still uses the loopback route:

```bash
adb pair PHONE_IP:PAIR_PORT                # once; port and code from Wireless debugging
scripts/pixel9-setup --wireless PHONE_IP:PORT
```

The pair command is one-time and asks for the code shown on the phone; the
script only runs `adb connect HOST:PORT` and then filters detection to that
serial, so a phone also on USB is not ambiguous.

Tailscale, on mobile data:

```bash
scripts/pixel9-setup --tailscale             # once, with the phone attached
scripts/pixel9-setup --tailscale --no-device # later, no cable needed
```

`--no-device` skips adb entirely: it pairs locally if the token is missing and
starts the tailnet daemon, then prints that the app can be opened on the
phone. The phone needs the Tailscale app signed in to the same tailnet, and
the PC needs `tailscale ip -4` to answer.

## Detection

The wait accepts a device only when all of these hold:

- exactly one device is attached (`adb devices`), unless `--serial` or
  `--wireless` names one; more than one is an error rather than a guess;
- its state is `device`, not `unauthorized`, so the USB debugging prompt has
  been accepted on the phone;
- its `ro.product.model` contains `Pixel 9` (case-insensitive) unless `--any`
  was passed;
- with `--serial SERIAL`, that serial is the one attached.

Progress prints once per state change and every 15 seconds, for example
`30s: pixel9 is unauthorized; accept the USB debugging prompt on the phone`.
The wait ends after `--timeout` seconds (default 300; `0` waits forever).

## Options

| Flag | Effect |
| --- | --- |
| `--tailscale` | Use the tailnet data route instead of loopback. |
| `--no-device` | With `--tailscale`, skip adb: pair if needed and start the tailnet daemon only. |
| `--wireless HOST:PORT` | `adb connect` the wireless debugging address first. |
| `--timeout SECS` | Seconds to wait for the phone; `0` waits forever. Default 300. |
| `--serial SERIAL` | Only accept this adb serial. |
| `--any` | Accept any single attached device, not just a Pixel 9. |
| `--no-build` | Skip Gradle and use the existing APK; fails if it is missing. |
| `--no-daemon` | Do not start the daemon; still build, install, copy the token, launch. |
| `--config PATH` | Config for pairing and the daemon. Default `$BSSH_CONFIG`, else `$HOME/.config/bssh/config.toml`. |
| `--name NAME` | Paired device name. Default `pixel9`. |
| `--dry-run` | Detect the phone and print each command without running it. |
| `--plain` | ASCII output instead of emoji (also `CLI_PLAIN=1`). |
| `--json` | Print one JSON summary line instead of human output. |
| `--quiet` | Suppress progress; failures still print. |

Environment overrides: `ADB` (default `adb`), `BSSH_BIN` (default
`build/bssh`), `BSSH_APK` (default the debug APK), `TAILSCALE_BIN` (default
`tailscale`).

Exit codes: `0` success, `2` usage or bad input (a missing APK, a
non-Pixel device, no tailnet address), `3` a step failed or the wait timed
out, `130` interrupted.

## Verification

`tests/test-pixel9-setup.py` drives the script through stub `adb`, `bssh` and
`tailscale` binaries, because the real device steps need the phone:

```bash
tests/test-pixel9-setup.py
```

Twenty-five cases cover both routes and both transports: help and usage
errors, bad `--wireless`, `--no-device` without `--tailscale`, missing
`--adb`, timeouts and unauthorized devices, one and two devices, a non-Pixel
model with and without `--any`, `--serial` and wireless serial filtering, a
wireless connect failure, the loopback step order against a stub, an install
failure exiting 3, a missing APK exiting 2, plain output being ASCII-only,
the JSON summary and its failure shape, the tailscale dry run, a tailscale
pair-and-push with the token read back, the `--no-device` dry run, and a
missing tailnet address.

Real runs on this PC:

| Run | Result |
| --- | --- |
| `scripts/pixel9-setup --plain` with no phone | exit 3, `no device attached` |
| `scripts/pixel9-setup --plain --no-build` on the Pixel 9 | exit 0: install `Success`, `reverse tcp:2718 tcp:2718`, app launched |
| `scripts/pixel9-setup --plain --dry-run --tailscale` | exit 0, prints `-Pbssh.host=100.x`, `--listen 100.x:2718`, token push, no reverse |
| Phone screen after the loopback run | `BSSH session s2 pid=...`, Fish prompt, live typing |

Still pending on hardware: the tailscale route end to end from the phone
over mobile data (needs the Tailscale app on the same tailnet), and the
wireless adb path (needs Wireless debugging on the phone).

## Troubleshooting

- `FAIL waited 300s for the phone: no device attached` — check the cable and
  that USB debugging is on; `adb devices` should list the serial.
- `FAIL ... is unauthorized` — accept the debugging prompt on the phone.
- `FAIL more than one device attached` — unplug the other device or emulator,
  or pass `--serial SERIAL`.
- `FAIL attached device 'X' reports model 'Y', not a Pixel 9` — pass `--any`
  if that is the phone you meant, otherwise check which device is attached.
- `FAIL the daemon did not start; read build/bsshd.log` (or
  `build/bsshd-tailscale.log`) — the daemon rejected its config or the port is
  held by another process.
- `FAIL no APK at ...` — drop `--no-build`, or run
  `scripts/check-android --build`.
- `FAIL tailscale ... printed no address` — sign in to Tailscale on the PC.
- `FAIL the app's device.token does not match` — the token copy did not land
  in the app's private storage; re-run with the phone attached.
