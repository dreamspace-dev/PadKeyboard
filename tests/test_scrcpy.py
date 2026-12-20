"""Unit tests for ADB device detection, scrcpy argument building, and disconnect handling."""

from __future__ import annotations

import subprocess
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core.config_manager import ConfigManager, get_bundled_config_path
from core.scrcpy_manager import (
    ScrcpyError,
    ScrcpyManager,
    build_scrcpy_args,
    get_vendor_scrcpy_dir,
    parse_adb_devices,
    parse_ip_from_shell,
    validate_ip_port,
)


class FakeProc:
    def __init__(self, returncode: int | None = None, stderr: str = "") -> None:
        self.returncode = returncode
        self._stderr = stderr
        self._done = threading.Event()
        if returncode is not None:
            self._done.set()

    def poll(self) -> int | None:
        return self.returncode

    def wait(self, timeout: float | None = None) -> int:
        self._done.wait(timeout=timeout)
        return self.returncode if self.returncode is not None else 0

    def communicate(self) -> tuple[str, str]:
        return ("", self._stderr)

    def terminate(self) -> None:
        self.returncode = 0
        self._done.set()

    def kill(self) -> None:
        self.returncode = -9
        self._done.set()

    def crash(self, code: int = 1) -> None:
        self.returncode = code
        self._done.set()


