"""Load, migrate, validate, merge, and atomically save PadKeyboard configuration."""

from __future__ import annotations

import copy
import json
import os
import re
import shutil
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Any

from i18n import t

CONFIG_VERSION = 5
BUILTIN_PROFILE_IDS = frozenset({"naruto", "pes2018", "normal_kb_mouse"})
OVERRIDE_FIELDS = ("buttons", "left_stick", "right_stick", "combos", "labels")
INVALID_NAME_CHARS = set('<>:"/\\|?*')
MAX_GAME_NAME_LENGTH = 30
MAX_LABEL_LENGTH = 24
RESERVED_KEYS = frozenset({"f11", "f12"})

STANDARD_BUTTONS = (
    "A",
    "B",
    "X",
    "Y",
    "LB",
    "RB",
    "LT",
    "RT",
    "LS",
    "RS",
    "START",
    "BACK",
    "DPAD_UP",
    "DPAD_DOWN",
    "DPAD_LEFT",
    "DPAD_RIGHT",
)

CONNECTION_MODES: dict[str, list[str]] = {
    "gamepad_only": ["--no-video", "--no-audio", "-G", "--keyboard=disabled", "--mouse=disabled"],
    "standard": ["--no-video", "--no-audio", "-G"],
}


class ConfigError(ValueError):
    """Raised when configuration or profile validation fails."""


def get_bundled_config_path() -> Path:
    """Return read-only bundled default config.json path (works in dev and PyInstaller)."""
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        return Path(sys._MEIPASS) / "config.json"
    return Path(__file__).resolve().parent.parent / "config.json"


def get_user_config_path() -> Path:
    """Return writable per-user config path in %APPDATA%\\PadKeyboard\\config.json."""
    appdata = os.environ.get("APPDATA")
    base = Path(appdata) if appdata else (Path.home() / "AppData" / "Roaming")
    return base / "PadKeyboard" / "config.json"


def count_mapped_keys(profile: dict[str, Any]) -> int:
    """Count how many button, stick direction, and combo targets have a key assigned."""
    if profile.get("mode") != "gamepad":
        return 0
    total = 0
    for keys in profile.get("buttons", {}).values():
        if normalize_keys(keys):
            total += 1
    for stick_name in ("left_stick", "right_stick"):
        for keys in profile.get(stick_name, {}).values():
            if normalize_keys(keys):
                total += 1
    for combo in profile.get("combos", []):
        if str(combo.get("key", "")).strip():
            total += 1
    return total


def has_any_mapping(profile: dict[str, Any]) -> bool:
    """Return True if a gamepad profile has at least one mapped button, stick, or combo."""
    if profile.get("mode") != "gamepad":
        return True
    for keys in profile.get("buttons", {}).values():
        if normalize_keys(keys):
            return True
    for stick_name in ("left_stick", "right_stick"):
        for keys in profile.get(stick_name, {}).values():
            if normalize_keys(keys):
                return True
    for combo in profile.get("combos", []):
        if str(combo.get("key", "")).strip():
            return True
    return False


def format_last_played(ts: float | None, now: float | None = None) -> str:
    """Format a Unix timestamp as a relative 'last played' label in the active language."""
    if ts is None:
        return t("home.not_played")
    try:
        ts_val = float(ts)
    except (TypeError, ValueError):
        return t("home.not_played")
    now_val = time.time() if now is None else float(now)
    played_date = datetime.fromtimestamp(ts_val).date()
    today_date = datetime.fromtimestamp(now_val).date()
    days = (today_date - played_date).days
    if days <= 0:
        return t("home.last_played_today")
    if days == 1:
        return t("home.last_played_yesterday")
    return t("home.last_played_days", days=days)


def normalize_keys(value: str | list[str] | None) -> list[str]:
    """Normalize a key binding value into a list of lowercase key expressions."""
    if value is None:
        return []
    if isinstance(value, str):
        return [canonicalize_key_expr(value)] if value.strip() else []
    return [canonicalize_key_expr(str(k)) for k in value if str(k).strip()]


