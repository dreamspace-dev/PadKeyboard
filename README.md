# PadKeyboard

PadKeyboard turns a Windows laptop keyboard into a virtual Xbox 360 gamepad for Android phone games over `scrcpy` (USB or Wi-Fi).

## Download

Get releases from the [GitHub releases page](https://github.com/dreamspace-dev/PadKeyboard/releases). The unsigned installer may trigger SmartScreen. This version has only been tested on one Windows PC with one Android phone. Report issues through GitHub Issues and attach the log after checking it for personal information.

## How it works

PadKeyboard reads your laptop keyboard input. ViGEmBus provides a virtual Xbox 360 gamepad from that input. scrcpy forwards the gamepad input to your Android phone.

## Screenshots

![Home in dark theme](docs/screenshots/home-dark.png)

![Home in light theme](docs/screenshots/home-light.png)

![In-game key guide](docs/screenshots/overlay.png)

![Button mapping settings](docs/screenshots/buttons.png)

## Features

- **Home dashboard**: Quick `Continue` card for your last game, connection status, and game/mode cards.
- **Built-in & Custom Game Profiles**: Includes **Naruto** and **PES 2018** (with multi-button combos and timed macros), **Keyboard + Mouse Normal** (UHID mode), and custom profiles.
- **Multi-key Combinations & Function Labels**: Hold up to 3 keys to bind (`Shift + K`), with combo priority over single keys and custom `Function` labels.
- **USB & Wi-Fi Connection**: Low-latency USB by default, or USB-assisted Wi-Fi (`5 GHz` recommended).
- **In-Game Key Guide Overlay**: Always-on-top, non-activating overlay (`F11` to show/hide, `F12` to stop).
- **Themes, Languages & Label Styles**: Auto/Dark/Light themes, English & Bahasa Indonesia, Xbox & PlayStation button labels.

## Installation (Windows)

1. Run `PadKeyboard-Setup-<version>.exe` as Administrator.
2. **SmartScreen / Antivirus Notice**: The installer and executable are not digitally code-signed, so Windows Defender SmartScreen or antivirus software may show an "Unknown publisher" warning. Click **More info** → **Run anyway** only if you downloaded it from the official release or built it yourself.
3. The installer automatically installs **ViGEmBus v1.22.0** if it is not already present on your PC (restart Windows if prompted).
   - **Note on ViGEmBus**: ViGEmBus has been retired/archived upstream (`nefarius/ViGEmBus`) and is no longer actively developed, though v1.22.0 remains stable on Windows 10/11.

## Enabling USB Debugging on Android

1. Open **Settings** → **About phone** → tap **Build number** 7 times to unlock Developer Options.
2. Open **Settings** → **Developer options** and enable **USB debugging**.
3. Connect your Android phone to the PC via USB cable (select **File Transfer / MTP** mode if prompted) and tap **Allow** on the "Allow USB debugging?" dialog.

## Quick Start & Usage

1. Open **PadKeyboard**, select a game profile (or click **Start** on the **Continue** card).
2. Click **Check Phone** (or **Check device**) to confirm your Android phone is detected.
3. Click **Start**. The window minimizes automatically so `Enter` (`START` in-game) does not click UI buttons.
4. Press **F11** to show/hide the key guide overlay, or **F12** anytime to stop.

### Wireless (Wi-Fi) Notes

- Plug in USB once, switch **Connection type** to **Wi-Fi**, and click **Enable Wi-Fi (USB)**. Once active, you may unplug the USB cable.
- Wi-Fi input can be slightly slower than USB; a shared **5 GHz** Wi-Fi network is recommended.
- If your Android phone restarts, Wi-Fi debugging resets and needs to be re-enabled briefly via USB.

## Creating Custom Game Profiles

1. Click **+ New game** in the sidebar or on the Home page.
2. Enter a unique game name (up to 30 characters), choose **Copy from** an existing game or **Empty (set up from scratch)**, and select the connection mode (**Gamepad only** is default).
3. Click **Map Buttons**, click a keycap cell, hold up to 3 keys, and release to bind (`Esc` cancels; `F11`/`F12` are reserved). Optionally fill the **Function** column for the overlay.
4. User settings and custom profiles are stored in `%APPDATA%\PadKeyboard\config.json`.

## Import and share profiles

Choose **Import profile** on Home or in the New game dialog. Select a JSON file
or paste JSON, review the mappings and conflicts, then import it as a custom
game. **Copy AI prompt** gives you a ready-to-use English prompt for creating
a profile in chat. Use **Export profile** in a custom game's More menu to
save a JSON file for sharing. See the [format guide](docs/profile-format.md).

## Building from Source

1. Run `pip install -r requirements.txt`.
2. Download the required vendor binaries as described in [vendor/README.md](vendor/README.md).
3. Run `.\build.ps1` from the repository root to produce `dist\PadKeyboard\PadKeyboard.exe` (windowed, onedir).
4. To build the Windows installer, install **Inno Setup 7.1.1** (official site: https://jrsoftware.org/isdl.php) and run:
   ```powershell
   $ver = python -c "from app_info import APP_VERSION; print(APP_VERSION)"
   iscc "/DAppVersion=$ver" installer\PadKeyboard.iss
   ```

## License

MIT License — see [LICENSE](LICENSE) and [THIRD_PARTY_LICENSES.md](THIRD_PARTY_LICENSES.md).

Xbox, PlayStation, and game titles are trademarks of their respective owners. PadKeyboard is not affiliated with or endorsed by them.
