# Phone updates over Wi-Fi and mobile data

`scripts/phone-update` builds one APK that can reach the daemon on either
route, installs it over adb, and leaves both daemons running. The same APK
works at home and away, so a network change no longer needs a rebuild.

## What the app does at startup

The app probes the daemon's port on its candidate hosts, in order:

1. `127.0.0.1`, which works when `adb reverse tcp:2718 tcp:2718` is up over
   Wi-Fi or USB.
2. The PC's tailnet address, baked in at build time with
   `-Pbssh.tailnetHost`, which works on mobile data because every remote
   request carries the paired device token.

The first host whose port answers is used; the status line then reads
`session s1 pid=… · local` or `· tailnet`. Both hosts and probe logic live in
`android/app/src/main/java/com/kevinmok/bssh/daemon/Hosts.kt`, and
`HostsTest.kt` covers order, de-duplication and fallback.

## At home on Wi-Fi

Wireless debugging on, phone and PC on the same network:

```bash
scripts/phone-update                      # auto-discovers the adb wireless service
scripts/phone-update --wireless 192.168.0.111:34029
```

Steps: reuse or connect the device, build with both hosts, `install -r`,
`adb reverse`, push the paired token, launch, and start the loopback and
tailnet daemons.

Pair once, if needed: `adb pair HOST:PAIRPORT` with the code from the phone's
Wireless debugging screen. The connect port on the main screen is a different
port from the pairing port.

## Away on mobile data

No adb route exists over mobile data, so the install cannot happen there. The
already-installed APK needs nothing from adb: it falls back to the tailnet
address. To refresh the daemons after a PC rebuild:

```bash
scripts/phone-update --no-device
```

That rebuilds, ensures the token, and starts the loopback and tailnet daemons
without touching adb. The next Wi-Fi session picks up a new APK with
`scripts/phone-update`.

## Verification

- `android/gradlew -p android :app:testDebugUnitTest` passes, including the
  five `HostsTest` cases.
- `tests/test-phone-update.py`: 17 subprocess tests over stub adb, bssh and
  tailscale bins; covers help, usage errors, both routes, the adb sequence,
  `--dry-run`, `--plain` (no glyphs), `--json` parsing, and the build's
  `-Pbssh.host` plus `-Pbssh.tailnetHost` arguments.
- Real phone, 2026-12-26: `scripts/phone-update --wireless
  192.168.0.111:34029` installed `Success`, set the reverse, pushed the token,
  and found both daemons listening (`127.0.0.1:2718`, `100.73.173.93:2718`).
- Route fallback proven on the phone: with `adb reverse` removed, a relaunch
  created `session s5 pid=4003993` in `build/bsshd-tailscale.log` while
  `build/bsshd.log` stayed unchanged, so the app used the tailnet route.

## Exit codes

`0` success, `2` usage, bad input, or more than one device, `3` a step failed
or the device wait timed out, `130` interrupted.

## Related

`scripts/pixel9-setup` remains the route-specific setup (loopback only, or the
tailnet-only `--tailscale` run with `--no-device`). `scripts/phone-update`
supersedes it for day-to-day updates because one APK carries both routes.
