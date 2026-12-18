"""Rotating, privacy-sanitized application logger and global exception hooks."""

from __future__ import annotations

import getpass
import logging
import os
import re
import sys
import threading
import traceback
from logging.handlers import RotatingFileHandler
from pathlib import Path
from typing import Any, Callable

from app_info import APP_NAME, APP_VERSION
from core.config_manager import get_user_config_path

MAX_LOG_BYTES = 512 * 1024  # 512 KB per file
BACKUP_COUNT = 2  # Current file + 2 backups = max 3 files
_IP_RE = re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b")
_USER_PATH_RE = re.compile(r"[A-Za-z]:[/\\]Users[/\\][^/\\\s'\"`]+", re.IGNORECASE)

_LOGGER: logging.Logger | None = None
_LOG_DIR: Path | None = None
_UNHANDLED_CALLBACK: Callable[[str], None] | None = None
_CLEAN_STOP_CALLBACK: Callable[[], None] | None = None
_HOOKS_INSTALLED = False


def get_default_log_dir() -> Path:
    """Return %APPDATA%\\PadKeyboard\\logs (using get_user_config_path)."""
    return get_user_config_path().parent / "logs"


def sanitize_log_text(text: str) -> str:
    """Strip personal paths, Windows usernames, and IP addresses from log text."""
    if not text:
        return ""
    out = text

    appdata = os.environ.get("APPDATA", "").strip()
    if appdata:
        for variant in (appdata, appdata.replace("\\", "/")):
            out = out.replace(variant, "%APPDATA%")

    userprofile = os.environ.get("USERPROFILE", "").strip() or os.path.expanduser("~")
    if userprofile and userprofile != "~":
        for variant in (userprofile, userprofile.replace("\\", "/")):
            out = out.replace(variant, "%USERPROFILE%")

    out = _USER_PATH_RE.sub("%USERPROFILE%", out)

    try:
        username = getpass.getuser()
    except Exception:
        username = os.environ.get("USERNAME", "")
    if username and len(username) >= 2:
        out = re.sub(re.escape(username), "<USER>", out, flags=re.IGNORECASE)

    out = _IP_RE.sub("<IP>", out)
    return out


class _SanitizingFormatter(logging.Formatter):
    """Formats log records with timestamp, level, sanitized message, and sanitized traceback."""

    def format(self, record: logging.LogRecord) -> str:
        msg = sanitize_log_text(record.getMessage())
        ts = self.formatTime(record, self.datefmt)
        base = f"{ts} | {record.levelname} | {msg}"
        if record.exc_info:
            tb = "".join(traceback.format_exception(*record.exc_info)).rstrip()
            base = f"{base}\n{sanitize_log_text(tb)}"
        elif record.exc_text:
            base = f"{base}\n{sanitize_log_text(record.exc_text)}"
        return base


def setup_logging(
    log_dir: Path | None = None,
    max_bytes: int = MAX_LOG_BYTES,
    backup_count: int = BACKUP_COUNT,
) -> logging.Logger:
    """Initialize rotating file logger in log_dir (default: %APPDATA%\\PadKeyboard\\logs)."""
    global _LOGGER, _LOG_DIR
    target_dir = Path(log_dir) if log_dir is not None else get_default_log_dir()
    target_dir.mkdir(parents=True, exist_ok=True)
    _LOG_DIR = target_dir

    logger = logging.getLogger("PadKeyboard")
    logger.setLevel(logging.INFO)
    logger.propagate = False

    for handler in list(logger.handlers):
        try:
            handler.close()
        except Exception:
            pass
        logger.removeHandler(handler)

    log_file = target_dir / "padkeyboard.log"
    handler = RotatingFileHandler(
        log_file,
        maxBytes=max_bytes,
        backupCount=backup_count,
        encoding="utf-8",
    )
    handler.setFormatter(_SanitizingFormatter(datefmt="%Y-%m-%d %H:%M:%S"))
    logger.addHandler(handler)
    _LOGGER = logger
    return logger


def get_logger() -> logging.Logger:
    """Return active PadKeyboard logger, initializing defaults if needed."""
    global _LOGGER
    if _LOGGER is None:
        return setup_logging()
    return _LOGGER


def get_log_dir() -> Path:
    """Return active log directory."""
    if _LOG_DIR is None:
        setup_logging()
    assert _LOG_DIR is not None
    return _LOG_DIR


def get_log_file_path() -> Path:
    """Return active padkeyboard.log path."""
    return get_log_dir() / "padkeyboard.log"


def close_logging() -> None:
    """Flush and close all log file handlers (useful in tests on Windows)."""
    global _LOGGER
    if _LOGGER is None:
        return
    for handler in list(_LOGGER.handlers):
        try:
            handler.flush()
            handler.close()
        except Exception:
            pass
        _LOGGER.removeHandler(handler)


def log_app_start() -> None:
    get_logger().info("%s started (version %s)", APP_NAME, APP_VERSION)


def log_app_stop() -> None:
    get_logger().info("%s stopped (version %s)", APP_NAME, APP_VERSION)


def log_error(message: str, exc: BaseException | None = None) -> None:
    """Log a caught error message (sanitized) with optional exception traceback."""
    logger = get_logger()
    if exc is not None:
        logger.error(message, exc_info=(type(exc), exc, exc.__traceback__))
    else:
        logger.error(message)


def handle_unhandled_exception(
    exc_type: type[BaseException],
    exc_value: BaseException,
    exc_traceback: Any,
    source: str = "main",
) -> None:
    """Log an unhandled exception, safely stop virtual controller, and notify UI."""
    if issubclass(exc_type, KeyboardInterrupt):
        return

    logger = get_logger()
    logger.critical(
        "Unhandled exception in %s",
        source,
        exc_info=(exc_type, exc_value, exc_traceback),
    )
    for handler in logger.handlers:
        try:
            handler.flush()
        except Exception:
            pass

    if _CLEAN_STOP_CALLBACK is not None:
        try:
            _CLEAN_STOP_CALLBACK()
        except Exception:
            pass

    if _UNHANDLED_CALLBACK is not None:
        try:
            summary = sanitize_log_text(f"{exc_type.__name__}: {exc_value}")
            _UNHANDLED_CALLBACK(summary)
        except Exception:
            pass


def install_exception_hooks(
    on_clean_stop: Callable[[], None] | None = None,
    on_unhandled_ui: Callable[[str], None] | None = None,
) -> None:
    """Install sys.excepthook and threading.excepthook."""
    global _CLEAN_STOP_CALLBACK, _UNHANDLED_CALLBACK, _HOOKS_INSTALLED
    _CLEAN_STOP_CALLBACK = on_clean_stop
    _UNHANDLED_CALLBACK = on_unhandled_ui

    if not _HOOKS_INSTALLED:
        def _sys_hook(exc_type: type[BaseException], exc_value: BaseException, exc_tb: Any) -> None:
            handle_unhandled_exception(exc_type, exc_value, exc_tb, source="sys.excepthook")

        def _thread_hook(args: threading.ExceptHookArgs) -> None:
            tname = args.thread.name if args.thread else "thread"
            if args.exc_value is not None:
                handle_unhandled_exception(
                    args.exc_type, args.exc_value, args.exc_traceback, source=f"thread:{tname}"
                )

        sys.excepthook = _sys_hook
        threading.excepthook = _thread_hook
        _HOOKS_INSTALLED = True
