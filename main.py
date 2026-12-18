"""Entry point for PadKeyboard."""

from __future__ import annotations

from ui.app import PadKeyboardApp


def main() -> None:
    app = PadKeyboardApp()
    app.mainloop()


if __name__ == "__main__":
    main()
