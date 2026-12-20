"""ADB device detection (USB & Wi-Fi) and scrcpy process lifecycle manager."""

from __future__ import annotations

import ipaddress
import re
import subprocess
import sys
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable

from i18n import t

from .config_manager import get_bundled_config_path

CREATE_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
DEFAULT_ADB_PORT = 5555
ADB_TIMEOUT = 10.0

_WIFI_SERIAL_RE = re.compile(r"^\d{1,3}(?:\.\d{1,3}){3}:\d+$")
_INET_IP_RE = re.compile(r"\binet\s+(\d{1,3}(?:\.\d{1,3}){3})(?:/\d+)?")


class ScrcpyError(RuntimeError):
    """Raised when ADB or scrcpy fails with a localized user-facing message."""


@dataclass(frozen=True)
class DeviceInfo:
    serial: str
    model: str
    transport: str = "usb"  # "usb" or "wifi"
    status: str = "device"

    @property
    def display_name(self) -> str:
        return self.model or self.serial

    @property
    def ip_address(self) -> str:
        if self.transport == "wifi" and ":" in self.serial:
            return self.serial.split(":", 1)[0]
        return ""


def get_vendor_scrcpy_dir() -> Path:
    """Locate vendor/scrcpy-win64-v5.1 in dev or frozen PyInstaller builds."""
    candidates = []
    if getattr(sys, "frozen", False):
        candidates.append(Path(sys.executable).resolve().parent / "vendor" / "scrcpy-win64-v5.1")
        if hasattr(sys, "_MEIPASS"):
            candidates.append(Path(sys._MEIPASS) / "vendor" / "scrcpy-win64-v5.1")
    app_root = get_bundled_config_path().parent
    candidates.append(app_root / "vendor" / "scrcpy-win64-v5.1")

    for path in candidates:
        if (path / "scrcpy.exe").exists() and (path / "adb.exe").exists():
            return path
    return candidates[0]


def validate_ip_port(raw: str) -> tuple[str, int]:
    """Validate IP[:port] input (default port 5555) and return (ip, port)."""
    text = raw.strip()
    if not text:
        raise ScrcpyError(t("err.ip_empty"))

    if text.count(":") > 1:
        raise ScrcpyError(t("err.ip_format"))

    if ":" in text:
        ip_part, port_part = text.split(":", 1)
        ip_part = ip_part.strip()
        port_part = port_part.strip()
        if not port_part.isdigit():
            raise ScrcpyError(t("err.port_digits"))
        port = int(port_part)
        if not (1 <= port <= 65535):
            raise ScrcpyError(t("err.port_range"))
    else:
        ip_part = text
        port = DEFAULT_ADB_PORT

    try:
        addr = ipaddress.IPv4Address(ip_part)
    except ipaddress.AddressValueError as exc:
        raise ScrcpyError(t("err.ip_invalid", ip=ip_part)) from exc

    return str(addr), port


def parse_ip_from_shell(output: str) -> str:
    """Extract the phone's non-loopback IPv4 address from `adb shell ip -f inet addr show`."""
    candidates: list[str] = []
    for match in _INET_IP_RE.finditer(output):
        ip = match.group(1)
        if ip.startswith("127."):
            continue
        try:
            ipaddress.IPv4Address(ip)
            candidates.append(ip)
        except ipaddress.AddressValueError:
            continue

    if not candidates:
        raise ScrcpyError(t("err.wifi_ip_not_found"))
    return candidates[0]


def is_wifi_serial(serial: str) -> bool:
    """Return True if an ADB serial represents a TCP/IP or wireless ADB connection."""
    return bool(_WIFI_SERIAL_RE.match(serial)) or "_adb-tls-connect" in serial


def parse_adb_devices(output: str) -> list[DeviceInfo]:
    """Parse `adb devices -l` output into a list of DeviceInfo objects."""
    devices: list[DeviceInfo] = []
    for raw_line in output.splitlines():
        line = raw_line.strip()
        if not line or line.lower().startswith("list of devices"):
            continue
        parts = line.split()
        if len(parts) < 2:
            continue
        serial, status = parts[0], parts[1].lower()
        model = ""
        for token in parts[2:]:
            if token.startswith("model:"):
                model = token.split(":", 1)[1].replace("_", " ").strip()
                break
        transport = "wifi" if is_wifi_serial(serial) else "usb"
        devices.append(DeviceInfo(serial=serial, model=model, transport=transport, status=status))
    return devices