def parse_key_combo(expr: str) -> tuple[str, ...]:
    """Parse a key expression like 'shift+k' into normalized component keys."""
    parts = [p.strip().lower() for p in expr.split("+") if p.strip()]
    seen: list[str] = []
    for p in parts:
        if p not in seen:
            seen.append(p)
    return tuple(seen)


def canonicalize_key_expr(expr: str) -> str:
    """Canonicalize a single key or '+' combo expression (preserving stable order)."""
    parts = parse_key_combo(expr)
    if len(parts) <= 1:
        return parts[0] if parts else ""
    mod_order = {"ctrl": 0, "alt": 1, "shift": 2}
    ordered = sorted(parts, key=lambda k: (mod_order.get(k, 99), k))
    return "+".join(ordered)


def format_key_display(expr: str) -> str:
    """Format 'shift+k' as 'Shift + K' for display."""
    parts = parse_key_combo(expr)
    if not parts:
        return "—"
    pretty = {
        "ctrl": "Ctrl",
        "alt": "Alt",
        "shift": "Shift",
        "enter": "Enter",
        "backspace": "Backspace",
        "space": "Space",
        "tab": "Tab",
        "up": "Up",
        "down": "Down",
        "left": "Left",
        "right": "Right",
    }
    return " + ".join(pretty.get(p, p.upper()) for p in parts)


def validate_key_binding(keys: list[str] | tuple[str, ...] | str) -> str:
    """Validate captured key(s) (1 to 3 keys), rejecting F11/F12, and return canonical expr."""
    if isinstance(keys, str):
        parts = parse_key_combo(keys)
    else:
        parts = tuple(dict.fromkeys(k.strip().lower() for k in keys if k.strip()))
    if not parts:
        raise ConfigError("Tidak ada tombol yang direkam.")
    if len(parts) > 3:
        raise ConfigError("Maksimal 3 tombol sekaligus dalam satu kombinasi.")
    for k in parts:
        if k in RESERVED_KEYS:
            raise ConfigError(
                "F11 dan F12 dipakai oleh aplikasi (F11 overlay, F12 berhenti) dan tidak bisa dipakai."
            )
    return canonicalize_key_expr("+".join(parts))


def validate_game_name(name: str, existing_names: set[str]) -> str:
    """Validate and clean a custom game name."""
    clean = name.strip()
    if not clean:
        raise ConfigError(t("err.name_empty"))
    if len(clean) > MAX_GAME_NAME_LENGTH:
        raise ConfigError(t("err.name_max", max=MAX_GAME_NAME_LENGTH))
    if any(ord(c) < 32 or c in INVALID_NAME_CHARS for c in clean):
        raise ConfigError(t("err.name_chars"))
    if not any(c.isalnum() for c in clean):
        raise ConfigError(t("err.name_alnum"))
    if clean.lower() in {n.lower() for n in existing_names}:
        raise ConfigError(t("err.name_dup", name=clean))
    return clean


