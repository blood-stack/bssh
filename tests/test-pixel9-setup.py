#!/usr/bin/env python3
"""Subprocess tests for scripts/pixel9-setup, driven by stub adb, bssh and tailscale.

The stubs stand in for real platform-tools, the bssh binary and Tailscale so
detection, both data routes, the step order and the exit codes are checked
without hardware. Run:

    tests/test-pixel9-setup.py
"""

from __future__ import annotations

import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "scripts" / "pixel9-setup"
APK = ROOT / "android/app/build/outputs/apk/debug/app-debug.apk"

ADB_STUB = r"""#!/usr/bin/env bash
printf '%s\n' "$*" >> "$STUB_LOG"
if [ -n "${STUB_FAIL:-}" ] && printf '%s' "$*" | grep -q "$STUB_FAIL"; then
  exit 1
fi
if [ "$1" = "devices" ]; then
  printf 'List of devices attached\n'
  cat "$STUB_STATE"
  exit 0
fi
if [ "$1" = "connect" ]; then
  printf 'connected to %s\n' "$2"
  exit 0
fi
if [ "$1" = "-s" ] && [ "$2" = "${STUB_SERIAL:-pixel9}" ]; then
  shift 2
  case "$1" in
    shell)
      shift
      case "$*" in
        "getprop ro.product.model") printf '%s\n' "${STUB_MODEL:-Pixel 9}"; exit 0 ;;
        *"> files/device.token"*) cat > "${STUB_TOKEN:-/dev/null}"; exit 0 ;;
        *"cat files/device.token"*) cat "${STUB_TOKEN:-/dev/null}"; exit 0 ;;
      esac
      exit 0 ;;
    install | reverse) exit 0 ;;
  esac
fi
exit 1
"""

BSSH_STUB = r"""#!/usr/bin/env bash
if [ "$1" = "pair" ]; then
  shift
  name=pixel9
  cfg=""
  while [ $# -gt 0 ]; do
    case "$1" in
      --name) name=$2; shift 2 ;;
      --config) cfg=$2; shift 2 ;;
      *) shift ;;
    esac
  done
  dir=$(dirname "$cfg")
  mkdir -p "$dir/devices"
  token="$dir/devices/$name.token"
  printf '%064d\n' 0 > "$token"
  chmod 600 "$token"
  printf '%s\n' "$token"
  exit 0
fi
exit 0
"""

TAILSCALE_STUB = r"""#!/usr/bin/env bash
if [ "$1" = "ip" ] && [ -n "${STUB_TAILNET_IP:-}" ]; then
  printf '%s\n' "$STUB_TAILNET_IP"
fi
exit 0
"""