def normal_inputs_valid(inputs: dict[str, bool]) -> bool:
    return bool(inputs.get("keyboard") or inputs.get("mouse"))


def build_scrcpy_args(
    profile: dict[str, Any],
    mirror_enabled: bool,
    mirror_quality: str,
    mirror_presets: dict[str, list[str]],
    serial: str | None = None,
    normal_inputs: dict[str, bool] | None = None,
) -> list[str]:
    """Build scrcpy CLI arguments with optional `-s <serial>`, profile args, and mirror preset."""
    base_args = list(profile.get("scrcpy_args", ["--no-video", "--no-audio", "-G"]))
    if profile.get("mode") == "uhid":
        inputs = normal_inputs if normal_inputs is not None else {"keyboard": True, "mouse": True}
        base_args = [a for a in base_args if not a.startswith(("--keyboard=", "--mouse="))]
        base_args.extend("--" + key + ("=uhid" if inputs.get(key) else "=disabled")
                         for key in ("keyboard", "mouse"))
        if not mirror_enabled and "--no-video" not in base_args:
            base_args.append("--no-video")
    if profile.get("mode") not in ("gamepad", "uhid") or not mirror_enabled:
        args = base_args
    else:
        args = [arg for arg in base_args if arg not in ("--no-video", "--no-video-playback")]
        preset_args = mirror_presets.get(mirror_quality) or mirror_presets.get("sedang") or []
        for option in preset_args:
            name = option.split("=", 1)[0]
            args = [arg for arg in args if arg.split("=", 1)[0] != name]
            args.append(option)

    if serial:
        return ["-s", serial] + args
    return args


