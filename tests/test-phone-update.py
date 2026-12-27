#!/usr/bin/env python3
"""Subprocess tests for scripts/phone-update, driven by stub adb, bssh and tailscale.

The stubs stand in for platform-tools, the daemon binary and Tailscale, so the
dual-route build, the adb update sequence, the daemons, the output modes and the
exit codes are checked without hardware or Gradle. Run:

    tests/test-phone-update.py
"""

from __future__ import annotations

import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "scripts" / "phone-update"

ADB_STUB = r"""#!/usr/bin/env bash
printf '%s\n' "$*" >> "$STUB_LOG"
if [ "$1" = "devices" ]; then
  printf 'List of devices attached\n'
  cat "$STUB_STATE"
  exit 0
fi
if [ "$1" = "connect" ]; then
  printf 'connected to %s\n' "$2"
  exit 0
fi
if [ "$1" = "mdns" ]; then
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


class PhoneUpdateTest(unittest.TestCase):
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
        self.log = self.dir / "adb.log"
        self.state = self.dir / "state"
        self.phone_token = self.dir / "phone.token"
        self.config = self.dir / "config.toml"
        self.apk = self.dir / "app-debug.apk"
        self.state.write_text("")
        self.phone_token.write_text("")
        self.apk.write_text("apk")
        self.env = {
            **os.environ,
            "ADB": str(self.dir / "adb"),
            "BSSH_BIN": str(self.dir / "bssh"),
            "BSSH_APK": str(self.apk),
            "TAILSCALE_BIN": str(self.dir / "tailscale"),
            "STUB_LOG": str(self.log),
            "STUB_STATE": str(self.state),
            "STUB_TOKEN": str(self.phone_token),
            "STUB_TAILNET_IP": "100.64.1.2",
        }
        self.env.pop("CLI_PLAIN", None)
        self.env.pop("BSSH_CONFIG", None)
        # A paired token so no pairing run is needed.
        token = self.dir / "devices" / "pixel9.token"
        token.parent.mkdir(parents=True, exist_ok=True)
        token.write_text("0" * 64 + "\n")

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
        return self.log.read_text() if self.log.exists() else ""

    # Usage and help ---------------------------------------------------------

    def test_help_exits_zero(self) -> None:
        result = self.run_script("--help")
        self.assertEqual(result.returncode, 0)
        self.assertIn("usage: scripts/phone-update", result.stdout)
        self.assertIn("--no-device", result.stdout)

    def test_unknown_flag_exits_two(self) -> None:
        result = self.run_script("--bogus")
        self.assertEqual(result.returncode, 2)
        self.assertIn("--bogus", result.stderr)

    def test_bad_wireless_exits_two(self) -> None:
        result = self.run_script("--wireless", "127.0.0.1")
        self.assertEqual(result.returncode, 2)
        self.assertIn("--wireless", result.stderr)

    def test_bad_serve_port_exits_two(self) -> None:
        result = self.run_script("--serve-port", "eighty")
        self.assertEqual(result.returncode, 2)
        self.assertIn("--serve-port", result.stderr)

    def test_bad_timeout_exits_two(self) -> None:
        result = self.run_script("--timeout", "soon")
        self.assertEqual(result.returncode, 2)
        self.assertIn("--timeout", result.stderr)

    def test_missing_adb_exits_two(self) -> None:
        self.env["ADB"] = str(self.dir / "no-adb")
        result = self.run_script("--plain", "--timeout", "1")
        self.assertEqual(result.returncode, 2)
        self.assertIn("adb not found", result.stderr)

    # No-device route --------------------------------------------------------

    def test_no_device_builds_both_hosts(self) -> None:
        result = self.run_script("--no-device", "--no-build", "--no-daemon", "--plain")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotIn("adb", self.adb_calls())

    def test_build_passes_both_hosts(self) -> None:
        gradlew = self.dir / "gradlew"
        gradlew.write_text('#!/usr/bin/env bash\nprintf \'%s\\n\' "$*" >> "$STUB_GRADLE_LOG"\n')
        gradlew.chmod(0o755)
        gradle_log = self.dir / "gradle.log"
        self.env["GRADLEW"] = str(gradlew)
        self.env["STUB_GRADLE_LOG"] = str(gradle_log)
        result = self.run_script("--no-device", "--no-daemon", "--plain")
        self.assertEqual(result.returncode, 0, result.stderr)
        args = gradle_log.read_text()
        self.assertIn("-Pbssh.host=127.0.0.1", args)
        self.assertIn("-Pbssh.tailnetHost=100.64.1.2", args)
        self.assertIn(":app:assembleDebug", args)

    def test_no_device_does_not_need_adb(self) -> None:
        self.env["ADB"] = str(self.dir / "no-adb")
        result = self.run_script("--no-device", "--no-build", "--no-daemon", "--plain")
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_no_device_json_parses(self) -> None:
        result = self.run_script("--no-device", "--no-build", "--no-daemon", "--json")
        self.assertEqual(result.returncode, 0, result.stderr)
        payload = json.loads(result.stdout.strip().splitlines()[-1])
        self.assertTrue(payload["ok"])
        self.assertEqual(payload["tailnet"], "100.64.1.2")

    # APK serving ------------------------------------------------------------

    def test_serve_dry_run_reports_url(self) -> None:
        result = self.run_script(
            "--no-device", "--no-build", "--no-daemon", "--serve", "--dry-run", "--json",
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        payload = json.loads(result.stdout.strip().splitlines()[-1])
        self.assertEqual(payload["apk_url"], "http://100.64.1.2:8080/app-debug.apk")

    def test_serve_reuses_a_listening_port(self) -> None:
        import socket

        server = socket.socket()
        server.bind(("127.0.0.1", 0))
        server.listen(1)
        port = server.getsockname()[1]
        self.env["STUB_TAILNET_IP"] = "127.0.0.1"
        try:
            result = self.run_script(
                "--no-device", "--no-build", "--no-daemon",
                "--serve", "--serve-port", str(port), "--json",
            )
        finally:
            server.close()
        self.assertEqual(result.returncode, 0, result.stderr)
        payload = json.loads(result.stdout.strip().splitlines()[-1])
        self.assertEqual(payload["apk_url"], f"http://127.0.0.1:{port}/app-debug.apk")

    # Device route -----------------------------------------------------------

    def test_device_update_sequence(self) -> None:
        self.one_device()
        result = self.run_script("--no-build", "--no-daemon", "--plain")
        self.assertEqual(result.returncode, 0, result.stderr)
        calls = self.adb_calls()
        self.assertIn("install -r", calls)
        self.assertIn("reverse tcp:2718 tcp:2718", calls)
        self.assertIn("files/device.token", calls)
        self.assertIn("am start -n com.kevinmok.bssh/.MainActivity", calls)

    def test_device_json_parses(self) -> None:
        self.one_device()
        result = self.run_script("--no-build", "--no-daemon", "--json")
        self.assertEqual(result.returncode, 0, result.stderr)
        payload = json.loads(result.stdout.strip().splitlines()[-1])
        self.assertTrue(payload["ok"])
        self.assertEqual(payload["device"], "pixel9")
        names = [step["name"] for step in payload["steps"]]
        self.assertIn("token-push", names)

    def test_plain_output_has_no_emoji(self) -> None:
        self.one_device()
        result = self.run_script("--no-build", "--no-daemon", "--plain")
        self.assertEqual(result.returncode, 0, result.stderr)
        glyphs = ["✅", "⚠️", "❌", "🔧"]
        for glyph in glyphs:
            self.assertNotIn(glyph, result.stdout + result.stderr)

    def test_wireless_connects_first(self) -> None:
        self.one_device()
        result = self.run_script(
            "--wireless", "192.168.0.111:34029",
            "--no-build", "--no-daemon", "--plain",
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(self.adb_calls().startswith("connect 192.168.0.111:34029"))

    def test_non_pixel_exits_two(self) -> None:
        self.one_device("SM-S911B")
        result = self.run_script("--no-build", "--no-daemon", "--plain", "--timeout", "2")
        self.assertEqual(result.returncode, 2)
        self.assertIn("SM-S911B", result.stderr)

    def test_two_devices_exits_two(self) -> None:
        self.state.write_text("pixel9\tdevice\nother\tdevice\n")
        result = self.run_script("--no-build", "--no-daemon", "--plain")
        self.assertEqual(result.returncode, 2)
        self.assertIn("more than one device", result.stderr)

    def test_no_device_with_outstanding_work_times_out(self) -> None:
        result = self.run_script("--no-build", "--no-daemon", "--plain", "--timeout", "2", timeout=10)
        self.assertEqual(result.returncode, 3)
        self.assertIn("no device attached", result.stderr)

    def test_dry_run_makes_no_adb_change(self) -> None:
        self.one_device()
        result = self.run_script("--no-build", "--no-daemon", "--plain", "--dry-run")
        self.assertEqual(result.returncode, 0, result.stderr)
        calls = self.adb_calls()
        self.assertNotIn("install -r", calls)
        self.assertNotIn("am start", calls)


if __name__ == "__main__":
    unittest.main()
