"""Read and write portable version 1 game profiles."""

from __future__ import annotations

import copy
import json
import math
from pathlib import Path
from typing import Any

import keyboard

from core.config_manager import (
    CONNECTION_MODES, MAX_GAME_NAME_LENGTH, RESERVED_KEYS, STANDARD_BUTTONS,
    ConfigError, ConfigManager, canonicalize_key_expr, validate_game_name,
)
from i18n import resolve_label, t

FORMAT = "padkeyboard-profile"
FORMAT_VERSION = 1
MAX_BYTES = 64 * 1024
MAX_DEPTH = 6
MAX_ITEMS = 2048
MAX_BINDINGS = 32
MAX_MACROS = 16
MAX_MACRO_STEPS = 32
MIN_STEP_DURATION = 0.01
MAX_STEP_DURATION = 5.0
DIRECTIONS = ("up", "down", "left", "right")
LABEL_TARGETS = (*STANDARD_BUTTONS, "left_stick", "right_stick")
FIELDS = frozenset(("format", "format_version", "name", "description", "connection",
                    "buttons", "left_stick", "right_stick", "combos", "labels", "macros"))


class ProfileError(ConfigError):
    """A localized profile validation or file error."""


def _fail(path: str, message: str) -> None:
    raise ProfileError(t("profile.error_at", path=path, message=message))


def _object(value: Any, path: str, allowed: Any) -> dict:
    if not isinstance(value, dict):
        _fail(path, t("profile.expected_object"))
    for key in value:
        if key not in allowed:
            safe_key = str(key)[:40].encode("ascii", "backslashreplace").decode("ascii")
            _fail(f"{path}.{safe_key}", t("profile.unknown_field"))
    return value


def _text(value: Any, path: str, limit: int) -> str:
    if (not isinstance(value, str) or len(value) > limit
            or any(not c.isprintable() for c in value)):
        _fail(path, t("profile.expected_text", max=limit))
    return value


def _binding(value: Any, path: str) -> str:
    if not isinstance(value, str) or len(value) > 64 or not value.isprintable():
        _fail(path, t("profile.invalid_binding"))
    parts = [part.strip().lower() for part in value.split("+")]
    if not 1 <= len(parts) <= 3 or any(not part for part in parts) or len(set(parts)) != len(parts):
        _fail(path, t("profile.invalid_binding"))
    for part in parts:
        if part in RESERVED_KEYS:
            _fail(path, t("profile.reserved_key", key=part))
        try:
            keyboard.key_to_scan_codes(part)
        except (ValueError, KeyError, OSError):
            _fail(path, t("profile.unknown_key", key=part))
    return canonicalize_key_expr("+".join(parts))


def _macros(value: Any) -> list[dict[str, Any]]:
    if not isinstance(value, list) or len(value) > MAX_MACROS:
        _fail("macros", t("profile.expected_list", max=MAX_MACROS))
    result = []
    for index, macro in enumerate(value):
        path = f"macros[{index}]"
        macro = _object(macro, path, ("key", "label", "steps"))
        item = {"key": _binding(macro.get("key"), f"{path}.key")}
        if "label" in macro:
            item["label"] = _text(macro["label"], f"{path}.label", 24)
        steps = macro.get("steps")
        if not isinstance(steps, list) or not 1 <= len(steps) <= MAX_MACRO_STEPS:
            _fail(f"{path}.steps", t("profile.macro_steps", max=MAX_MACRO_STEPS))
        item["steps"] = []
        for step_index, step in enumerate(steps):
            step_path = f"{path}.steps[{step_index}]"
            step = _object(step, step_path, ("duration", "buttons"))
            duration = step.get("duration")
            if (type(duration) not in (int, float) or not MIN_STEP_DURATION <= duration <= MAX_STEP_DURATION
                    or not math.isfinite(duration)):
                _fail(f"{step_path}.duration", t("profile.macro_duration",
                      min=MIN_STEP_DURATION, max=MAX_STEP_DURATION))
            buttons = step.get("buttons")
            if (not isinstance(buttons, list) or len(buttons) > len(STANDARD_BUTTONS)
                    or any(not isinstance(b, str) or b not in STANDARD_BUTTONS for b in buttons)
                    or len(set(buttons)) != len(buttons)):
                _fail(f"{step_path}.buttons", t("profile.macro_buttons"))
            item["steps"].append({"duration": duration, "buttons": list(buttons)})
        result.append(item)
    return result


def _check_tree(root: Any) -> None:
    pending = [(root, 0)]
    count = 0
    while pending:
        value, depth = pending.pop()
        count += 1
        if depth > MAX_DEPTH or count > MAX_ITEMS:
            _fail("$", t("profile.too_complex"))
        if isinstance(value, dict):
            pending.extend((item, depth + 1) for item in value.values())
        elif isinstance(value, list):
            pending.extend((item, depth + 1) for item in value)