class ScrcpyManager:
    """Manages ADB device checks (USB & Wi-Fi) and the scrcpy child process."""

    def __init__(
        self,
        vendor_dir: Path | None = None,
        run_fn: Callable[..., subprocess.CompletedProcess[str]] | None = None,
        popen_fn: Callable[..., subprocess.Popen[str]] | None = None,
    ) -> None:
        self.vendor_dir = Path(vendor_dir) if vendor_dir else get_vendor_scrcpy_dir()
        self._run = run_fn or subprocess.run
        self._popen = popen_fn or subprocess.Popen

        self._proc: subprocess.Popen[str] | None = None
        self._monitor_thread: threading.Thread | None = None
        self._expected_stop = False
        self._active_args: list[str] = []
        self._active_connection_type: str = "usb"
        self._lock = threading.Lock()

    @property
    def adb_exe(self) -> Path:
        return self.vendor_dir / "adb.exe"

    @property
    def scrcpy_exe(self) -> Path:
        return self.vendor_dir / "scrcpy.exe"

    @property
    def is_running(self) -> bool:
        with self._lock:
            return self._proc is not None and self._proc.poll() is None

    @property
    def active_args(self) -> list[str]:
        with self._lock:
            return list(self._active_args)

    def _ensure_binaries(self) -> None:
        if not self.adb_exe.exists() or not self.scrcpy_exe.exists():
            raise ScrcpyError(t("err.vendor_missing"))

    def _run_adb(self, *args: str, timeout: float = ADB_TIMEOUT) -> subprocess.CompletedProcess[str]:
        self._ensure_binaries()
        effective_timeout = min(float(timeout), ADB_TIMEOUT)
        try:
            return self._run(
                [str(self.adb_exe), *args],
                cwd=str(self.vendor_dir),
                capture_output=True,
                text=True,
                timeout=effective_timeout,
                creationflags=CREATE_NO_WINDOW,
            )
        except subprocess.TimeoutExpired as exc:
            raise ScrcpyError(t("err.adb_timeout")) from exc
        except OSError as exc:
            raise ScrcpyError(t("err.adb_exec", err=exc)) from exc

    def list_devices(self) -> list[DeviceInfo]:
        """Start ADB server and return all attached devices parsed from `adb devices -l`."""
        self._run_adb("start-server", timeout=ADB_TIMEOUT)
        res = self._run_adb("devices", "-l", timeout=ADB_TIMEOUT)
        return parse_adb_devices(res.stdout)

    def get_versions(self) -> tuple[str, str]:
        """Return (scrcpy_version, adb_version) strings for diagnostics."""
        scrcpy_ver = "unknown"
        adb_ver = "unknown"
        try:
            if self.scrcpy_exe.exists():
                r1 = self._run(
                    [str(self.scrcpy_exe), "--version"],
                    cwd=str(self.vendor_dir),
                    capture_output=True,
                    text=True,
                    timeout=3.0,
                    creationflags=CREATE_NO_WINDOW,
                )
                first = (r1.stdout or "").strip().splitlines()
                if first:
                    scrcpy_ver = first[0].strip()
        except Exception:
            pass
        try:
            if self.adb_exe.exists():
                r2 = self._run(
                    [str(self.adb_exe), "version"],
                    cwd=str(self.vendor_dir),
                    capture_output=True,
                    text=True,
                    timeout=3.0,
                    creationflags=CREATE_NO_WINDOW,
                )
                first = (r2.stdout or "").strip().splitlines()
                if first:
                    adb_ver = first[0].strip()
        except Exception:
            pass
        return scrcpy_ver, adb_ver

    def check_device(self, connection_type: str = "usb") -> DeviceInfo:
        """Verify an authorized device matching connection_type ('usb' or 'wifi') is connected."""
        if connection_type not in ("usb", "wifi"):
            raise ScrcpyError(t("err.conn_type_unknown"))

        devices = self.list_devices()
        matching = [d for d in devices if d.transport == connection_type]
        other_type = "wifi" if connection_type == "usb" else "usb"
        others = [d for d in devices if d.transport == other_type and d.status == "device"]

        if not matching:
            if others:
                raise ScrcpyError(
                    t("err.usb_selected_wifi_only")
                    if connection_type == "usb"
                    else t("err.wifi_selected_usb_only")
                )
            raise ScrcpyError(
                t("err.usb_not_detected")
                if connection_type == "usb"
                else t("err.wifi_not_detected")
            )

        for dev in matching:
            if dev.status == "unauthorized":
                raise ScrcpyError(t("err.adb_unauthorized"))
            if dev.status == "offline":
                raise ScrcpyError(
                    t("err.wifi_offline") if connection_type == "wifi" else t("err.usb_offline")
                )
            if dev.status == "device":
                model = dev.model
                if not model:
                    prop = self._run_adb("-s", dev.serial, "shell", "getprop", "ro.product.model", timeout=5.0)
                    model = prop.stdout.strip()
                return DeviceInfo(
                    serial=dev.serial,
                    model=model or dev.serial,
                    transport=dev.transport,
                    status=dev.status,
                )

        raise ScrcpyError(t("err.adb_not_ready"))

    def get_wifi_ip(self, usb_serial: str) -> str:
        """Query the phone's Wi-Fi IPv4 address over an active USB ADB connection."""
        res = self._run_adb("-s", usb_serial, "shell", "ip", "-f", "inet", "addr", "show", "wlan0", timeout=8.0)
        try:
            return parse_ip_from_shell(res.stdout)
        except ScrcpyError:
            res_all = self._run_adb("-s", usb_serial, "shell", "ip", "-f", "inet", "addr", "show", timeout=8.0)
            return parse_ip_from_shell(res_all.stdout)

    def enable_wifi_from_usb(self) -> tuple[str, DeviceInfo]:
        """Enable ADB TCP/IP 5555 on a USB-connected phone and connect over Wi-Fi."""
        usb_dev = self.check_device("usb")
        ip = self.get_wifi_ip(usb_dev.serial)

        tcp_res = self._run_adb("-s", usb_dev.serial, "tcpip", str(DEFAULT_ADB_PORT), timeout=ADB_TIMEOUT)
        combined = f"{tcp_res.stdout}\n{tcp_res.stderr}".lower()
        if tcp_res.returncode != 0 or "error" in combined:
            raise ScrcpyError(t("err.tcpip_failed"))

        target = f"{ip}:{DEFAULT_ADB_PORT}"
        time.sleep(0.8)
        wifi_dev = self.connect_wifi(target)
        return target, wifi_dev

    def connect_wifi(self, ip_port_str: str) -> DeviceInfo:
        """Connect to a phone over ADB Wi-Fi using IP[:port]."""
        ip, port = validate_ip_port(ip_port_str)
        target = f"{ip}:{port}"
        self._run_adb("start-server", timeout=ADB_TIMEOUT)
        res = self._run_adb("connect", target, timeout=ADB_TIMEOUT)
        out = f"{res.stdout}\n{res.stderr}".lower()

        if any(err in out for err in ("failed to connect", "cannot connect", "unable to connect", "refused", "timed out")):
            raise ScrcpyError(t("err.wifi_connect_failed", target=target))

        devices = [d for d in self.list_devices() if d.serial == target]
        if not devices:
            raise ScrcpyError(t("err.wifi_no_response", target=target))
        dev = devices[0]
        if dev.status == "unauthorized":
            raise ScrcpyError(t("err.wifi_unauthorized"))
        if dev.status == "offline":
            raise ScrcpyError(t("err.wifi_target_offline", target=target))
        model = dev.model
        if not model:
            prop = self._run_adb("-s", dev.serial, "shell", "getprop", "ro.product.model", timeout=5.0)
            model = prop.stdout.strip()
        return DeviceInfo(serial=dev.serial, model=model or dev.serial, transport="wifi", status="device")

    def disconnect_wifi(self, ip_port_str: str | None = None) -> None:
        """Disconnect an ADB Wi-Fi device (or all Wi-Fi devices if unspecified)."""
        if ip_port_str and ip_port_str.strip():
            ip, port = validate_ip_port(ip_port_str)
            self._run_adb("disconnect", f"{ip}:{port}", timeout=6.0)
        else:
            self._run_adb("disconnect", timeout=6.0)

    def start(
        self,
        args: list[str],
        connection_type: str = "usb",
        on_unexpected_exit: Callable[[str], None] | None = None,
    ) -> None:
        """Launch scrcpy with the given arguments and monitor for disconnects."""
        self._ensure_binaries()
        self.stop()

        with self._lock:
            self._expected_stop = False
            self._active_args = list(args)
            self._active_connection_type = connection_type
            try:
                self._proc = self._popen(
                    [str(self.scrcpy_exe), *args],
                    cwd=str(self.vendor_dir),
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    text=True,
                    creationflags=CREATE_NO_WINDOW,
                )
            except OSError as exc:
                self._proc = None
                raise ScrcpyError(t("err.scrcpy_exec", err=exc)) from exc

        time.sleep(0.4)
        with self._lock:
            proc = self._proc
        if proc is not None and proc.poll() is not None:
            _, stderr = proc.communicate()
            with self._lock:
                self._proc = None
            err_detail = (stderr or "").strip().splitlines()[-1] if (stderr or "").strip() else f"code {proc.returncode}"
            raise ScrcpyError(t("err.scrcpy_crashed", detail=err_detail, conn=connection_type.upper()))

        self._monitor_thread = threading.Thread(
            target=self._monitor_process,
            args=(proc, connection_type, on_unexpected_exit),
            daemon=True,
            name="ScrcpyMonitor",
        )
        self._monitor_thread.start()

    def _monitor_process(
        self,
        proc: subprocess.Popen[str] | None,
        connection_type: str,
        on_unexpected_exit: Callable[[str], None] | None,
    ) -> None:
        if proc is None:
            return
        returncode = proc.wait()
        with self._lock:
            expected = self._expected_stop or self._proc is not proc
            if self._proc is proc:
                self._proc = None

        if expected or on_unexpected_exit is None:
            return

        try:
            self.check_device(connection_type)
            if returncode == 0:
                msg = t("err.scrcpy_closed")
            else:
                msg = t("err.scrcpy_unexpected", code=returncode)
        except ScrcpyError:
            msg = t("err.wifi_dropped") if connection_type == "wifi" else t("err.usb_dropped")

        try:
            on_unexpected_exit(msg)
        except Exception:
            pass

    def stop(self) -> None:
        """Terminate the running scrcpy process cleanly."""
        with self._lock:
            self._expected_stop = True
            proc = self._proc
            self._proc = None
            self._active_args = []

        if proc is not None and proc.poll() is None:
            try:
                proc.terminate()
                proc.wait(timeout=2.0)
            except Exception:
                try:
                    proc.kill()
                except Exception:
                    pass
