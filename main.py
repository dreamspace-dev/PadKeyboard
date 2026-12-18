"""Entry point for PadKeyboard."""

from __future__ import annotations

from core.logger import log_app_start, setup_logging
from ui.app import PadKeyboardApp


def main() -> None:
    setup_logging()
    log_app_start()
    app = PadKeyboardApp()
    app.mainloop()


if __name__ == "__main__":
    main()
