<div align="center">

[![English](https://img.shields.io/badge/ENGLISH-228047?style=for-the-badge)](README.md)
[![Indonesia](https://img.shields.io/badge/INDONESIA-555555?style=for-the-badge)](README.id.md)

<h1>PadKeyboard</h1>

<p>Turn your laptop keyboard into a virtual Xbox 360 gamepad for Android games.</p>

[![License](https://img.shields.io/badge/License-MIT-228047)](https://github.com/dreamspace-dev/PadKeyboard)
[![Latest Release](https://img.shields.io/github/v/release/dreamspace-dev/PadKeyboard?label=Latest%20Release)](https://github.com/dreamspace-dev/PadKeyboard)
[![Platform](https://img.shields.io/badge/Platform-Windows-555555)](https://github.com/dreamspace-dev/PadKeyboard)
[![Python](https://img.shields.io/badge/Python-3-3776AB)](https://github.com/dreamspace-dev/PadKeyboard)
[![Download](https://img.shields.io/badge/Download-Releases-228047)](https://github.com/dreamspace-dev/PadKeyboard)
[![Issues](https://img.shields.io/github/issues/dreamspace-dev/PadKeyboard)](https://github.com/dreamspace-dev/PadKeyboard)

</div>

## What you can install

Get the Windows installer from [GitHub Releases](https://github.com/dreamspace-dev/PadKeyboard/releases).
The installer is unsigned, so Windows SmartScreen may show an unknown publisher
warning. This version has been tested on one Windows PC with one Android phone.

Report problems in [GitHub Issues](https://github.com/dreamspace-dev/PadKeyboard/issues).
Include `%APPDATA%\PadKeyboard\logs\padkeyboard.log` after checking it for personal information.

## Why I Built This

Many games played on Android through ports, emulation, or PC game environments
are designed around a console controller. PES, the Naruto: Ultimate Ninja Storm
series, GTA V, and Minecraft Dungeons are examples of games where controller
input can matter.

I had an Android phone to run the games, no physical PlayStation or Xbox
controller, and a laptop from the 2010s that could not comfortably run heavy
Windows games. PadKeyboard lets that laptop's keyboard act as an Xbox 360
gamepad through ViGEmBus and scrcpy while the phone runs the game.

I have used it successfully with games in GameHub, including Assassin's Creed
and Call of Duty. Compatibility can vary by game and setup.

## Modes

| | Virtual Gamepad Mode | Keyboard + Mouse Normal Mode |
| --- | --- | --- |
| Best for | Games with controller support | Apps and games with keyboard and mouse input |
| Input | Keyboard mapped to Xbox 360 buttons and sticks | Keyboard and mouse forwarded directly |
| Phone mirroring | Optional scrcpy screen mirroring | Optional scrcpy screen mirroring |
| Shortcuts | F11 toggles the key guide, F12 stops | F12 stops the session |

## Features

- Custom button mappings, multi-key combinations, function labels, and timed macros in supported profiles.
- Import and export JSON profiles. **Copy AI prompt** helps create a profile in chat.
- USB and USB-assisted Wi-Fi connections with optional screen mirroring.
- A non-activating in-game key guide with **F11** and an emergency stop with **F12**.
- English and Indonesian, Xbox and PlayStation labels, and Auto, Dark, and Light themes.

## How it works

1. PadKeyboard reads the laptop keyboard and maps keys to a virtual Xbox 360 gamepad through ViGEmBus.
2. scrcpy forwards controller input to the Android phone over USB or Wi-Fi.
3. The game runs on the phone. In Normal mode, scrcpy forwards keyboard and mouse input directly.

## Quick start

1. Install PadKeyboard from Releases. The installer can install ViGEmBus if needed.
2. On Android, open **Settings → About phone** and tap **Build number** seven times. Enable **USB debugging** in Developer options.
3. Connect the phone by USB and approve the debugging prompt. Open PadKeyboard and select **Check Phone**.
4. Select a profile and press **Start**. Use **F11** for the key guide and **F12** to stop.

For Wi-Fi, connect by USB first, select **Wi-Fi**, then choose **Enable Wi-Fi (USB)**.
A shared 5 GHz network is recommended. After a phone restart, enable Wi-Fi
debugging again over USB if needed.

## Import and share profiles

Choose **Import profile** on Home or in the New game dialog. Select a JSON file
or paste JSON, review the mappings and conflicts, then import. Use **Copy AI
prompt** to create a profile in chat and **Export profile** from a custom game's
More menu to share it. See the [format guide](docs/profile-format.md) and
[example profile](examples/example-profile.json).

## Screenshots

<table>
  <tr>
    <td><img src="docs/screenshots/home-dark.png" alt="Home dashboard in Dark theme" width="420"><br>Home · Dark</td>
    <td><img src="docs/screenshots/home-light.png" alt="Home dashboard in Light theme" width="420"><br>Home · Light</td>
  </tr>
  <tr>
    <td><img src="docs/screenshots/overlay.png" alt="In-game overlay showing keyboard bindings" width="420"><br>Key guide overlay</td>
    <td><img src="docs/screenshots/buttons.png" alt="Button mapping settings" width="420"><br>Button mapping</td>
  </tr>
</table>

## Building from Source

1. Install the Python dependencies with `pip install -r requirements.txt`.
2. Follow [vendor/README.md](vendor/README.md) to prepare the required binaries.
3. Run `python main.py` from the repository root.
4. To build the Windows application, run `.\build.ps1` from the repository root.
   The output is in `dist\PadKeyboard\`.

## License

PadKeyboard is available under the [MIT License](LICENSE). See
[third-party licenses](THIRD_PARTY_LICENSES.md) for dependency notices.
Xbox, PlayStation, and game titles are trademarks of their respective owners.
