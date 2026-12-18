# Vendor Binaries (Not Committed)

Third-party binaries are excluded from this repository. Place the required components here before running from source or building the Windows installer.

## Required Components

1. **scrcpy (v5.1 for Windows x64)** — includes `adb.exe`
   - Official source: https://github.com/Genymobile/scrcpy/releases
   - Extract into: `vendor/scrcpy-win64-v5.1/`
   - Expected files used by the app:
     - `vendor/scrcpy-win64-v5.1/scrcpy.exe`
     - `vendor/scrcpy-win64-v5.1/adb.exe`
     - (plus the accompanying `scrcpy-server` and `.dll` files from the release archive)

2. **ViGEmBus Driver (v1.22.0)**
   - Official source: https://github.com/nefarius/ViGEmBus/releases
   - Place installer at: `vendor/ViGEmBus_1.22.0_x64_x86_arm64.exe`
   - Used by the Windows installer (and required on the host system for virtual Xbox 360 gamepad emulation).