class Pixel9SetupTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        for name, body in (
            ("adb", ADB_STUB),
            ("bssh", BSSH_STUB),
            ("tailscale", TAILSCALE_STUB),
        ):
            path = self.dir / name
            path.write_text(body)
            path.chmod(0o755)
        self.stub_adb = self.dir / "adb"
        self.stub_bssh = self.dir / "bssh"
        self.log = self.dir / "adb.log"
        self.state = self.dir / "state"
        self.phone_token = self.dir / "phone.token"
        self.config = self.dir / "config.toml"
        self.state.write_text("")
        self.phone_token.write_text("")
        self.env = {
            **os.environ,
            "ADB": str(self.stub_adb),
            "BSSH_BIN": str(self.stub_bssh),
            "BSSH_APK": str(APK),
            "TAILSCALE_BIN": str(self.dir / "tailscale"),
            "STUB_LOG": str(self.log),
            "STUB_STATE": str(self.state),
            "STUB_TOKEN": str(self.phone_token),
            "STUB_TAILNET_IP": "tailnet.test",
        }
        self.env.pop("CLI_PLAIN", None)
        self.env.pop("BSSH_CONFIG", None)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def run_script(self, *args: str, timeout: int = 30) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [str(SCRIPT), *args, "--config", str(self.config)],
            capture_output=True,
            text=True,
            env=self.env,
            timeout=timeout,
        )

    def one_device(self, model: str = "Pixel 9", serial: str = "pixel9") -> None:
        self.state.write_text(f"{serial}\tdevice\n")
        self.env["STUB_SERIAL"] = serial
        self.env["STUB_MODEL"] = model

    def adb_calls(self) -> str:
        return self.log.read_text()

    # Usage and help ---------------------------------------------------------

    def test_help_exits_zero(self) -> None:
        result = self.run_script("--help")
        self.assertEqual(result.returncode, 0)
        self.assertIn("usage: scripts/pixel9-setup", result.stdout)
        self.assertIn("--tailscale", result.stdout)
        self.assertIn("--wireless", result.stdout)

    def test_unknown_flag_exits_two(self) -> None:
        result = self.run_script("--bogus")
        self.assertEqual(result.returncode, 2)
        self.assertIn("--bogus", result.stderr)

    def test_bad_timeout_exits_two(self) -> None:
        result = self.run_script("--timeout", "soon")
        self.assertEqual(result.returncode, 2)
        self.assertIn("--timeout", result.stderr)

    def test_bad_wireless_exits_two(self) -> None:
        result = self.run_script("--wireless", "127.0.0.1")
        self.assertEqual(result.returncode, 2)
        self.assertIn("--wireless", result.stderr)

    def test_no_device_without_tailscale_exits_two(self) -> None:
        result = self.run_script("--no-device")
        self.assertEqual(result.returncode, 2)
        self.assertIn("--tailscale", result.stderr)

    def test_missing_adb_path_exits_two(self) -> None:
        self.env["ADB"] = str(self.dir / "not-adb")
        result = self.run_script("--timeout", "1")
        self.assertEqual(result.returncode, 2)
        self.assertIn("adb not found", result.stderr)

    # Detection --------------------------------------------------------------

    def test_no_device_times_out_with_three(self) -> None:
        result = self.run_script("--plain", "--timeout", "2", timeout=10)
        self.assertEqual(result.returncode, 3)
        self.assertIn("no device attached", result.stderr)

    def test_unauthorized_reports_and_times_out(self) -> None:
        self.state.write_text("pixel9\tunauthorized\n")
        result = self.run_script("--plain", "--timeout", "2", timeout=10)
        self.assertEqual(result.returncode, 3)
        self.assertIn("accept the USB debugging prompt", result.stderr)

    def test_two_devices_exits_two(self) -> None:
        self.state.write_text("pixel9\tdevice\nother\tdevice\n")
        result = self.run_script("--plain", "--timeout", "5")
        self.assertEqual(result.returncode, 2)
        self.assertIn("more than one device", result.stderr)

    def test_non_pixel_exits_two(self) -> None:
        self.one_device("SM-S911B")
        result = self.run_script("--plain", "--timeout", "5")
        self.assertEqual(result.returncode, 2)
        self.assertIn("SM-S911B", result.stderr)

    def test_non_pixel_json_failure_parses(self) -> None:
        self.one_device("SM-S911B")
        result = self.run_script("--json", "--timeout", "5")
        self.assertEqual(result.returncode, 2)
        payload = json.loads(result.stdout.strip().splitlines()[-1])
        self.assertFalse(payload["ok"])
        self.assertIn("SM-S911B", payload["error"])

    def test_any_accepts_other_device(self) -> None:
        self.one_device("SM-S911B")
        result = self.run_script("--plain", "--any", "--dry-run", "--timeout", "5")
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_serial_filter_picks_the_named_device(self) -> None:
        self.state.write_text("pixel9\tdevice\nother\tdevice\n")
        self.env["STUB_MODEL"] = "Pixel 9"
        result = self.run_script(
            "--plain", "--serial", "pixel9", "--dry-run", "--timeout", "5"
        )
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_wireless_dry_run_connects_and_filters(self) -> None:
        self.one_device(serial="phone.test:5555")
        result = self.run_script(
            "--plain", "--dry-run", "--wireless", "phone.test:5555", "--timeout", "5"
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("connect phone.test:5555", result.stderr)
        self.assertIn("wireless adb", result.stdout)
        self.assertIn("reverse tcp:2718 tcp:2718", result.stderr)

    def test_wireless_connect_failure_exits_three(self) -> None:
        self.env["STUB_FAIL"] = "connect"
        result = self.run_script("--plain", "--wireless", "phone.test:5555", "--timeout", "5")
        self.assertEqual(result.returncode, 3)
        self.assertIn("adb connect", result.stderr)

    # Loopback route ---------------------------------------------------------

    def test_dry_run_is_plain_and_ordered(self) -> None:
        self.one_device()
        result = self.run_script("--plain", "--dry-run", "--timeout", "5")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIsNone(
            next((c for c in result.stdout + result.stderr if ord(c) > 127), None),
            "plain output must be ASCII only",
        )
        self.assertIn("-Pbssh.host=127.0.0.1 :app:assembleDebug", result.stderr)
        self.assertIn("install -r", result.stderr)
        self.assertIn("reverse tcp:2718 tcp:2718", result.stderr)
        self.assertIn("am start -n com.kevinmok.bssh/.MainActivity", result.stderr)
        calls = self.adb_calls()
        self.assertNotIn("install", calls)
        self.assertNotIn("reverse", calls)
        self.assertNotIn("am start", calls)

    def test_dry_run_json_parses(self) -> None:
        self.one_device()
        result = self.run_script("--json", "--dry-run", "--timeout", "5")
        self.assertEqual(result.returncode, 0, result.stderr)
        payload = json.loads(result.stdout.strip().splitlines()[-1])
        self.assertTrue(payload["ok"])
        self.assertEqual(payload["route"], "loopback")
        self.assertEqual(payload["transport"], "usb")
        self.assertEqual(payload["device"], "pixel9")
        self.assertEqual(payload["model"], "Pixel 9")
        names = [step["name"] for step in payload["steps"]]
        self.assertEqual(names, ["daemon", "build", "install", "reverse", "launch"])

    def test_runs_the_real_steps_against_the_stub(self) -> None:
        if not APK.is_file():
            self.skipTest("no debug APK; run scripts/check-android --build first")
        self.one_device()
        result = self.run_script(
            "--plain", "--no-build", "--no-daemon", "--timeout", "5"
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        calls = self.adb_calls()
        self.assertIn("install -r", calls)
        self.assertIn("reverse tcp:2718 tcp:2718", calls)
        self.assertIn("shell am start -n com.kevinmok.bssh/.MainActivity", calls)
        self.assertIn("Pixel 9 ready", result.stdout)

    def test_install_failure_exits_three(self) -> None:
        self.one_device()
        self.env["STUB_FAIL"] = "install"
        result = self.run_script(
            "--plain", "--no-build", "--no-daemon", "--timeout", "5"
        )
        self.assertEqual(result.returncode, 3)
        self.assertIn("FAIL install failed", result.stderr)

    def test_missing_apk_exits_two(self) -> None:
        self.one_device()
        self.env["BSSH_APK"] = str(self.dir / "missing.apk")
        result = self.run_script(
            "--plain", "--no-build", "--no-daemon", "--timeout", "5"
        )
        self.assertEqual(result.returncode, 2)
        self.assertIn("missing.apk", result.stderr)

    def test_quiet_keeps_output_clean(self) -> None:
        self.one_device()
        result = self.run_script("--quiet", "--dry-run", "--timeout", "5")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, "")
        self.assertEqual(result.stderr, "")

    # Tailscale route --------------------------------------------------------

    def test_tailscale_dry_run(self) -> None:
        self.one_device()
        result = self.run_script("--plain", "--dry-run", "--tailscale", "--timeout", "5")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("-Pbssh.host=tailnet.test :app:assembleDebug", result.stderr)
        self.assertIn("--listen tailnet.test:2718", result.stderr)
        self.assertIn("would pair pixel9", result.stderr)
        self.assertNotIn("reverse tcp:2718", result.stderr)
        self.assertIn("tailscale route, usb adb", result.stdout)

    def test_tailscale_pairs_pushes_and_launches(self) -> None:
        if not APK.is_file():
            self.skipTest("no debug APK; run scripts/check-android --build first")
        self.one_device()
        result = self.run_script(
            "--plain", "--no-build", "--no-daemon", "--tailscale", "--timeout", "5"
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        token = self.dir / "devices" / "pixel9.token"
        self.assertTrue(token.is_file())
        self.assertEqual(self.phone_token.read_text(), token.read_text())
        calls = self.adb_calls()
        self.assertIn("install -r", calls)
        self.assertIn("device.token", calls)
        self.assertIn("am start", calls)
        self.assertNotIn("reverse", calls)
        self.assertIn("ready on Tailscale", result.stdout)

    def test_tailscale_no_device_dry_run(self) -> None:
        result = self.run_script("--plain", "--dry-run", "--tailscale", "--no-device")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("--listen tailnet.test:2718", result.stderr)
        self.assertNotIn("no device attached", result.stderr)
        self.assertIn("dry run complete (tailscale route", result.stdout)

    def test_tailscale_without_address_exits_two(self) -> None:
        self.env["STUB_TAILNET_IP"] = ""
        result = self.run_script("--plain", "--dry-run", "--tailscale", "--timeout", "5")
        self.assertEqual(result.returncode, 2)
        self.assertIn("printed no address", result.stderr)


if __name__ == "__main__":
    unittest.main(verbosity=2)