def parse_profile(text: str) -> dict[str, Any]:
    """Parse plain JSON into an internal gamepad profile without saving it."""
    try:
        size = len(text.encode("utf-8"))
    except UnicodeError:
        _fail("$", t("profile.invalid_json"))
    if size > MAX_BYTES:
        _fail("$", t("profile.too_large"))
    try:
        data = json.loads(text)
    except (ValueError, RecursionError):
        _fail("$", t("profile.invalid_json"))
    _check_tree(data)
    data = _object(data, "$", FIELDS)
    if data.get("format") != FORMAT:
        _fail("format", t("profile.invalid_format"))
    if type(data.get("format_version")) is not int or data["format_version"] != FORMAT_VERSION:
        _fail("format_version", t("profile.invalid_version"))
    name = _text(data.get("name"), "name", MAX_GAME_NAME_LENGTH)
    try:
        name = validate_game_name(name, set())
    except ConfigError as exc:
        _fail("name", str(exc))
    description = _text(data.get("description", ""), "description", 200)
    connection = data.get("connection")
    if not isinstance(connection, str) or connection not in CONNECTION_MODES:
        _fail("connection", t("profile.invalid_connection"))
    profile = {"name": name, "description": description, "mode": "gamepad", "custom": True,
               "scrcpy_args": list(CONNECTION_MODES[connection]), "macros": [], "combos": [], "labels": {}}
    for field, targets in (("buttons", STANDARD_BUTTONS), ("left_stick", DIRECTIONS),
                           ("right_stick", DIRECTIONS)):
        mapping = _object(data.get(field, {}), field, targets)
        result = {}
        for target in targets:
            keys = mapping.get(target, [])
            path = f"{field}.{target}"
            if not isinstance(keys, list) or len(keys) > MAX_BINDINGS:
                _fail(path, t("profile.expected_list", max=MAX_BINDINGS))
            result[target] = [_binding(key, f"{path}[{index}]") for index, key in enumerate(keys)]
        profile[field] = result
    combos = data.get("combos", [])
    if not isinstance(combos, list) or len(combos) > MAX_BINDINGS:
        _fail("combos", t("profile.expected_list", max=MAX_BINDINGS))
    for index, combo in enumerate(combos):
        path = f"combos[{index}]"
        combo = _object(combo, path, ("key", "buttons", "label"))
        key = _binding(combo.get("key"), f"{path}.key")
        buttons = combo.get("buttons")
        if (not isinstance(buttons, list) or not 2 <= len(buttons) <= len(STANDARD_BUTTONS)
                or any(not isinstance(b, str) or b not in STANDARD_BUTTONS for b in buttons)
                or len(set(buttons)) != len(buttons)):
            _fail(f"{path}.buttons", t("profile.invalid_buttons"))
        item = {"key": key, "buttons": list(buttons)}
        if "label" in combo:
            item["label"] = _text(combo["label"], f"{path}.label", 24)
        profile["combos"].append(item)
    labels = _object(data.get("labels", {}), "labels", LABEL_TARGETS)
    profile["labels"] = {key: _text(value, f"labels.{key}", 24) for key, value in labels.items()}
    profile["macros"] = _macros(data.get("macros", []))
    return profile


def read_profile_file(path: str | Path) -> dict[str, Any]:
    """Read at most the permitted size plus one byte."""
    try:
        with Path(path).open("rb") as stream:
            raw = stream.read(MAX_BYTES + 1)
        if len(raw) > MAX_BYTES:
            _fail("$", t("profile.too_large"))
        return parse_profile(raw.decode("utf-8"))
    except UnicodeError:
        _fail("$", t("profile.invalid_json"))
    except OSError:
        _fail("$", t("profile.read_error"))


def export_profile(profile: dict[str, Any]) -> str:
    """Serialize only portable fields, including timed macro steps."""
    if profile.get("mode") != "gamepad":
        _fail("$", t("profile.unsupported_export"))
    args = profile.get("scrcpy_args")
    connection = next((key for key, value in CONNECTION_MODES.items() if value == args), None)
    if connection is None:
        _fail("connection", t("profile.invalid_connection"))
    data = {"format": FORMAT, "format_version": FORMAT_VERSION, "name": profile["name"],
            "connection": connection}
    if profile.get("description"):
        data["description"] = profile["description"]
    for field in ("buttons", "left_stick", "right_stick", "combos"):
        data[field] = copy.deepcopy(profile.get(field, [] if field == "combos" else {}))
    for combo in data["combos"]:
        if str(combo.get("label", "")).startswith("@label."):
            combo["label"] = resolve_label(combo["label"])[:24]
    data["macros"] = copy.deepcopy(profile.get("macros", []))
    for macro in data["macros"]:
        if str(macro.get("label", "")).startswith("@label."):
            macro["label"] = resolve_label(macro["label"])[:24]
    data["labels"] = {key: resolve_label(value)[:24] if value.startswith("@label.") else value
                      for key, value in profile.get("labels", {}).items()}
    text = json.dumps(data, ensure_ascii=False, indent=2)
    parse_profile(text)
    return text + "\n"


def suggested_name(name: str, existing: set[str]) -> str:
    """Find a free name within the existing game name limit."""
    used = {item.lower() for item in existing}
    candidate = name
    index = 2
    while candidate.lower() in used:
        suffix = f" ({index})"
        candidate = name[:MAX_GAME_NAME_LENGTH - len(suffix)].rstrip() + suffix
        index += 1
    return candidate


def import_profile(cfg: ConfigManager, profile: dict[str, Any], name: str) -> str:
    """Save a validated preview as a new custom profile."""
    clean = validate_game_name(name, cfg._existing_names())
    copied = copy.deepcopy(profile)
    copied["name"] = clean
    pid = cfg._generate_profile_id(clean)
    cfg.user_data.setdefault("custom_profiles", {})[pid] = copied
    cfg._rebuild_merged_data()
    cfg.save()
    return pid
