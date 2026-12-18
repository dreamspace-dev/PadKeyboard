# PadKeyboard

PadKeyboard turns a Windows laptop keyboard into a virtual Xbox 360 gamepad for Android phone games over `scrcpy` (USB or Wi-Fi).

## Features

- **Home dashboard**: Quick `Continue` card for your last game, connection status, and game/mode cards.
- **Built-in & Custom Game Profiles**: Includes **Naruto** and **PES 2018** (with multi-button combos and timed macros), **Keyboard + Mouse Normal** (UHID mode), and custom profiles.
- **Multi-key Combinations & Function Labels**: Hold up to 3 keys to bind (`Shift + K`), with combo priority over single keys and custom `Function` labels.
- **USB & Wi-Fi Connection**: Low-latency USB by default, or USB-assisted Wi-Fi (`5 GHz` recommended).
- **In-Game Key Guide Overlay**: Always-on-top, non-activating overlay (`F11` to show/hide, `F12` to stop).
- **Themes, Languages & Label Styles**: Auto/Dark/Light themes, English & Bahasa Indonesia, Xbox & PlayStation button labels.

## Quick Start

1. Enable **USB debugging** in Android Developer Options and connect your Android phone via USB.
2. Open PadKeyboard, select a game, and click **Start**.
3. Press **F11** to toggle the key guide overlay, or **F12** anytime to stop.

## Wireless (Wi-Fi) Notes

- Plug in USB once, switch **Connection type** to **Wi-Fi**, and click **Enable Wi-Fi (USB)**.
- Wi-Fi input can be slightly slower than USB; a shared **5 GHz** Wi-Fi network is recommended.
- If your Android phone restarts, Wi-Fi debugging resets and needs to be re-enabled briefly via USB.

## Build & License

- Built and packaged for Windows using **PyInstaller** (see `app_info.py` for version metadata).
- MIT License — see [LICENSE](LICENSE) and [THIRD_PARTY_LICENSES.md](THIRD_PARTY_LICENSES.md).

Xbox, PlayStation, and game titles are trademarks of their respective owners. PadKeyboard is not affiliated with or endorsed by them.