def _slugify(name: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_")
    return slug or "game"


def _compute_override(default_profile: dict[str, Any], updated_profile: dict[str, Any]) -> dict[str, Any]:
    """Return only the fields in updated_profile that differ from default_profile."""
    diff: dict[str, Any] = {}
    for field in OVERRIDE_FIELDS:
        if field in updated_profile and updated_profile[field] != default_profile.get(field):
            diff[field] = copy.deepcopy(updated_profile[field])
    return diff


class ConfigManager:
    """Manages bundled defaults, user overrides/custom games, migration, and atomic saves."""

    def __init__(
        self,
        config_path: Path | str | None = None,
        default_config_path: Path | str | None = None,
    ) -> None:
        self.path = Path(config_path) if config_path else get_user_config_path()
        self.default_path = Path(default_config_path) if default_config_path else get_bundled_config_path()
        self.recovery_message: str | None = None
        self._defaults: dict[str, Any] = {}
        self._user_data: dict[str, Any] = {}
        self._data: dict[str, Any] = {}
        self.load()

    def _load_defaults(self) -> dict[str, Any]:
        with self.default_path.open("r", encoding="utf-8") as f:
            return json.load(f)

    def _default_user_data(self) -> dict[str, Any]:
        return {
            "config_version": CONFIG_VERSION,
            "active_profile": self._defaults.get("active_profile", "naruto"),
            "mirror_enabled": bool(self._defaults.get("mirror_enabled", False)),
            "mirror_quality": self._defaults.get("mirror_quality", "sedang"),
            "normal_inputs": {"keyboard": True, "mouse": True},
            "connection_type": "usb",
            "last_wifi_ip": "",
            "theme_mode": "auto",
            "language": "en",
            "animations_enabled": True,
            "label_style": "xbox",
            "overlay_enabled": True,
            "overlay_position": "top_right",
            "overlay_opacity": 95,
            "overlay_coords": None,
            "help_seen": False,
            "last_played": {},
            "builtin_overrides": {},
            "custom_profiles": {},
        }

    def _migrate_v1_to_v3(self, v1_data: dict[str, Any]) -> dict[str, Any]:
        """Migrate legacy full-copy v1 config into v3 (overrides + custom_profiles)."""
        builtin_overrides: dict[str, Any] = {}
        custom_profiles: dict[str, Any] = {}
        default_profiles = self._defaults.get("profiles", {})

        for pid, pdata in v1_data.get("profiles", {}).items():
            if not isinstance(pdata, dict):
                continue
            if pid in default_profiles:
                diff = _compute_override(default_profiles[pid], pdata)
                if diff:
                    builtin_overrides[pid] = diff
            else:
                copied = copy.deepcopy(pdata)
                copied["custom"] = True
                copied.setdefault("labels", {})
                custom_profiles[pid] = copied

        out = self._default_user_data()
        active = v1_data.get("active_profile", out["active_profile"])
        if active not in default_profiles and active not in custom_profiles:
            active = "naruto"
        out["active_profile"] = active
        out["mirror_enabled"] = bool(v1_data.get("mirror_enabled", out["mirror_enabled"]))
        out["mirror_quality"] = v1_data.get("mirror_quality", out["mirror_quality"])
        out["builtin_overrides"] = builtin_overrides
        out["custom_profiles"] = custom_profiles
        return out

    def _migrate_v2_or_v3_to_v4(self, old_data: dict[str, Any]) -> dict[str, Any]:
        """Migrate v2/v3 override config into v4: drop removed built-in overrides, keep custom games."""
        out = self._default_user_data()
        default_profiles = self._defaults.get("profiles", {})
        for k in (
            "active_profile",
            "mirror_enabled",
            "mirror_quality",
            "connection_type",
            "last_wifi_ip",
            "theme_mode",
            "language",
            "animations_enabled",
            "label_style",
            "overlay_enabled",
            "overlay_position",
            "overlay_opacity",
            "overlay_coords",
            "help_seen",
            "last_played",
            "custom_profiles",
        ):
            if k in old_data:
                out[k] = copy.deepcopy(old_data[k])

        old_overrides = old_data.get("builtin_overrides", {})
        if isinstance(old_overrides, dict):
            out["builtin_overrides"] = {
                pid: copy.deepcopy(diff)
                for pid, diff in old_overrides.items()
                if pid in default_profiles
            }

        customs = out.get("custom_profiles", {})
        if isinstance(customs, dict):
            for pdata in customs.values():
                if isinstance(pdata, dict):
                    pdata.setdefault("labels", {})

        active = out.get("active_profile", "naruto")
        if active not in default_profiles and active not in (customs or {}):
            out["active_profile"] = "naruto"

        out["config_version"] = CONFIG_VERSION
        return out

    def _rebuild_merged_data(self) -> None:
        """Merge bundled built-in profiles with user overrides and custom profiles."""
        merged_profiles: dict[str, Any] = {}
        default_profiles = self._defaults.get("profiles", {})
        overrides = self._user_data.get("builtin_overrides", {})
        customs = self._user_data.get("custom_profiles", {})

        # 1. Built-in gamepad profiles with user overrides
        for pid, pdata in default_profiles.items():
            if pdata.get("mode") == "gamepad":
                merged = copy.deepcopy(pdata)
                merged.setdefault("labels", {})
                for field, val in overrides.get(pid, {}).items():
                    if field in OVERRIDE_FIELDS:
                        merged[field] = copy.deepcopy(val)
                merged_profiles[pid] = merged

        # 2. User custom profiles
        for pid, pdata in customs.items():
            copied = copy.deepcopy(pdata)
            copied["custom"] = True
            copied.setdefault("labels", {})
            merged_profiles[pid] = copied

        # 3. Non-gamepad built-in modes (e.g. Keyboard + Mouse Normal)
        for pid, pdata in default_profiles.items():
            if pdata.get("mode") != "gamepad":
                merged_profiles[pid] = copy.deepcopy(pdata)

        conn_type = self._user_data.get("connection_type", "usb")
        if conn_type not in ("usb", "wifi"):
            conn_type = "usb"

        theme_mode = self._user_data.get("theme_mode", "auto")
        if theme_mode not in ("auto", "dark", "light"):
            theme_mode = "auto"

        language = self._user_data.get("language", "en")
        if language not in ("en", "id"):
            language = "en"

        label_style = self._user_data.get("label_style", "xbox")
        if label_style not in ("xbox", "ps"):
            label_style = "xbox"

        overlay_pos = self._user_data.get("overlay_position", "top_right")
        if overlay_pos not in ("top_left", "top_right", "bottom_left", "bottom_right"):
            overlay_pos = "top_right"

        try:
            overlay_opacity = max(70, min(100, int(self._user_data.get("overlay_opacity", 95))))
        except (TypeError, ValueError):
            overlay_opacity = 95

        self._data = {
            "config_version": CONFIG_VERSION,
            "active_profile": self._user_data.get("active_profile", "naruto"),
            "mirror_enabled": bool(self._user_data.get("mirror_enabled", False)),
            "mirror_quality": self._user_data.get("mirror_quality", "sedang"),
            "normal_inputs": {
                key: bool(self._user_data.get("normal_inputs", {}).get(key, True))
                for key in ("keyboard", "mouse")
            },
            "connection_type": conn_type,
            "last_wifi_ip": str(self._user_data.get("last_wifi_ip", "")).strip(),
            "theme_mode": theme_mode,
            "language": language,
            "animations_enabled": bool(self._user_data.get("animations_enabled", True)),
            "label_style": label_style,
            "overlay_enabled": bool(self._user_data.get("overlay_enabled", True)),
            "overlay_position": overlay_pos,
            "overlay_opacity": overlay_opacity,
            "overlay_coords": self._user_data.get("overlay_coords"),
            "help_seen": bool(self._user_data.get("help_seen", False)),
            "last_played": dict(self._user_data.get("last_played", {})),
            "mirror_presets": copy.deepcopy(self._defaults.get("mirror_presets", {})),
            "profiles": merged_profiles,
        }

    def load(self) -> dict[str, Any]:
        """Load user configuration, migrating v1/v2 or recovering corrupt files if needed."""
        self.recovery_message = None
        self._defaults = self._load_defaults()

        if not self.path.exists():
            self._user_data = self._default_user_data()
            self._rebuild_merged_data()
            self.save()
            return self._data

        try:
            with self.path.open("r", encoding="utf-8") as f:
                loaded = json.load(f)
            if not isinstance(loaded, dict):
                raise ValueError("Format config.json tidak valid.")

            version = loaded.get("config_version")
            if version is None or (isinstance(version, int) and version < 2):
                if not isinstance(loaded.get("profiles"), dict) or len(loaded["profiles"]) == 0:
                    raise ValueError("Struktur config.json v1 tidak valid.")
                self._user_data = self._migrate_v1_to_v3(loaded)
                self._rebuild_merged_data()
                self.save()
                return self._data

            if version in (2, 3):
                if (
                    not isinstance(loaded.get("builtin_overrides"), dict)
                    or not isinstance(loaded.get("custom_profiles"), dict)
                ):
                    raise ValueError(f"Struktur config.json v{version} tidak valid.")
                self._user_data = self._migrate_v2_or_v3_to_v4(loaded)
                self._rebuild_merged_data()
                self.save()
                return self._data

            if version == 4:
                if not isinstance(loaded.get("builtin_overrides"), dict) or not isinstance(loaded.get("custom_profiles"), dict):
                    raise ValueError("Struktur config.json v4 tidak valid.")
                self._user_data = loaded
                self._user_data.setdefault("normal_inputs", {"keyboard": True, "mouse": True})
                self._rebuild_merged_data()
                self.save()
                return self._data

            if (
                version != CONFIG_VERSION
                or not isinstance(loaded.get("builtin_overrides"), dict)
                or not isinstance(loaded.get("custom_profiles"), dict)
            ):
                raise ValueError("Struktur config.json tidak valid.")

            self._user_data = loaded
            self._rebuild_merged_data()
            return self._data
        except Exception:
            bak_path = self.path.with_name(self.path.name + ".bak")
            try:
                shutil.copy2(self.path, bak_path)
            except Exception:
                pass
            self._user_data = self._default_user_data()
            self._rebuild_merged_data()
            self.save()
            self.recovery_message = t("msg.config_recovered")
            return self._data

    def save(self) -> None:
        """Atomically persist user settings, overrides, and custom profiles to disk."""
        if self._data:
            for key in (
                "active_profile",
                "mirror_enabled",
                "mirror_quality",
                "normal_inputs",
                "connection_type",
                "last_wifi_ip",
                "theme_mode",
                "language",
                "animations_enabled",
                "label_style",
                "overlay_enabled",
                "overlay_position",
                "overlay_opacity",
                "overlay_coords",
                "help_seen",
                "last_played",
            ):
                if key in self._data:
                    self._user_data[key] = self._data[key]
        self._user_data["config_version"] = CONFIG_VERSION

        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp_path = self.path.with_name(self.path.name + ".tmp")
        with tmp_path.open("w", encoding="utf-8") as f:
            json.dump(self._user_data, f, indent=2, ensure_ascii=False)
            f.write("\n")
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp_path, self.path)

    @property
    def data(self) -> dict[str, Any]:
        """Return merged configuration dictionary."""
        return self._data

    @property
    def user_data(self) -> dict[str, Any]:
        """Return raw user-only configuration dictionary (overrides + custom profiles)."""
        return self._user_data

    def list_profiles(self) -> list[tuple[str, dict[str, Any]]]:
        """Return ordered (profile_id, profile_dict) pairs."""
        return list(self._data.get("profiles", {}).items())

    def is_custom_profile(self, profile_id: str) -> bool:
        """Return True if the profile is user-created (not built-in)."""
        return profile_id in self._user_data.get("custom_profiles", {})

    def get_last_played(self, profile_id: str) -> float | None:
        """Return Unix timestamp of last successful Start for profile_id, or None."""
        lp = self._data.get("last_played", {})
        val = lp.get(profile_id)
        try:
            return float(val) if val is not None else None
        except (TypeError, ValueError):
            return None

    def record_last_played(self, profile_id: str, ts: float | None = None) -> None:
        """Record successful Start timestamp for profile_id in user settings."""
        stamp = time.time() if ts is None else float(ts)
        lp = self._data.setdefault("last_played", {})
        lp[profile_id] = stamp
        self._user_data.setdefault("last_played", {})[profile_id] = stamp
        self.save()

    def get_profile(self, profile_id: str) -> dict[str, Any]:
        """Return a deep copy of the requested merged profile."""
        profiles = self._data.get("profiles", {})
        if profile_id not in profiles:
            raise KeyError(f"Profil '{profile_id}' tidak ditemukan di config.json.")
        return copy.deepcopy(profiles[profile_id])

    def update_profile(self, profile_id: str, profile_data: dict[str, Any]) -> None:
        """Update a profile (storing override for built-in or full data for custom) and save."""
        if profile_id in self._defaults.get("profiles", {}):
            diff = _compute_override(self._defaults["profiles"][profile_id], profile_data)
            overrides = self._user_data.setdefault("builtin_overrides", {})
            if diff:
                overrides[profile_id] = diff
            else:
                overrides.pop(profile_id, None)
        elif profile_id in self._user_data.get("custom_profiles", {}):
            copied = copy.deepcopy(profile_data)
            copied["custom"] = True
            self._user_data["custom_profiles"][profile_id] = copied
        else:
            raise KeyError(f"Profil '{profile_id}' tidak ditemukan di config.json.")

        self._rebuild_merged_data()
        self.save()

    def get_active_profile_id(self) -> str:
        """Return the currently selected profile ID."""
        active = self._data.get("active_profile", "naruto")
        if active not in self._data.get("profiles", {}):
            return next(iter(self._data.get("profiles", {})), "naruto")
        return active

    def set_active_profile_id(self, profile_id: str) -> None:
        """Set active profile ID and save."""
        if profile_id not in self._data.get("profiles", {}):
            raise KeyError(f"Profil '{profile_id}' tidak ditemukan.")
        self._user_data["active_profile"] = profile_id
        self._data["active_profile"] = profile_id
        self.save()

    def _existing_names(self, exclude_id: str | None = None) -> set[str]:
        return {
            str(p.get("name", pid))
            for pid, p in self._data.get("profiles", {}).items()
            if pid != exclude_id
        }

    def _generate_profile_id(self, clean_name: str) -> str:
        base = f"custom_{_slugify(clean_name)}"
        profiles = self._data.get("profiles", {})
        if base not in profiles:
            return base
        idx = 2
        while f"{base}_{idx}" in profiles:
            idx += 1
        return f"{base}_{idx}"

    def create_custom_profile(
        self,
        name: str,
        source_profile_id: str | None = None,
        connection_mode: str = "gamepad_only",
    ) -> str:
        """Create a new custom gamepad profile (empty or copied from an existing profile)."""
        clean_name = validate_game_name(name, self._existing_names())
        if connection_mode not in CONNECTION_MODES:
            raise ConfigError(t("err.conn_mode"))

        if source_profile_id:
            source = self.get_profile(source_profile_id)
            if source.get("mode") != "gamepad":
                raise ConfigError(t("err.copy_gamepad_only"))
            new_profile = copy.deepcopy(source)
            new_profile["name"] = clean_name
            new_profile["custom"] = True
            new_profile["macros"] = []
            new_profile["scrcpy_args"] = list(CONNECTION_MODES[connection_mode])
        else:
            new_profile = {
                "name": clean_name,
                "mode": "gamepad",
                "custom": True,
                "scrcpy_args": list(CONNECTION_MODES[connection_mode]),
                "buttons": {btn: [] for btn in STANDARD_BUTTONS},
                "left_stick": {"up": [], "down": [], "left": [], "right": []},
                "right_stick": {"up": [], "down": [], "left": [], "right": []},
                "combos": [],
                "macros": [],
                "labels": {},
            }

        profile_id = self._generate_profile_id(clean_name)
        self._user_data.setdefault("custom_profiles", {})[profile_id] = new_profile
        self._rebuild_merged_data()
        self.save()
        return profile_id

    def duplicate_profile(self, source_profile_id: str, new_name: str | None = None) -> str:
        """Duplicate an existing gamepad profile into a new custom profile."""
        source = self.get_profile(source_profile_id)
        if source.get("mode") != "gamepad":
            raise ConfigError(t("err.dup_gamepad_only"))

        if new_name is None:
            existing = {n.lower() for n in self._existing_names()}
            base_name = source.get("name", source_profile_id)[: MAX_GAME_NAME_LENGTH - 10].strip()
            candidate = f"{base_name} Salinan"
            idx = 2
            while candidate.lower() in existing:
                candidate = f"{base_name} Salinan {idx}"
                idx += 1
            new_name = candidate

        args = source.get("scrcpy_args", [])
        conn_mode = "gamepad_only" if "--keyboard=disabled" in args else "standard"
        return self.create_custom_profile(new_name, source_profile_id=source_profile_id, connection_mode=conn_mode)

    def rename_profile(self, profile_id: str, new_name: str) -> None:
        """Rename a custom profile."""
        if not self.is_custom_profile(profile_id):
            raise ConfigError(t("err.rename_builtin"))
        clean_name = validate_game_name(new_name, self._existing_names(exclude_id=profile_id))
        self._user_data["custom_profiles"][profile_id]["name"] = clean_name
        self._rebuild_merged_data()
        self.save()

    def delete_profile(self, profile_id: str) -> str:
        """Delete a custom profile and return the new active profile ID."""
        if not self.is_custom_profile(profile_id):
            raise ConfigError(t("err.delete_builtin"))
        customs = self._user_data.get("custom_profiles", {})
        if profile_id not in customs:
            raise KeyError(f"Profil '{profile_id}' tidak ditemukan.")
        del customs[profile_id]
        if self._user_data.get("active_profile") == profile_id or self._data.get("active_profile") == profile_id:
            self._user_data["active_profile"] = "naruto"
        self._rebuild_merged_data()
        self.save()
        return self._data["active_profile"]

    def reset_builtin_profile(self, profile_id: str) -> None:
        """Remove user overrides for a built-in profile so it reverts to bundled defaults."""
        if profile_id not in BUILTIN_PROFILE_IDS:
            raise ConfigError(t("err.reset_builtin"))
        self._user_data.get("builtin_overrides", {}).pop(profile_id, None)
        self._rebuild_merged_data()
        self.save()

    def _collect_key_targets(self, profile_id: str | dict[str, Any]) -> dict[str, list[str]]:
        profile = self.get_profile(profile_id) if isinstance(profile_id, str) else profile_id
        if profile.get("mode") != "gamepad":
            return {}

        key_targets: dict[str, list[str]] = {}

        for btn, keys in profile.get("buttons", {}).items():
            for k in normalize_keys(keys):
                key_targets.setdefault(k, []).append(btn)

        for axis_name in ("left_stick", "right_stick"):
            stick = profile.get(axis_name, {})
            for direction, keys in stick.items():
                for k in normalize_keys(keys):
                    key_targets.setdefault(k, []).append(f"{axis_name}.{direction}")

        for combo in profile.get("combos", []):
            raw_k = str(combo.get("key", "")).strip()
            if raw_k:
                k = canonicalize_key_expr(raw_k)
                label = "+".join(combo.get("buttons", []))
                key_targets.setdefault(k, []).append(f"Combo({label})")

        for macro in profile.get("macros", []):
            raw_k = str(macro.get("key", "")).strip()
            if raw_k:
                k = canonicalize_key_expr(raw_k)
                key_targets.setdefault(k, []).append(f"Makro({macro.get('label', k)})")

        return key_targets

    def find_conflicts(self, profile_id: str | dict[str, Any]) -> dict[str, list[str]]:
        """Return {canonical_key_expr: [target_names]} for exact duplicate bindings."""
        key_targets = self._collect_key_targets(profile_id)
        dpad_stick_pairs = {
            ("DPAD_UP", "left_stick.up"),
            ("DPAD_DOWN", "left_stick.down"),
            ("DPAD_LEFT", "left_stick.left"),
            ("DPAD_RIGHT", "left_stick.right"),
        }

        conflicts: dict[str, list[str]] = {}
        for k, targets in key_targets.items():
            if len(targets) <= 1:
                continue
            if len(targets) == 2 and tuple(sorted(targets, key=lambda x: 0 if x.startswith("DPAD") else 1)) in dpad_stick_pairs:
                continue
            conflicts[k] = targets
        return conflicts

    def find_combo_overlaps(self, profile_id: str | dict[str, Any]) -> list[str]:
        """Return informational notes when a multi-key combo shares keys with single bindings."""
        key_targets = self._collect_key_targets(profile_id)
        single_keys = {k for k in key_targets if "+" not in k}
        notes: list[str] = []
        for expr, targets in key_targets.items():
            if "+" not in expr:
                continue
            parts = parse_key_combo(expr)
            shared = [p for p in parts if p in single_keys]
            if shared:
                shared_txt = ", ".join(p.upper() for p in shared)
                notes.append(
                    f"{format_key_display(expr)} ({', '.join(targets)}) berbagi tombol {shared_txt}; "
                    f"saat kombinasi ditekan, tombol tunggalnya ditahan otomatis."
                )
        return notes
