#!/usr/bin/env python3
"""Subprocess tests for scripts/pixel9-setup, driven by a stub adb.

The stub stands in for real platform-tools so the detection loop, the device
filter and the step order are checked without hardware. Run:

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

STUB = r"""#!/usr/bin/env bash
printf '%s\n' "$*" >> "$STUB_LOG"
count_file="$STUB_LOG.calls"
if [ "$1" = "devices" ]; then
  printf 'List of devices attached\n'
  n=$(cat "$count_file" 2>/dev/null || echo 0)
  n=$((n + 1))
  printf '%s' "$n" > "$count_file"
  if [ -n "${STUB_AFTER:-}" ] && [ "$n" -ge "$STUB_AFTER" ]; then
    cat "$STUB_STATE_AFTER"
  else
    cat "$STUB_STATE"
  fi
  exit 0
fi
if [ "$1" = "-s" ] && [ "$2" = "${STUB_SERIAL:-pixel9}" ]; then
  shift 2
  case "$1" in
    shell)
      shift
      if [ "$1" = "getprop" ]; then printf '%s\n' "${STUB_MODEL:-Pixel 9}"; exit 0; fi
      exit 0 ;;
    install | reverse) exit 0 ;;
  esac
fi
exit 1
"""


class Pixel9SetupTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.stub = self.dir / "adb"
        self.stub.write_text(STUB)
        self.stub.chmod(0o755)
        self.log = self.dir / "adb.log"
        self.state = self.dir / "state"
        self.state_after = self.dir / "after"
        self.state.write_text("")
        self.state_after.write_text("")
        self.env = {
            **os.environ,
            "ADB": str(self.stub),
            "BSSH_BIN": "/bin/true",
            "STUB_LOG": str(self.log),
            "STUB_STATE": str(self.state),
            "STUB_STATE_AFTER": str(self.state_after),
        }
        self.env.pop("CLI_PLAIN", None)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def run_script(self, *args: str, timeout: int = 30) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [str(SCRIPT), *args],
            capture_output=True,
            text=True,
            env=self.env,
            timeout=timeout,
        )

    def one_device(self, model: str = "Pixel 9") -> None:
        self.state.write_text("pixel9\tdevice\n")
        self.env["STUB_MODEL"] = model

    def test_help_exits_zero(self) -> None:
        result = self.run_script("--help")
        self.assertEqual(result.returncode, 0)
        self.assertIn("usage: scripts/pixel9-setup", result.stdout)

    def test_unknown_flag_exits_two(self) -> None:
        result = self.run_script("--bogus")
        self.assertEqual(result.returncode, 2)
        self.assertIn("--bogus", result.stderr)

    def test_bad_timeout_exits_two(self) -> None:
        result = self.run_script("--timeout", "soon")
        self.assertEqual(result.returncode, 2)
        self.assertIn("--timeout", result.stderr)

    def test_missing_adb_path_exits_two(self) -> None:
        self.env["ADB"] = str(self.dir / "not-adb")
        result = self.run_script("--timeout", "1")
        self.assertEqual(result.returncode, 2)
        self.assertIn("adb not found", result.stderr)

    def test_no_device_times_out(self) -> None:
        result = self.run_script("--plain", "--timeout", "2", timeout=10)
        self.assertEqual(result.returncode, 1)
        self.assertIn("no device attached", result.stderr)

    def test_unauthorized_then_ready(self) -> None:
        self.state.write_text("pixel9\tunauthorized\n")
        self.state_after.write_text("pixel9\tdevice\n")
        self.env["STUB_AFTER"] = "3"
        self.env["STUB_MODEL"] = "Pixel 9"
        result = self.run_script("--plain", "--dry-run", "--timeout", "10")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("accept the USB debugging prompt", result.stderr)
        self.assertIn("dry run complete for pixel9 (Pixel 9)", result.stdout)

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

    def test_any_accepts_other_device(self) -> None:
        self.one_device("SM-S911B")
        result = self.run_script("--plain", "--any", "--dry-run", "--timeout", "5")
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_serial_filter_waits_for_the_named_device(self) -> None:
        self.one_device()
        env_serial = "other"
        self.env["STUB_SERIAL"] = "pixel9"
        result = self.run_script(
            "--plain", "--serial", env_serial, "--timeout", "2", timeout=10
        )
        self.assertEqual(result.returncode, 1)
        self.assertIn("waiting for other", result.stderr)

    def test_dry_run_is_plain_and_ordered(self) -> None:
        self.one_device()
        result = self.run_script("--plain", "--dry-run", "--timeout", "5")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIsNone(
            next((c for c in result.stdout + result.stderr if ord(c) > 127), None),
            "plain output must be ASCII only",
        )
        self.assertIn("android/gradlew -p android :app:assembleDebug", result.stderr)
        self.assertIn("install -r", result.stderr)
        self.assertIn("reverse tcp:2718 tcp:2718", result.stderr)
        self.assertIn("am start -n com.kevinmok.bssh/.MainActivity", result.stderr)
        calls = self.log.read_text()
        self.assertNotIn("install", calls)
        self.assertNotIn("reverse", calls)
        self.assertNotIn("am start", calls)

    def test_dry_run_json_parses(self) -> None:
        self.one_device()
        result = self.run_script("--json", "--dry-run", "--timeout", "5")
        self.assertEqual(result.returncode, 0, result.stderr)
        payload = json.loads(result.stdout.strip().splitlines()[-1])
        self.assertTrue(payload["ok"])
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
        calls = self.log.read_text()
        self.assertIn("install -r", calls)
        self.assertIn("reverse tcp:2718 tcp:2718", calls)
        self.assertIn("shell am start -n com.kevinmok.bssh/.MainActivity", calls)
        self.assertIn("Pixel 9 ready", result.stdout)

    def test_quiet_keeps_stdout_clean(self) -> None:
        self.one_device()
        result = self.run_script("--quiet", "--dry-run", "--timeout", "5")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, "")
        self.assertEqual(result.stderr, "")


if __name__ == "__main__":
    unittest.main(verbosity=2)