class TestScrcpyManager(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.cfg = ConfigManager(
            config_path=Path(self._tmp.name) / "config.json",
            default_config_path=get_bundled_config_path(),
        )
        self.vendor_dir = get_vendor_scrcpy_dir()

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_vendor_binaries_exist(self) -> None:
        if not (self.vendor_dir / "adb.exe").exists() or not (self.vendor_dir / "scrcpy.exe").exists():
            self.skipTest("Vendor scrcpy/adb binaries not present in vendor/scrcpy-win64-v5.1 (expected on fresh clone).")
        self.assertTrue((self.vendor_dir / "adb.exe").exists())
        self.assertTrue((self.vendor_dir / "scrcpy.exe").exists())

    def test_adb_check_device_states(self) -> None:
        def make_run(devices_out: str):
            def fake_run(cmd, **_kw):
                if "devices" in cmd:
                    return subprocess.CompletedProcess(cmd, 0, stdout=devices_out, stderr="")
                return subprocess.CompletedProcess(cmd, 0, stdout="", stderr="")
            return fake_run

        # 1. No device
        mgr = ScrcpyManager(vendor_dir=self.vendor_dir, run_fn=make_run("List of devices attached\n\n"))
        with self.assertRaises(ScrcpyError) as ctx:
            mgr.check_device()
        self.assertTrue("not detected" in str(ctx.exception).lower() or "tidak terdeteksi" in str(ctx.exception).lower())

        # 2. Unauthorized
        mgr = ScrcpyManager(
            vendor_dir=self.vendor_dir,
            run_fn=make_run("List of devices attached\nR5CW12345\tunauthorized\n"),
        )
        with self.assertRaises(ScrcpyError) as ctx:
            mgr.check_device()
        self.assertTrue("not authorized" in str(ctx.exception).lower() or "belum diizinkan" in str(ctx.exception).lower())

        # 3. Offline
        mgr = ScrcpyManager(
            vendor_dir=self.vendor_dir,
            run_fn=make_run("List of devices attached\nR5CW12345\toffline\n"),
        )
        with self.assertRaises(ScrcpyError) as ctx:
            mgr.check_device()
        self.assertIn("offline", str(ctx.exception))

        # 4. Connected S23
        mgr = ScrcpyManager(
            vendor_dir=self.vendor_dir,
            run_fn=make_run("List of devices attached\nR5CW12345\tdevice product:dm1q model:SM_S911B device:dm1q\n"),
        )
        dev = mgr.check_device()
        self.assertEqual(dev.serial, "R5CW12345")
        self.assertEqual(dev.display_name, "SM S911B")

    def test_build_scrcpy_args_preserves_profile_and_mirror_presets(self) -> None:
        presets = self.cfg.data["mirror_presets"]

        naruto = self.cfg.get_profile("naruto")
        self.assertEqual(
            build_scrcpy_args(naruto, False, "sedang", presets),
            ["--no-video", "--no-audio", "-G"],
        )
        self.assertEqual(
            build_scrcpy_args(naruto, True, "tinggi", presets),
            ["--no-audio", "-G", "--max-size=1280", "--max-fps=60", "--video-bit-rate=20M"],
        )

        gamepad_only_profile = {
            "name": "Custom Gamepad Only",
            "mode": "gamepad",
            "scrcpy_args": ["--no-video", "--no-audio", "-G", "--keyboard=disabled", "--mouse=disabled"],
        }
        self.assertEqual(
            build_scrcpy_args(gamepad_only_profile, False, "sedang", presets),
            ["--no-video", "--no-audio", "-G", "--keyboard=disabled", "--mouse=disabled"],
        )

        uhid = self.cfg.get_profile("normal_kb_mouse")
        self.assertEqual(
            build_scrcpy_args(uhid, True, "tinggi", presets),
            ["--no-audio", "--keyboard=uhid", "--mouse=uhid", *presets["tinggi"]],
        )

    def test_scrcpy_immediate_failure_and_unplug_callback(self) -> None:
        def ok_run(cmd, **_kw):
            return subprocess.CompletedProcess(cmd, 0, stdout="List of devices attached\n", stderr="")

        # Immediate crash on start
        mgr_fail = ScrcpyManager(
            vendor_dir=self.vendor_dir,
            run_fn=ok_run,
            popen_fn=lambda *_a, **_kw: FakeProc(returncode=1, stderr="ERROR: Could not find any ADB device"),
        )
        with self.assertRaises(ScrcpyError) as ctx:
            mgr_fail.start(["--no-video", "--no-audio", "-G"])
        self.assertTrue("scrcpy failed to start" in str(ctx.exception).lower() or "scrcpy gagal berjalan" in str(ctx.exception).lower())

        # Running then unplugged
        proc = FakeProc(returncode=None)
        mgr_live = ScrcpyManager(
            vendor_dir=self.vendor_dir,
            run_fn=ok_run,
            popen_fn=lambda *_a, **_kw: proc,
        )
        messages: list[str] = []
        done = threading.Event()

        def on_exit(msg: str) -> None:
            messages.append(msg)
            done.set()

        mgr_live.start(["--no-video", "--no-audio", "-G"], on_unexpected_exit=on_exit)
        self.assertTrue(mgr_live.is_running)
        proc.crash(code=1)
        self.assertTrue(done.wait(timeout=2.0))
        self.assertTrue("disconnected" in messages[0].lower() or "terputus" in messages[0].lower())

    def test_parse_adb_devices_usb_wifi_and_both(self) -> None:
        both_out = (
            "List of devices attached\n"
            "R5CW12345              device product:dm1q model:SM_S911B device:dm1q transport_id:1\n"
            "192.0.2.25:5555      device product:dm1q model:SM_S911B device:dm1q transport_id:2\n"
        )
        parsed = parse_adb_devices(both_out)
        self.assertEqual(len(parsed), 2)
        self.assertEqual(parsed[0].transport, "usb")
        self.assertEqual(parsed[0].serial, "R5CW12345")
        self.assertEqual(parsed[1].transport, "wifi")
        self.assertEqual(parsed[1].serial, "192.0.2.25:5555")

        def make_run(out: str):
            def fake_run(cmd, **_kw):
                if "devices" in cmd:
                    return subprocess.CompletedProcess(cmd, 0, stdout=out, stderr="")
                return subprocess.CompletedProcess(cmd, 0, stdout="", stderr="")
            return fake_run

        # Both connected: USB mode selects USB serial, Wi-Fi mode selects Wi-Fi serial
        mgr_both = ScrcpyManager(vendor_dir=self.vendor_dir, run_fn=make_run(both_out))
        self.assertEqual(mgr_both.check_device("usb").serial, "R5CW12345")
        self.assertEqual(mgr_both.check_device("wifi").serial, "192.0.2.25:5555")

        # Only USB connected: Wi-Fi mode must refuse clearly
        usb_only = "List of devices attached\nR5CW12345\tdevice model:SM_S911B\n"
        mgr_usb = ScrcpyManager(vendor_dir=self.vendor_dir, run_fn=make_run(usb_only))
        with self.assertRaises(ScrcpyError) as ctx_wifi:
            mgr_usb.check_device("wifi")
        self.assertTrue("only usb" in str(ctx_wifi.exception).lower() or "hanya usb" in str(ctx_wifi.exception).lower())

        # Only Wi-Fi connected: USB mode must refuse clearly
        wifi_only = "List of devices attached\n192.0.2.25:5555\tdevice model:SM_S911B\n"
        mgr_wifi = ScrcpyManager(vendor_dir=self.vendor_dir, run_fn=make_run(wifi_only))
        with self.assertRaises(ScrcpyError) as ctx_usb:
            mgr_wifi.check_device("usb")
        self.assertTrue("only wi-fi" in str(ctx_usb.exception).lower() or "hanya wi-fi" in str(ctx_usb.exception).lower())

    def test_parse_ip_from_shell_and_validate_ip_port(self) -> None:
        shell_out = (
            "1: lo: <LOOPBACK,UP> mtu 65536\n"
            "    inet 127.0.0.1/8 scope host lo\n"
            "26: wlan0: <BROADCAST,MULTICAST,UP> mtu 1500\n"
            "    inet 192.0.2.42/24 brd 192.0.2.255 scope global wlan0\n"
        )
        self.assertEqual(parse_ip_from_shell(shell_out), "192.0.2.42")
        with self.assertRaises(ScrcpyError):
            parse_ip_from_shell("1: lo:\n    inet 127.0.0.1/8 scope host lo\n")

        self.assertEqual(validate_ip_port("192.0.2.10"), ("192.0.2.10", 5555))
        self.assertEqual(validate_ip_port("192.0.2.10:5556"), ("192.0.2.10", 5556))
        for bad in ("", "abc", "999.1.1.1", "192.0.2.1:abc", "192.0.2.1:70000", "192.0.2.1:5555:1"):
            with self.assertRaises(ScrcpyError):
                validate_ip_port(bad)

    def test_build_scrcpy_args_includes_serial(self) -> None:
        presets = self.cfg.data["mirror_presets"]
        naruto = self.cfg.get_profile("naruto")
        args = build_scrcpy_args(naruto, False, "sedang", presets, serial="192.0.2.25:5555")
        self.assertEqual(args, ["-s", "192.0.2.25:5555", "--no-video", "--no-audio", "-G"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
