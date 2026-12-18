"""Unit tests for rotating sanitized logger and unhandled exception hooks."""

from __future__ import annotations

import getpass
import os
import re
import sys
import tempfile
import threading
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app_info import APP_VERSION
from core import logger as app_logger


class TestLoggingAndErrors(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.log_dir = Path(self._tmp.name) / "logs"

    def tearDown(self) -> None:
        app_logger.close_logging()
        app_logger._LOGGER = None
        app_logger._LOG_DIR = None
        self._tmp.cleanup()

    def test_logging_writes_to_temp_dir_with_version_and_no_private_data(self) -> None:
        app_logger.setup_logging(log_dir=self.log_dir)
        app_logger.log_app_start()

        fake_user = getpass.getuser()
        fake_path = os.path.join("C:\\Users", fake_user, "Documents", "secret.txt")
        try:
            raise ValueError(f"Failed at {fake_path} from 192.0.2.44")
        except ValueError as exc:
            app_logger.log_error(f"Error for user {fake_user} at 198.51.100.40", exc=exc)

        app_logger.log_app_stop()
        app_logger.close_logging()

        log_file = self.log_dir / "padkeyboard.log"
        self.assertTrue(log_file.exists())
        content = log_file.read_text(encoding="utf-8")

        self.assertIn(APP_VERSION, content)
        self.assertIn("started", content)
        self.assertIn("stopped", content)
        self.assertIn("ValueError", content)
        self.assertNotIn("198.51.100.40", content)
        self.assertNotIn("192.0.2.44", content)
        self.assertIsNone(re.search(r"[A-Za-z]:[/\\]Users[/\\]", content, re.IGNORECASE))
        if len(fake_user) >= 2:
            self.assertNotIn(fake_user.lower(), content.lower())

    def test_log_rotation_respects_backup_count(self) -> None:
        app_logger.setup_logging(log_dir=self.log_dir, max_bytes=400, backup_count=2)
        for i in range(60):
            app_logger.log_error(f"Sample log entry number {i} for rotation verification")
        app_logger.close_logging()

        files = sorted(p.name for p in self.log_dir.iterdir())
        self.assertLessEqual(len(files), 3)
        self.assertIn("padkeyboard.log", files)
        self.assertIn("padkeyboard.log.1", files)

    def test_unhandled_exception_in_background_thread_is_logged_and_stops_cleanly(self) -> None:
        app_logger.setup_logging(log_dir=self.log_dir)
        stopped = threading.Event()
        ui_notified = threading.Event()
        captured_summary: list[str] = []

        app_logger.install_exception_hooks(
            on_clean_stop=stopped.set,
            on_unhandled_ui=lambda s: (captured_summary.append(s), ui_notified.set()),
        )

        def crasher() -> None:
            raise RuntimeError("Simulated background failure at 203.0.113.9")

        t = threading.Thread(target=crasher, name="CrashWorker")
        t.start()
        t.join(timeout=3.0)

        self.assertTrue(stopped.is_set(), "Clean stop callback was not invoked")
        self.assertTrue(ui_notified.is_set(), "Unhandled UI callback was not invoked")
        self.assertNotIn("203.0.113.9", captured_summary[0])

        app_logger.close_logging()
        content = (self.log_dir / "padkeyboard.log").read_text(encoding="utf-8")
        self.assertIn("Unhandled exception in thread:CrashWorker", content)
        self.assertIn("RuntimeError", content)
        self.assertNotIn("203.0.113.9", content)


if __name__ == "__main__":
    unittest.main(verbosity=2)
