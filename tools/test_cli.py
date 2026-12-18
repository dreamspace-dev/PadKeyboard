"""Development CLI helper for testing PadKeyboard's virtual Xbox 360 engine without GUI.

Moved to tools/ because it is a manual developer testing utility (Tahap 2) rather than
part of the end-user application or automated test suite.

Usage:
    python tools/test_cli.py [naruto|pes2018]
"""

from __future__ import annotations

import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import keyboard

from core.config_manager import ConfigManager
from core.gamepad_engine import GamepadEngine


def main() -> None:
    cfg = ConfigManager()
    profile_id = sys.argv[1] if len(sys.argv) > 1 else "naruto"
    profile = cfg.get_profile(profile_id)

    if profile.get("mode") != "gamepad":
        print(f"Profil '{profile['name']}' tidak menggunakan gamepad virtual.")
        return

    engine = GamepadEngine()
    engine.start(profile)
    print(f"Kontroler virtual aktif: {profile['name']}")
    print("Buka 'joy.cpl' atau https://hardwaretester.com/gamepad untuk memeriksa input.")
    print("Tekan F12 untuk berhenti.")

    try:
        while not keyboard.is_pressed("f12"):
            time.sleep(0.05)
    except KeyboardInterrupt:
        pass
    finally:
        engine.stop()
        print("Kontroler virtual dihentikan.")


if __name__ == "__main__":
    main()
